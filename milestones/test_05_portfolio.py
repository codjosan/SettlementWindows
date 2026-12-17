from unittest import TestCase

from settlementwindows.contracts import Option, Shape, condition
from settlementwindows.engine import FixingLedger, Portfolio, lattice
from settlementwindows.ledger import Event, digest, prices, project, state_hash
from settlementwindows.sample import ANCHORS, ASOF, make_book


class Repricing(TestCase):
    def test_first_official_print_after_fallback(self):
        contracts = (
            Option("settled", "ETH", Shape.CALL, 290000, (1,)),
            Option("partial", "ETH", Shape.CALL, 290000, (1, 2)),
            Option("other", "BTC", Shape.PUT, 6600000, (1,)),
        )
        b = make_book()
        ledger = FixingLedger(ANCHORS)
        ledger.ingest(Event(1, "eth-fb", 1, "ETH", 1, "fallback"))
        ledger.ingest(Event(2, "btc", 1, "BTC", 1, "print", ANCHORS["BTC"], 1))
        cache = Portfolio(contracts, 1, b.markets, ledger, 32)
        self.assertEqual(cache.quotes["settled"].pv, 100.)
        changed = cache.ingest(Event(3, "eth-official", 1, "ETH", 1, "print", 310000, 1))
        self.assertEqual(changed, {"settled", "partial"})
        self.assertEqual(cache.quotes["settled"].pv, 200.)

    def test_full_reprice_and_replay(self):
        def run():
            book = make_book(size=48)
            ledger = FixingLedger(ANCHORS)
            for event in book.tape.events:
                ledger.ingest(event)
            calls = []
            def counted(c, state, market, bins):
                calls.append(c.symbol)
                return lattice(c, state, market, bins)
            cache = Portfolio(book.options, ASOF, book.markets, ledger, 32, price=counted)
            revision = Event(len(book.tape.events)+1, "r2", ASOF, "ETH", 2, "revision", 360000, 3)
            calls.clear()
            changed = cache.ingest(revision)
            expected = {c.symbol for c in book.options if c.asset == "ETH" and 2 in c.days}
            self.assertTrue(expected)
            self.assertEqual(changed, expected)
            self.assertCountEqual(calls, expected)
            calls.clear()
            self.assertEqual(cache.ingest(revision), set())
            self.assertFalse(calls)
            book.tape.append(revision)
            observed = prices(project(book.tape, ANCHORS, ASOF))
            full = {c.symbol: lattice(c, condition(c, ASOF, observed), book.markets[c.asset], 32)
                    for c in book.options}
            self.assertEqual(cache.quotes, full)
            return state_hash(ledger.marks), digest({k: v.pv.hex() for k, v in full.items()})
        self.assertEqual(run(), run())
