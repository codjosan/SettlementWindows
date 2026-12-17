"""Stream iid scenarios, sharing each asset path across contracts in the same scenario."""
from dataclasses import dataclass
from math import sqrt
from random import Random

from .contracts import Shape, condition
from .reference import tree


@dataclass
class Estimate:
    count: int = 0
    mean: float = 0.0
    m2: float = 0.0

    def add(self, value):
        self.count += 1
        diff = value - self.mean
        self.mean += diff / self.count
        self.m2 += diff * (value - self.mean)

    @property
    def standard_error(self):
        return sqrt(self.m2 / (self.count * (self.count - 1)))


def payoff_rule(option):
    k = option.strike / 100
    if option.shape == Shape.CALL:
        return lambda a: max(a - k, 0.0)
    if option.shape == Shape.PUT:
        return lambda a: max(k - a, 0.0)
    h = option.upper / 100
    if option.shape == Shape.CAPPED_CALL:
        return lambda a: min(max(a - k, 0.0), h - k)
    return lambda a: max(k - a, 0.0) - max(a - h, 0.0)


def simulate(options, markets, asof, observed, scenarios=2000, seed=2718):
    if scenarios < 2:
        raise ValueError("at least two scenarios required")
    estimates = {}
    groups = {}
    steps = {}
    for option in options:
        if option.symbol in estimates:
            raise ValueError("duplicate contract ID")
        state = condition(option, asof, observed)
        if not state.pending:
            result = Estimate(scenarios, float(option.payoff(state.average())))
        else:
            result = Estimate()
            groups.setdefault(option.asset, []).append(
                (state, payoff_rule(option), result)
            )
            steps[option.asset] = max(steps.get(option.asset, 0), state.pending[-1][0])
        estimates[option.symbol] = result
    for asset, contracts in sorted(groups.items()):
        rng = Random(f"{seed}/{asset}")
        market = markets[asset]
        up, down, p = tree(market)
        for _ in range(scenarios):
            path = [market.spot]
            for _ in range(steps[asset]):
                path.append(path[-1] * (up if rng.random() < p else down))
            for state, payoff, estimate in contracts:
                total = state.fixed_sum / 100 + sum(path[d] * w for d, w in state.pending)
                estimate.add(payoff(total / state.total_weight))
    return estimates
