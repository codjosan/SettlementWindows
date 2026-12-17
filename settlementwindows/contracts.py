"""Immutable contract terms. Spot and strike inputs on the ledger are integer cents."""
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction

ASSETS = ("BTC", "ETH", "SOL")


class Shape(str, Enum):
    CALL = "call"
    PUT = "put"
    CAPPED_CALL = "capped_call"
    COLLAR = "collar"


@dataclass(frozen=True)
class Option:
    symbol: str
    asset: str
    shape: Shape
    strike: int
    days: tuple[int, ...]
    weights: tuple[int, ...] = ()
    upper: int | None = None

    def __post_init__(self):
        if not self.symbol or self.asset not in ASSETS or not isinstance(self.shape, Shape):
            raise ValueError("invalid option identity or shape")
        if type(self.strike) is not int or self.strike <= 0:
            raise ValueError("strike must be positive integer cents")
        if not isinstance(self.days, tuple) or not self.days or any(
            type(d) is not int or d < 1 for d in self.days
        ) or tuple(sorted(set(self.days))) != self.days:
            raise ValueError("fixing days must be strictly increasing positive integers")
        if self.weights == ():
            object.__setattr__(self, "weights", (1,) * len(self.days))
        if not isinstance(self.weights, tuple) or len(self.weights) != len(self.days) or any(
            type(w) is not int or w < 1 for w in self.weights
        ):
            raise ValueError("one positive integer relative weight per fixing")
        if self.shape in (Shape.CAPPED_CALL, Shape.COLLAR):
            if type(self.upper) is not int or self.upper <= self.strike:
                raise ValueError("upper strike must exceed lower strike")
        elif self.upper is not None:
            raise ValueError("unexpected upper strike")

    def payoff(self, average_usd):
        """USD cashflow for one unit. Preserves Fraction arithmetic on exact inputs."""
        lower = Fraction(self.strike, 100)
        if self.shape == Shape.PUT:
            return max(lower - average_usd, 0)
        if self.shape == Shape.CALL:
            return max(average_usd - lower, 0)
        upper = Fraction(self.upper, 100)
        if self.shape == Shape.CAPPED_CALL:
            return min(max(average_usd - lower, 0), upper - lower)
        return max(lower - average_usd, 0) - max(average_usd - upper, 0)


@dataclass(frozen=True)
class Window:
    """Normalized terminal average = (fixed cents*weight + pending sum) / total weight."""
    fixed_sum: int
    total_weight: int
    pending: tuple[tuple[int, int], ...]  # days ahead at valuation, relative weight

    def average(self):
        if self.pending:
            raise ValueError("window has unresolved fixings")
        return Fraction(self.fixed_sum, 100 * self.total_weight)


def condition(option, asof, observed):
    fixed_sum = 0
    pending = []
    for day, weight in zip(option.days, option.weights):
        if day > asof:
            pending.append((day - asof, weight))
            continue
        key = (option.asset, day)
        if key not in observed:
            raise ValueError(f"unresolved past fixing {key} at day {asof}")
        fixed_sum += observed[key] * weight
    return Window(fixed_sum, sum(option.weights), tuple(pending))
