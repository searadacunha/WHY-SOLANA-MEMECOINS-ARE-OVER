"""Synthetic checks for the historical cash diagnostic, no actual returns read."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "code"))
import ana_history


def trade(mint, alert, entry, exit_at, net):
    return {"mint": mint, "alert_at": alert, "entry_at": entry, "exit_at": exit_at,
            "net": net, "status": "ok" if net is not None else "censored", "fixed_fee_usd": 1.0}


class HistoryTests(unittest.TestCase):
    def test_estimator_counter_includes_nested_validation(self):
        namespace = {}
        exec(compile("def val_of():\n    return (1, 2)\n", ana_history.old.search.__file__, "exec"), namespace)
        with ana_history.count_estimators() as counts:
            namespace["val_of"]()
            ana_history.metrics([0.1, -0.2])
        self.assertEqual(counts, {"legacy_rule_validation": 1, "descriptive_metrics": 1})

    def test_roundtrip_reconciles_costs_once(self):
        out = ana_history.portfolio([trade("A", 0, 10, 20, 0.2)], 0, 20)
        self.assertAlmostEqual(out["cash_usd"], 5100)
        self.assertAlmostEqual(out["settled_pnl_usd"], 100)
        self.assertEqual(out["last_simulated_exit"], ana_history.iso(20))

    def test_missing_exit_remains_locked(self):
        out = ana_history.portfolio([trade("A", 0, 10, None, None)], 0, 20)
        self.assertEqual(out["exposed_positions"], 1)
        self.assertAlmostEqual(out["cash_usd"], 4499)
        self.assertAlmostEqual(out["conservative_pnl_usd"], -502)

    def test_simultaneous_entries_reserve_fees(self):
        entries = [trade(str(i), i, 20, None, None) for i in range(10)]
        out = ana_history.portfolio(entries, 9, 30)
        self.assertEqual(out["counts"]["entered"], 9)
        self.assertEqual(out["counts"]["budget_rejected"], 1)
        self.assertGreaterEqual(out["cash_usd"], 0)


if __name__ == "__main__":
    unittest.main()
