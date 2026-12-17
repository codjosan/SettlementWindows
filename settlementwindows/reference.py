"""Short-window reference. Enumerates daily up/down paths including non-fixing days."""
from dataclasses import dataclass
from itertools import product
from math import exp, fsum, isfinite, sqrt


@dataclass(frozen=True)
class Market:
    spot: float
    vol: float

    def __post_init__(self):
        if not isfinite(self.spot) or self.spot <= 0:
            raise ValueError("spot must be finite and positive")
        if not isfinite(self.vol) or not 0 <= self.vol <= 5:
            raise ValueError("annual vol must be finite and between 0 and 5")


def tree(market):
    up = exp(market.vol / sqrt(365))
    down = 1 / up
    return up, down, 1 / (1 + up)


def enumerate_price(option, state, market, max_days=16):
    if not state.pending:
        return float(option.payoff(state.average()))
    horizon = state.pending[-1][0]
    if market.vol == 0:
        weight = sum(w for _, w in state.pending)
        avg = (state.fixed_sum / 100 + market.spot * weight) / state.total_weight
        return float(option.payoff(avg))
    if horizon > max_days:
        raise ValueError(f"enumeration limited to {max_days} pending calendar steps")
    up, down, prob_up = tree(market)
    by_day = dict(state.pending)

    def outcomes():
        for moves in product((0, 1), repeat=horizon):
            spot = market.spot
            total = state.fixed_sum / 100
            for day, move in enumerate(moves, 1):
                spot *= up if move else down
                total += by_day.get(day, 0) * spot
            n = sum(moves)
            mass = prob_up**n * (1 - prob_up)**(horizon - n)
            yield mass * float(option.payoff(total / state.total_weight))
    return fsum(outcomes())
