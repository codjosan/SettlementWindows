"""Compare all conditional lattice prices with independent scenario means once implemented."""
import argparse
from math import log, sqrt
from time import perf_counter

from .contracts import condition
from .engine import lattice
from .ledger import canonical, prices, project
from .reference import tree
from .sample import ANCHORS, ASOF, make_book
from .simulation import simulate


def payoff_span(option, state, market):
    """Bounding payoff range on paths of the discrete market used by both methods."""
    if not state.pending:
        return 0.
    up, down, _ = tree(market)
    def average(factor):
        total = state.fixed_sum / 100
        total += sum(market.spot * factor**day * weight for day, weight in state.pending)
        return total / state.total_weight
    # All four payoffs are monotone on the full interval, including the signed collar.
    return abs(float(option.payoff(average(up)) - option.payoff(average(down))))


def comparison(book, scenarios, path_seed, bins):
    observed = prices(project(book.tape, ANCHORS, ASOF))
    estimates = simulate(book.options, book.markets, ASOF, observed, scenarios, path_seed)
    rows = []
    factor = sqrt(log(2 * len(book.options) / 0.05) / (2 * scenarios))
    for c in book.options:
        s = condition(c, ASOF, observed)
        m = book.markets[c.asset]
        q = lattice(c, s, m, bins)
        est = estimates[c.symbol]
        width = payoff_span(c, s, m) * factor
        diff = abs(q.pv - est.mean)
        rows.append({
            "symbol": c.symbol, "shape": c.shape.value, "asset": c.asset, "pending": bool(s.pending),
            "lattice_pv": q.pv, "mc_mean": est.mean, "se": est.standard_error,
            "abs_diff": diff, "lattice_bound": q.error_bound, "simultaneous_half_width": width,
            "within_pointwise": diff <= 1.96 * est.standard_error + q.error_bound + 1e-9,
            "within_simultaneous": diff <= width + q.error_bound + 1e-9,
        })
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bins", type=int, default=65)
    p.add_argument("--scenarios", type=int, default=2000)
    p.add_argument("--path-seed", type=int, default=2718)
    p.add_argument("--rows", action="store_true", help="emit a JSON record per option")
    args = p.parse_args()
    start = perf_counter()
    rows = comparison(make_book(), args.scenarios, args.path_seed, args.bins)
    if args.rows:
        for row in rows:
            print(canonical(row))
    failures = [r["symbol"] for r in rows if not r["within_simultaneous"]]
    print(canonical({
        "contracts": len(rows), "scenarios": args.scenarios, "bins": args.bins,
        "pointwise_matches_pending": sum(r["within_pointwise"] for r in rows if r["pending"]),
        "pending_contracts": sum(r["pending"] for r in rows), "simultaneous_misses": failures,
        "seconds": round(perf_counter() - start, 4),
    }))
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
