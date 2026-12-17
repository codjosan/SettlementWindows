import argparse
from collections import Counter
from dataclasses import asdict
from time import perf_counter

from .contracts import condition
from .ledger import canonical, prices, project, state_hash
from .reference import enumerate_price
from .sample import ANCHORS, ASOF, make_book
from .simulation import simulate


def main():
    parser = argparse.ArgumentParser(description="Synthetic fixing-window book")
    parser.add_argument("command", choices=("demo", "benchmark", "inspect"))
    parser.add_argument("--seed", default=1729, type=int, help="book seed")
    parser.add_argument("--scenarios", default=2000, type=int)
    parser.add_argument("--path-seed", default=2718, type=int)
    args = parser.parse_args()
    book = make_book(args.seed)
    marks = project(book.tape, ANCHORS, ASOF)
    observed = prices(marks)
    states = {c.symbol: condition(c, ASOF, observed) for c in book.options}
    facts = {
        "asof_day": ASOF, "book_sha256": book.fingerprint(), "state_sha256": state_hash(marks),
        "contracts_by_asset": dict(Counter(c.asset for c in book.options)),
        "tape_sha256": book.tape.hash(), "settled": sum(not s.pending for s in states.values()),
    }
    if args.command == "demo":
        c = next(c for c in book.options if states[c.symbol].fixed_sum and states[c.symbol].pending
                 and states[c.symbol].pending[-1][0] <= 8)
        s = states[c.symbol]
        facts["example"] = {"terms": asdict(c), "window": asdict(s),
                            "exact_pv_usd": enumerate_price(c, s, book.markets[c.asset])}
    elif args.command == "benchmark":
        start = perf_counter()
        estimates = simulate(book.options, book.markets, ASOF, observed, args.scenarios, args.path_seed)
        facts["elapsed_seconds"] = round(perf_counter() - start, 4)
        facts["scenarios"] = args.scenarios
        facts["path_seed"] = args.path_seed
        facts["estimates"] = len(estimates)
        facts["sum_of_unit_pvs_usd"] = round(sum(v.mean for v in estimates.values()), 6)
        # One preselected short, partly fixed contract for the pointwise interval.
        c = next(c for c in book.options if c.shape.value == "call" and states[c.symbol].fixed_sum
                 and states[c.symbol].pending and states[c.symbol].pending[-1][0] <= 8)
        m = estimates[c.symbol]
        facts["comparison"] = {
            "symbol": c.symbol, "exact": enumerate_price(c, states[c.symbol], book.markets[c.asset]),
            "mean": m.mean, "standard_error": m.standard_error,
            "pointwise_95pct": [m.mean - 1.96*m.standard_error, m.mean + 1.96*m.standard_error],
        }
    print(canonical(facts))


if __name__ == "__main__":
    main()
