from collections import Counter
from unittest import TestCase

from settlementwindows.contracts import condition
from settlementwindows.ledger import prices, project
from settlementwindows.sample import ANCHORS, ASOF, make_book


class BookTests(TestCase):
    def test_default_book(self):
        b = make_book()
        self.assertEqual(Counter(c.asset for c in b.options), {"BTC": 200, "ETH": 200, "SOL": 200})
        self.assertEqual(len({c.symbol for c in b.options}), 600)
        self.assertEqual(b.fingerprint(), "0691b2050bdc6d7187480f4d1b7f5322d2e390b926ef75e3d9f58c93022026da")
        observed = prices(project(b.tape, ANCHORS, ASOF))
        self.assertEqual(sum(not condition(c, ASOF, observed).pending for c in b.options), 108)

    def test_seed_replay(self):
        self.assertEqual(make_book(42, 30).fingerprint(), make_book(42, 30).fingerprint())
        self.assertNotEqual(make_book(42, 30).fingerprint(), make_book(43, 30).fingerprint())
