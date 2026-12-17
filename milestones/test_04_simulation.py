from unittest import TestCase

from settlementwindows.contracts import condition
from settlementwindows.engine import lattice
from settlementwindows.ledger import prices, project
from settlementwindows.sample import ANCHORS, ASOF, make_book
from settlementwindows.simulation import simulate


class ConditionedScenarios(TestCase):
    def test_book_and_prespecified_interval(self):
        b = make_book()
        obs = prices(project(b.tape, ANCHORS, ASOF))
        results = simulate(b.options, b.markets, ASOF, obs)
        self.assertEqual(len(results), 600)
        for c in b.options:
            s = condition(c, ASOF, obs)
            m = results[c.symbol]
            self.assertEqual(m.count, 2000)
            if not s.pending:
                self.assertEqual(m.standard_error, 0)
                self.assertEqual(float(c.payoff(s.average())), m.mean)
            if c.symbol == "SW-0008":
                q = lattice(c, s, b.markets[c.asset], 257)
                self.assertLessEqual(abs(q.pv - m.mean), 1.96*m.standard_error + q.error_bound)
