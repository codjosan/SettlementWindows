from fractions import Fraction
from math import log, sqrt
from unittest import TestCase

from settlementwindows.contracts import Option, Shape, condition
from settlementwindows.engine import Risk, greeks, lattice
from settlementwindows.reference import Market, enumerate_price
from settlementwindows.simulation import payoff_rule, simulate


class PricingTests(TestCase):
    def setUp(self):
        self.option = Option("W", "SOL", Shape.CALL, 10000, (1, 2), (1, 3))
        self.prints = {("SOL", 1): 8000}
        self.state = condition(self.option, 1, self.prints)
        self.market = Market(100, log(1.25) * sqrt(365))

    def test_partial_weighting_and_one_step(self):
        self.assertEqual(self.state.fixed_sum, 8000)
        self.assertEqual(self.state.total_weight, 4)
        self.assertEqual(self.state.pending, ((1, 3),))
        self.assertAlmostEqual(enumerate_price(self.option, self.state, self.market), 55/9)

    def test_irregular_calendar(self):
        # Two daily moves before the only fixing. Only the up/up leaf pays.
        option = Option("gap", "SOL", Shape.CALL, 10000, (3,))
        s = condition(option, 1, {})
        self.assertAlmostEqual(enumerate_price(option, s, self.market), (4/9)**2 * 56.25)

    def test_zero_volatility(self):
        m = Market(120, 0)
        self.assertEqual(enumerate_price(self.option, self.state, m), 10)

    def test_no_lookahead(self):
        self.prints["SOL", 2] = 50000
        self.assertEqual(condition(self.option, 1, self.prints), self.state)

    def test_unpublished_due_price(self):
        with self.assertRaisesRegex(ValueError, "unresolved"):
            condition(self.option, 2, self.prints)

    def test_fully_fixed_risk(self):
        self.prints["SOL", 2] = 12001
        s = condition(self.option, 2, self.prints)
        self.assertEqual(s.average(), Fraction(44003, 400))
        for m in (Market(1, 0), Market(99999, 5)):
            self.assertEqual(greeks(self.option, s, m, 8), Risk(0., 0.))
            self.assertEqual(lattice(self.option, s, m, 8).pv, float(Fraction(4003, 400)))
            self.assertEqual(enumerate_price(self.option, s, m), float(Fraction(4003, 400)))

    def test_payoff_definitions_and_kinks(self):
        for shape, expected in (
            (Shape.CALL, [0, 0, 10, 20, 30]),
            (Shape.PUT, [10, 0, 0, 0, 0]),
            (Shape.CAPPED_CALL, [0, 0, 10, 20, 20]),
            (Shape.COLLAR, [10, 0, 0, 0, -10]),
        ):
            upper = 12000 if shape in (Shape.CAPPED_CALL, Shape.COLLAR) else None
            option = Option("kinks", "BTC", shape, 10000, (1,), upper=upper)
            for a, cash in zip((90, 100, 110, 120, 130), expected):
                self.assertEqual(option.payoff(a), cash)
                self.assertEqual(payoff_rule(option)(a), cash)

    def test_mc_vs_one_step(self):
        m = simulate([self.option], {"SOL": self.market}, 1, self.prints, 2000, seed=41)["W"]
        self.assertGreater(m.standard_error, 0)
        self.assertLess(abs(m.mean - 55/9), 3 * m.standard_error)

    def test_shared_path_and_order_independence(self):
        twin = Option("twin", "SOL", Shape.CALL, 10000, (1, 2), (1, 3))
        options = [self.option, twin]
        def run(cs):
            return simulate(cs, {"SOL": self.market}, 1, self.prints, 30)
        results = run(options)
        self.assertEqual(results["W"], results["twin"])
        self.assertEqual(results, run(reversed(options)))

    def test_enumeration_horizon_guard(self):
        far = Option("far", "BTC", Shape.PUT, 10000, (25,))
        with self.assertRaisesRegex(ValueError, "calendar steps"):
            enumerate_price(far, condition(far, 0, {}), self.market)

    def test_invalid_terms(self):
        for days, weights in (((2, 1), ()), ((1, 1), ()), ((), ()), ((1,), (0,)), ((1, 2), (1,))):
            with self.subTest(days=days, weights=weights), self.assertRaises(ValueError):
                Option("bad", "ETH", Shape.PUT, 10000, days, weights)
