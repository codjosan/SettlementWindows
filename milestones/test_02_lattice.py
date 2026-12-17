from math import isfinite
from unittest import TestCase

from settlementwindows.contracts import Option, Shape, condition
from settlementwindows.engine import lattice
from settlementwindows.reference import Market, enumerate_price


class Compression(TestCase):
    def test_partial_window_gaps_and_bounds(self):
        market = Market(100., 0.85)
        for shape in Shape:
            upper = 10800 if shape in (Shape.COLLAR, Shape.CAPPED_CALL) else None
            c = Option("x", "SOL", shape, 9950, (1, 3, 4, 7, 10, 13), (2, 1, 4, 2, 3, 1), upper)
            s = condition(c, 1, {("SOL", 1): 9700})
            exact = enumerate_price(c, s, market)
            for bins in (4, 32, 257):
                with self.subTest(shape=shape, bins=bins):
                    q = lattice(c, s, market, bins)
                    self.assertTrue(isfinite(q.pv) and isfinite(q.error_bound))
                    self.assertGreaterEqual(q.error_bound, 0)
                    self.assertGreater(q.peak_states, 0)
                    self.assertLessEqual(q.peak_states, 13 * bins)
                    self.assertLessEqual(abs(exact - q.pv), q.error_bound + 1e-9)
                    if bins == 257:
                        self.assertLessEqual(abs(exact - q.pv), 0.01)
                        self.assertLessEqual(q.error_bound, 1.00)
