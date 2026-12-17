"""Compare full and indexed repricing after revisions and stale prints, at a fixed close."""
import argparse
from time import perf_counter

from .contracts import condition
from .engine import FixingLedger, Portfolio, lattice
from .ledger import Event, canonical, digest, prices, project, state_hash
from .sample import ANCHORS, ASOF, make_book


def quote_hash(quotes):
    return digest([[symbol, q.pv.hex(), q.error_bound.hex(), q.peak_states]
                   for symbol, q in sorted(quotes.items())])


def run(seed, size, bins):
    b = make_book(seed, size)
    tape = b.tape
    ledger = FixingLedger(ANCHORS)
    for event in tape.events:
        ledger.ingest(event)
    actual = []

    def price(contract, state, market, n):
        actual.append(contract.symbol)
        return lattice(contract, state, market, n)

    start = perf_counter()
    cache = Portfolio(b.options, ASOF, b.markets, ledger, bins, price=price)
    init_time = perf_counter() - start
    actions = [
        ("ETH", 2, "revision", ANCHORS["ETH"] + 700, 3),
        ("ETH", 2, "revision", ANCHORS["ETH"] + 700, 4),
        ("BTC", 4, "revision", ANCHORS["BTC"] + 1000, 2),
        ("BTC", 4, "print", ANCHORS["BTC"], 1),
    ]
    updates = []
    for asset, day, kind, cents, version in actions:
        seq = len(tape.events) + 1
        event = Event(seq, f"bench-{seq}", ASOF, asset, day, kind, cents, version)
        before = prices(project(tape, ANCHORS, ASOF))
        tape.append(event)
        ref = project(tape, ANCHORS, ASOF)
        obs = prices(ref)
        expected = {
            c.symbol for c in b.options
            if before.get(event.key) != obs[event.key] and c.asset == asset and day in c.days
        }
        actual.clear()
        start = perf_counter()
        changed = cache.ingest(event)
        inc_time = perf_counter() - start
        if changed != expected or sorted(actual) != sorted(expected) or ref != ledger.marks:
            raise RuntimeError(f"dependency or ledger mismatch at {event.event_id}")
        start = perf_counter()
        full = {c.symbol: lattice(c, condition(c, ASOF, obs), b.markets[c.asset], bins)
                for c in b.options}
        full_time = perf_counter() - start
        if cache.quotes != full:
            raise RuntimeError(f"price cache mismatch at {event.event_id}")
        updates.append({"event": event.event_id, "repriced": len(actual), "full_count": len(full),
                        "incremental_s": inc_time, "full_s": full_time})
    # Fresh process-equivalent state, no incremental cache or projection reused.
    replay = FixingLedger(ANCHORS)
    for e in tape.events:
        replay.ingest(e)
    rebuilt = Portfolio(b.options, ASOF, b.markets, replay, bins)
    before = (state_hash(ledger.marks), quote_hash(cache.quotes))
    after = (state_hash(replay.marks), quote_hash(rebuilt.quotes))
    if before != after:
        raise RuntimeError("fresh replay differs")
    return {"seed": seed, "size": size, "bins": bins, "init_s": init_time, "updates": updates,
            "tape_sha256": tape.hash(), "state_sha256": after[0], "quotes_sha256": after[1]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed", type=int, default=1729)
    p.add_argument("--size", type=int, default=600)
    p.add_argument("--bins", type=int, default=65)
    args = p.parse_args()
    print(canonical(run(args.seed, args.size, args.bins)))


if __name__ == "__main__":
    main()
