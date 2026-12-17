"""Extension points for the incremental ledger, bounded lattice and event-driven pricer."""
from dataclasses import dataclass

from .ledger import Mark


class FixingLedger:
    def __init__(self, anchors):
        self.anchors = dict(anchors)
        self.marks: dict[tuple[str, int], Mark] = {}

    def ingest(self, event):
        """Apply one envelope atomically. Return keys whose effective prices changed."""
        raise NotImplementedError("Implement validated ingestion and fallback resolution")


@dataclass(frozen=True)
class Quote:
    pv: float             # USD per unit
    error_bound: float    # absolute USD per unit against the same uncompressed tree
    peak_states: int      # largest live state count at any single time level


def lattice(option, state, market, bins):
    """Use at most bins average representatives at each spot node, including endpoints."""
    if type(bins) is not int or bins < 2:
        raise ValueError("bins must be at least two")
    if not state.pending:
        return Quote(float(option.payoff(state.average())), 0.0, 1)
    raise NotImplementedError("Implement average-state compression and its error bound")


@dataclass(frozen=True)
class Risk:
    delta: float          # USD PV per one USD of spot
    vega: float           # USD PV per 1.00 absolute annualized volatility


def greeks(option, state, market, bins):
    if not state.pending:
        return Risk(0.0, 0.0)
    raise NotImplementedError("Implement risk conditional on the published fixings")


class Portfolio:
    def __init__(self, options, asof, markets, ledger, bins, price=lattice):
        """Populate self.quotes keyed by symbol. Use price for every valuation."""
        raise NotImplementedError("Build dependency index and initial quotes")

    def ingest(self, event):
        """At frozen asof, apply a same-day arrival. Return IDs actually repriced."""
        raise NotImplementedError("Reprice the affected contracts and update the cache")
