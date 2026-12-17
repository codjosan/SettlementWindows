"""Reproducible made-up market, options and fixing tape."""
from dataclasses import asdict, dataclass
from random import Random

from .contracts import ASSETS, Option, Shape
from .ledger import Event, Tape, digest
from .reference import Market

ANCHORS = {"BTC": 6_000_000, "ETH": 300_000, "SOL": 12_000}
ASOF = 6
VOLS = {"BTC": 0.65, "ETH": 0.8, "SOL": 0.95}


@dataclass
class Book:
    options: tuple
    tape: Tape
    markets: dict

    def fingerprint(self):
        return digest({
            "options": [asdict(c) for c in self.options],
            "ledger": self.tape.hash(),
            "asof": ASOF,
            "anchors": ANCHORS,
            "markets": {a: asdict(m) for a, m in self.markets.items()},
        })


def make_book(seed=1729, size=600):
    if size <= 0:
        raise ValueError("book size must be positive")
    rng = Random(seed)
    tape = Tape()
    last = ANCHORS.copy()

    def emit(received, asset, day, kind, cents=None, version=0):
        seq = len(tape.events) + 1
        tape.append(Event(seq, f"evt-{seq:04d}", received, asset, day, kind, cents, version))

    for day in range(1, ASOF + 1):
        for asset in ASSETS:
            if (asset, day) == ("ETH", 2):
                emit(day, asset, day, "fallback")
            else:
                last[asset] = max(1, last[asset] * rng.randint(980, 1020) // 1000)
                emit(day, asset, day, "print", last[asset], 1)
        if day == 4:
            emit(day, "ETH", 2, "print", ANCHORS["ETH"] + 500, 1)
        if day == 5:
            emit(day, "ETH", 2, "revision", ANCHORS["ETH"] + 900, 2)

    markets = {a: Market(last[a] / 100, VOLS[a]) for a in ASSETS}
    options = []
    for i in range(size):
        asset = ASSETS[i % 3]
        shape = tuple(Shape)[i % 4]
        start = 1 + rng.randrange(9)
        count = rng.randint(2, 8)
        stride = rng.choice((1, 1, 2))
        days = tuple(start + j * stride for j in range(count))
        weights = tuple(rng.randint(1, 5) for _ in days) if i % 2 else ()
        k = last[asset] * rng.randint(92, 108) // 100
        upper = k + last[asset] // 12 if shape in (Shape.CAPPED_CALL, Shape.COLLAR) else None
        options.append(Option(f"SW-{i:04d}", asset, shape, k, days, weights, upper))
    return Book(tuple(options), tape, markets)
