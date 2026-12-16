"""Run functional checks and null/medium/strong synthetic execution controls."""

import copy
import argparse
import json
import random
import sys
import unittest

from paper import STUDY, replay
from registre import enregistrer

sys.path.insert(0, str(STUDY))
from test_paper import PaperTests, fixture
from test_history import HistoryTests


def run():
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(PaperTests)
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(HistoryTests))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    outputs = []
    for seed in (17, 91, 20261216):
        for effect in (0, 0.1, 0.5):
            e, q, n, m, c = fixture()
            events, quotes = [], []
            rng = random.Random(seed)
            n["test_end"] = m["period"][1] = m["collected_at"] = 31000
            for i in range(20):
                shift = i * 1500
                event = copy.deepcopy(e[0])
                event.update(id=f"E{i}", mint=f"M{i}", event_at=99 + shift, available_at=100 + shift)
                for feature in event["features"].values():
                    for key in ("available_at", "window_start", "window_end"):
                        feature[key] += shift
                event["features"]["buyer_buy_at"]["value"] += shift
                event["features"]["anchor_at"]["value"] += shift
                events.append(event)
                for template in q:
                    quote = {**template, "id": template["id"] + str(i), "mint": f"M{i}",
                             "received_at": template["received_at"] + shift, "state_at": template["state_at"] + shift}
                    if quote["side"] == "exit":
                        quote["out_amount"] = int(100_000_000 * (1 + effect + rng.uniform(-0.002, 0.002)))
                    quotes.append(quote)
            out = replay(events, quotes, n, m, c, "late_buyer")
            mean = out["closed_trade_metrics"]["mean"]
            assert out["closed_trade_metrics"]["n"] == 20
            assert (mean < 0) if effect == 0 else (mean > 0)
            assert out["status"] == "NO_EDGE_VALIDATED"
            outputs.append({"seed": seed, "effect": effect, "net": mean, "n": 20,
                            "status": out["status"]})
    if not result.wasSuccessful():
        raise SystemExit(1)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", default="controls.json")
    name = parser.parse_args().report
    if "/" in name or "\\" in name or not name.endswith(".json"):
        raise ValueError("Report must be a JSON filename inside controles")
    path = STUDY / "controles" / name
    if path.exists():
        raise FileExistsError("Use a fresh control report version or a fresh reproduction")
    report = {"functional_tests": result.testsRun, "controls": outputs,
              "statistical_power": "NOT_MEASURED: terminal inference is not implemented"}
    path.write_text(json.dumps(report, indent=2) + "\n")
    enregistrer(str(STUDY), test="synthetic_execution_controls", declare=True, n=180,
                n_comparaisons=result.testsRun + len(outputs), donnees="synthetiques", agent="Codex",
                sortie="controles/" + name, note="Software controls only; no empirical power claim.")


if __name__ == "__main__":
    run()
