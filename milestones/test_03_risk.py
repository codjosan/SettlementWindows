from math import log, sqrt
from unittest import TestCase

from settlementwindows.contracts import Option, Shape, condition
from settlementwindows.engine import greeks
from settlementwindows.reference import Market


class ConditionalRisk(TestCase):
    def test_one_step(self):
        c = Option("one", "SOL", Shape.CALL, 10000, (1, 2), (1, 3))
        s = condition(c, 1, {("SOL", 1): 8000})
        u = 1.25
        m = Market(100., log(u) * sqrt(365))
        # With only the up branch paying, V = (75*u - 80) / (1+u).
        risk = greeks(c, s, m, 257)
        self.assertAlmostEqual(risk.delta, 0.75 * u / (1 + u), delta=1e-5)
        self.assertAlmostEqual(risk.vega, 155 * u / ((1 + u)**2 * sqrt(365)), delta=1e-4)
