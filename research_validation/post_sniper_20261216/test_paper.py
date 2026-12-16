"""Synthetic execution boundaries; these do not test trading profitability."""

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "code"))
import paper

HASH = "a" * 64


def fixture():
    config = json.loads((paper.STUDY / "config.json").read_text())
    manifest = {"run_id": "synthetic", "schema_version": "wsmo-post-sniper-input/1", "code_sha": "b" * 40,
                "period": [0, 2000], "collected_at": 2000, "sources": {"raw.json": HASH},
                "coverage": {"universe": "synthetic", "complete": True}, "status": "synthetic"}
    nomination = {"scope": "A", "frozen_at": 50, "test_start": 90, "test_end": 2000,
                  "groups": {"group-A": {"members": ["AbCd"], "available_at": 40, "source_sha256": HASH,
                                         "funding_component": "network-A"}},
                  "wallets": {"group-A": ["AbCd"]}, "development_components": [],
                  "selection_components": [], "development_groups": [], "selection_groups": [],
                  "funding_coverage_complete": True, "test_components": ["network-A"]}
    features = {k: {"value": v, "available_at": 100, "window_start": 40, "window_end": 100,
                    "complete": True, "source_sha256": HASH} for k, v in
                {"buyer": "AbCd", "buyer_buy_at": 99, "anchor_at": 60, "anchor_kind": "first_snipe"}.items()}
    event = {"id": "event-A", "mint": "MintA", "event_at": 99, "available_at": 100,
             "group": "group-A", "group_member": "AbCd", "group_available_at": 40,
             "funding_component": "network-A", "first_snipe_at": 40,
             "features": features, "source_sha256": HASH}
    buy = {"id": "buy-A", "mint": "MintA", "side": "entry", "status": "ok",
           "mechanism": "atomic_exact_in", "fees_and_impact_included": True,
           "state_at": 104, "received_at": 105, "in_amount": 100_000_000, "out_amount": 10000,
           "network_fee_lamports": 100000, "tip_lamports": 0, "source_sha256": HASH}
    sell = {**buy, "id": "sell-A", "side": "exit", "state_at": 1004, "received_at": 1005,
            "in_amount": 9900, "out_amount": 200_000_000}
    return [event], [buy, sell], nomination, manifest, config


class PaperTests(unittest.TestCase):
    def setUp(self):
        self.e, self.q, self.n, self.m, self.c = fixture()

    def run_paper(self):
        return paper.replay(self.e, self.q, self.n, self.m, self.c, "late_buyer")

    def test_exact_net_no_double_protocol_fee(self):
        result = self.run_paper()
        self.assertAlmostEqual(result["closed_trade_metrics"]["mean"], 0.978)
        self.assertAlmostEqual(result["cash_sol"], 1.0978)
        self.assertEqual(result["status"], "NO_EDGE_VALIDATED")
        self.assertEqual(result["trades"][0]["total_delay_s"], 6)

    def test_missing_exit_keeps_capital_exposed(self):
        self.q.pop()
        result = self.run_paper()
        self.assertEqual(result["exposed_positions"], 1)
        self.assertEqual(result["closed_trade_metrics"]["n"], 0)
        self.assertAlmostEqual(result["cash_sol"], 0.8999)
        self.assertAlmostEqual(result["realized_pnl_sol"], -0.0001)
        self.assertAlmostEqual(result["conservative_equity_sol"], 0.8989)

    def test_missing_entry_is_not_a_failed_swap(self):
        self.q = []
        result = self.run_paper()
        self.assertEqual(result["counts"], {"unidentifiable_entry": 1})
        self.assertEqual(result["trades"], [])

    def test_atomic_failure_has_only_explicit_cost(self):
        self.q[0].update(status="failed", out_amount=0)
        result = self.run_paper()
        self.assertEqual(result["exposed_positions"], 0)
        self.assertAlmostEqual(result["cash_sol"], 0.9999)
        self.assertEqual(result["counts"]["failed"], 1)

    def test_partial_failure_rejected(self):
        self.q[0]["status"] = "failed"
        with self.assertRaises(ValueError):
            self.run_paper()

    def test_exit_failure_retains_all_tokens(self):
        self.q[1].update(status="failed", out_amount=0)
        result = self.run_paper()
        self.assertEqual(result["exposed_positions"], 1)
        self.assertEqual(result["trades"][0]["quantity"], 9900)
        self.assertAlmostEqual(result["cash_sol"], 0.8998)
        self.assertAlmostEqual(result["realized_pnl_sol"], -0.0002)

    def test_wrong_exit_amount_does_not_match(self):
        self.q[1]["in_amount"] = 10000
        self.assertEqual(self.run_paper()["exposed_positions"], 1)

    def test_quote_age_expiry_and_latency(self):
        for field, value in (("state_at", 100), ("received_at", 131), ("received_at", 104)):
            with self.subTest(field=field, value=value):
                self.setUp()
                self.q[0][field] = value
                self.assertEqual(self.run_paper()["counts"], {"unidentifiable_entry": 1})

    def test_future_features_and_group_rejected(self):
        self.e[0]["features"]["buyer"]["available_at"] = 101
        with self.assertRaises(ValueError):
            self.run_paper()
        self.setUp()
        self.e[0]["group_available_at"] = 101
        with self.assertRaises(ValueError):
            self.run_paper()

    def test_addresses_are_case_sensitive(self):
        self.e[0]["features"]["buyer"]["value"] = "abcd"
        self.assertEqual(self.run_paper()["counts"], {"no_signal": 1})

    def test_missing_and_incomplete_feature(self):
        self.e[0]["features"]["buyer"]["complete"] = False
        self.assertEqual(self.run_paper()["counts"], {"missing_features": 1})
        del self.e[0]["features"]["buyer"]
        self.assertEqual(self.run_paper()["counts"], {"missing_features": 1})

    def test_after_first_snipe_strictly(self):
        self.e[0]["features"]["anchor_at"]["value"] = 99
        self.assertEqual(self.run_paper()["counts"], {"no_signal": 1})

    def test_nomination_must_precede_test(self):
        self.n["frozen_at"] = 100
        with self.assertRaises(ValueError):
            self.run_paper()

    def test_network_overlap_blocks_b(self):
        self.n["scope"] = "B"
        self.n["development_components"] = ["network-A"]
        with self.assertRaises(ValueError):
            self.run_paper()

    def test_selection_group_overlap_blocks_b(self):
        self.n.update(scope="B", selection_groups=["group-A"])
        with self.assertRaises(ValueError):
            self.run_paper()

    def test_reimport_is_not_a_prospective_event(self):
        self.e[0]["event_at"] = 89
        self.assertEqual(self.run_paper()["counts"], {"outside_test": 1})

    def test_failed_or_future_snapshot_rejected(self):
        self.m["status"] = "failed"
        with self.assertRaises(ValueError):
            self.run_paper()
        self.setUp()
        self.m["collected_at"] = 900
        with self.assertRaises(ValueError):
            self.run_paper()

    def test_wrong_group_mapping_rejected(self):
        self.e[0]["group_member"] = "unrelated"
        with self.assertRaises(ValueError):
            self.run_paper()

    def test_all_other_rules_and_wrong_window(self):
        measurements = {
            "fresh_funding": {"fresh_funded_wallets": 2, "fresh_history_complete": True},
            "dormant_return": {"dormant_days": 7, "dormancy_history_complete": True},
            "external_demand": {"external_buyers_60s": 5, "external_net_sol_60s": 1},
            "inventory_retained": {"group_sold_fraction": 0.5},
            "migration_liquidity": {"migrated": True, "pool_reserve_sol": 100},
            "dispersed_flow": {"buy_hhi": 0.25, "sell_hhi": 0.5, "exit_top_share": 0.5},
            "group_repeat": {"previous_five_net": [
                {"mint": str(i), "available_at": 30 + i, "settled_at": 29 + i, "net": 0.2,
                 "group": "group-A", "rule": "group_reference", "status": "closed"} for i in range(5)]},
        }
        for rule, vals in measurements.items():
            with self.subTest(rule=rule):
                event = copy.deepcopy(self.e[0])
                event["features"] = {k: {"value": v, "complete": True, "available_at": 100,
                                         "window_start": 40, "window_end": 100, "source_sha256": HASH}
                                     for k, v in vals.items()}
                if rule in ("fresh_funding", "dormant_return"):
                    for f in event["features"].values():
                        f["window_end"] = 99
                        f["window_start"] = 99 - (3600 if rule == "fresh_funding" else 7 * 86400)
                self.assertIs(paper.signal(event, rule, self.n), True)
        event = copy.deepcopy(self.e[0])
        event["features"] = {k: {"value": v, "complete": True, "available_at": 100,
                                 "window_start": 0, "window_end": 100, "source_sha256": HASH}
                             for k, v in measurements["external_demand"].items()}
        with self.assertRaises(ValueError):
            paper.signal(event, "external_demand", self.n)

    def test_unknown_sources_fail(self):
        self.q[0]["source_sha256"] = "c" * 64
        with self.assertRaises(ValueError):
            self.run_paper()

    def test_fee_double_count_contract(self):
        self.q[0]["fees_and_impact_included"] = False
        with self.assertRaises(ValueError):
            self.run_paper()

    def test_no_route_has_no_network_cost(self):
        self.q[0].update(status="no_route", out_amount=0, network_fee_lamports=0)
        self.assertEqual(self.run_paper()["counts"]["no_route"], 1)

    def test_budget_and_tie_break_do_not_look_at_return(self):
        self.q = self.q[:1]
        for i in range(1, 7):
            event = copy.deepcopy(self.e[0])
            event.update(id=f"event-{i}", mint=f"Mint{i}")
            self.e.append(event)
            self.q.append({**self.q[0], "id": f"buy-{i}", "mint": f"Mint{i}"})
        result = self.run_paper()
        self.assertEqual(result["exposed_positions"], 5)
        self.assertEqual(result["counts"]["budget_rejected"], 2)
        self.assertEqual([x["mint"] for x in result["trades"]], [f"Mint{i}" for i in range(1, 6)])
        self.assertGreater(result["cash_sol"], 0)

    def test_repeated_mint_not_independent_or_reentered(self):
        self.e.append({**self.e[0], "id": "second"})
        result = self.run_paper()
        self.assertEqual(result["counts"]["duplicate_mint_signal"], 1)
        self.assertEqual(result["closed_trade_metrics"]["n"], 1)

    def test_duplicate_ids_fail(self):
        self.e.append(self.e[0])
        with self.assertRaises(ValueError):
            self.run_paper()

    def test_integer_atomic_amounts(self):
        for bad in (-1, 1.5, True, float("nan")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                paper.atomic(bad)

    def test_metric_empty_is_missing_not_success(self):
        self.assertIsNone(paper.metrics([])["mean"])

    def test_real_data_gate_cannot_be_enabled_by_complete_flag(self):
        self.m["status"] = "complete"
        with self.assertRaisesRegex(ValueError, "Real paper replay is blocked"):
            self.run_paper()

    def test_wallet_sales_and_anchors_are_outcomes(self):
        self.e[0]["buyer_followup"] = {
            "observed_through": 1100, "complete": True,
            "sales": [{"event_at": 200, "available_at": 201, "wallet": "AbCd", "source_sha256": HASH}]}
        result = self.run_paper()
        self.assertIs(result["trades"][0]["buyer_sold_before_exit"], True)
        self.assertEqual(result["by_anchor"]["first_snipe"]["n"], 1)
        self.assertEqual(result["by_anchor"]["own_entry"]["n"], 0)
        self.e[0]["buyer_followup"]["complete"] = False
        self.assertIsNone(self.run_paper()["trades"][0]["buyer_sold_before_exit"])

    def test_manifest_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "raw.json").write_text("{}")
            (root / "manifest.json").write_text(json.dumps(self.m))
            with self.assertRaises(ValueError):
                paper.load_snapshot(root)


if __name__ == "__main__":
    unittest.main()
