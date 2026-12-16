"""Replay the 12 post-detection tests with only completed hourly SOL quotes.

Read the published panel, rebuild both USD features and rerun the original
selection on TRAIN and VALIDATION. Use the same price convention for sizing.
All regenerated tables, searches and temporary locks stay in a private tempdir.
This is a historical sensitivity analysis on an already inspected TEST.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import sys
import tempfile
from collections import defaultdict
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

STUDY = Path(__file__).resolve().parents[1] / "post_detection_edge"
sys.path.insert(0, str(STUDY / "code"))
import an_40_signals as search  # noqa: E402
import an_60_final_test as final  # noqa: E402
import pde  # noqa: E402
import trade  # noqa: E402

DEV = "dataset_dev.jsonl.gz"
TEST = "dataset_test.sealed.jsonl.gz"
FOCUS = "L_2x@15m"
HOUR = 3600


def closed_quote(timestamp, closes):
    """The snapshot indexes end-of-hour prices by the hour's *start*."""
    key = (math.floor(timestamp / HOUR) - 1) * HOUR
    price = closes[key]
    if not math.isfinite(price) or price <= 0:
        raise ValueError(f"Invalid SOL price in completed hour {key}")
    return price


def reprice(row, closes):
    cap = row["p0"] * 1e9 * closed_quote(row["t"], closes)
    return {**row, "f": {**row["f"], "mc_usd": cap, "log10_mc_usd": math.log10(cap)}}


def read_inputs():
    lock = json.loads((STUDY / "tables/LOCK.json").read_text())
    snapshot = json.loads((STUDY / "data/SNAPSHOT.json").read_text())
    hashes = {
        "derived/" + DEV: lock["dataset_dev_sha256"],
        "derived/" + TEST: lock["dataset_test_sha256"],
        "data/series.txt.gz": snapshot["files"]["series.txt.gz"]["sha256"],
        "data/sol_usd_hourly.json": "446af62e717426f74158f552991182da112e0c0ae746ed9ea3c0687c9cbcc7aa",
    }
    for path, digest in hashes.items():
        if hashlib.sha256((STUDY / path).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Frozen input changed: {path}")
    dev, test = pde.read_rows(DEV), pde.read_rows(TEST)
    rows = dev + test
    if len({r["mint"] for r in rows}) != len(rows) or len(rows) != snapshot["n_alerts"]:
        raise ValueError("Unexpected alert count or duplicate mint")
    if any(r["split"] != pde.split_of(r["t"]) for r in rows):
        raise ValueError("Invalid chronological split")
    if any(r["split"] == "test" for r in dev) or any(r["split"] != "test" for r in test):
        raise ValueError("TEST and development overlap")
    if any(r["f"]["mc_usd"] != r["p0"] * 1e9 * trade.sol_usd(r["t"]) for r in rows):
        raise ValueError("Baseline no longer uses current-hour SOL close")
    return lock, dev, test


def refit(dev, test):
    # The published search reads only DEV labels. It hashes TEST to identify
    # the dataset in the generated lock. Only the original horizon grid is used.
    with tempfile.TemporaryDirectory() as tmp, patch.multiple(pde, DERIVED=tmp, TABLES=tmp):
        pde.write_rows(DEV, dev)
        pde.write_rows(TEST, test)
        with patch.object(search, "BUDGET", dict.fromkeys(search.BUDGET, 0)), redirect_stdout(io.StringIO()):
            search.main()
        return json.loads((Path(tmp) / "LOCK.json").read_text())


def blocked_tail(observations):
    """Exact upper tail for TP under label exchanges within each cluster-day.

    Fixed margins give integer hypergeometric weights per block. Convolution
    counts all permutations without simulation error. This assumes conditional
    exchangeability, which may still fail under serial dependence.
    """
    strata = defaultdict(list)
    for group, selected, hit in observations:
        strata[group].append((selected, hit))
    ways = {0: 1}
    observed = support = informative = 0
    expected = 0.0
    for block in strata.values():
        n = len(block)
        picks = sum(s for s, _ in block)
        hits = sum(y for _, y in block)
        if picks in (0, n) or hits in (0, n):
            continue  # These blocks add the same constant to every permutation.
        informative += 1
        support += n
        observed += sum(s * y for s, y in block)
        expected += picks * hits / n
        more = defaultdict(int)
        for k in range(max(0, picks + hits - n), min(picks, hits) + 1):
            count = math.comb(hits, k) * math.comb(n - hits, picks - k)
            for x, weight in ways.items():
                more[x + k] += weight * count
        ways = more
    tail = sum(w for x, w in ways.items() if x >= observed) / sum(ways.values())
    return {"informative_blocks": informative, "rows": support, "tp": observed, "expected_tp": expected, "p": tail}


def without_dev_wallets(dev, test):
    """Require known TEST keys and no direct address overlap in either role."""
    seen = {w for r in dev for w in [r["creator"], *r["snipers"]] if w}
    return [r for r in test if r["creator"] and r["snipers"] and all(r["snipers"])
            and seen.isdisjoint([r["creator"], *r["snipers"]])]


def evaluate(lock, rows, series):
    cost = lock["cost_model"]
    primary = cost["primary"]
    strategy = lock["strategies"]
    results = {}
    for sig in lock["signals"]:
        fn = final.member_fn(sig)
        k, h = sig["target"]
        s = final.split_stats(rows, fn, k, h)
        tp, fp, fn_miss, tn = s["k"], s["n"] - s["k"], s["rest_k"], s["rest_n"] - s["rest_k"]
        tr = final.trades(rows, fn, series, strategy[strategy["primary_for_target"][str(h)]],
                          primary["latency_s"], primary["size_usd"], cost)
        results[sig["id"]] = {
            "tp": tp, "fp": fp, "fn": fn_miss, "tn": tn,
            "ci_diff": pde.cluster_boot_rate_diff(s["boot"]),
            "blocked": blocked_tail(((r["cluster"], int(r["t"]) // 86400), fn(r), y)
                                    for r in rows if (y := final.label(r, k, h)) is not None),
            "p": pde.fisher_greater(tp, fp, fn_miss, tn), "trades": tr["n_ok"],
            "censored": tr["n_censored"], "no_entry": tr["n_no_entry"],
            "gross": tr["gross_mean"], "net": tr["net_mean"], "net_ci": tr["net_ci"],
        }
    for result, adj in zip(results.values(), pde.holm([s["p"] for s in results.values()])):
        result["holm_p"] = adj
        lo = result["ci_diff"][0]
        result["survives"] = result["tp"] + result["fp"] >= 30 and adj < 0.05 and lo is not None and lo > 0
        result["edge"] = result["survives"] and result["net_ci"][0] > 0
    for result, adj in zip(results.values(), pde.holm([s["blocked"]["p"] for s in results.values()])):
        result["blocked"]["holm_p"] = adj
    return results


def validate_baseline(results):
    expected = json.loads((STUDY / "derived/final_test_summary.json").read_text())
    if results.keys() != expected.keys() or len(results) != 12:
        raise ValueError("Signal family changed")
    for name, result in results.items():
        old = expected[name]
        counts = [result["tp"], result["tp"] + result["fp"]]
        base = [result["tp"] + result["fn"], sum(result[k] for k in ("tp", "fp", "fn", "tn"))]
        if (counts != old["test"] or base != old["test_base"] or result["trades"] != old["trade"]["n_ok"]
                or result["survives"] != old["survives"] or result["edge"] != old["edge"]
                or not math.isclose(result["net"], old["trade"]["net_mean"], abs_tol=1e-10)
                or not math.isclose(result["holm_p"], old["holm_p"], abs_tol=1e-10)):
            raise ValueError(f"Published baseline did not reproduce: {name}")


def run():
    lock, dev, test = read_inputs()
    # Demand that a refit on the unmodified panel first reproduces the
    # published classifications, allowing last-bit floating-point differences.
    replay = refit(dev, test)
    frozen = {s["id"]: final.member_fn(s) for s in lock["signals"]}
    if replay["search_budget"] != lock["search_budget"]:
        raise ValueError("Original search budget did not reproduce")
    for signal in replay["signals"]:
        fn = final.member_fn(signal)
        if any(frozen[signal["id"]](r) != fn(r) for r in test):
            raise ValueError(f'Original TEST membership did not reproduce: {signal["id"]}')
    series = pde.load_series()
    baseline = evaluate(lock, test, series)
    validate_baseline(baseline)
    updated_dev = [reprice(row, trade.SOLUSD) for row in dev]
    updated_test = [reprice(row, trade.SOLUSD) for row in test]
    updated_lock = refit(updated_dev, updated_test)
    if any(updated_lock[k] != lock[k] for k in ("strategies", "cost_model", "decision_rules")):
        raise ValueError("Strategy, decision rule or cost model changed")
    fitted = {s["id"]: final.member_fn(s) for s in updated_lock["signals"]}
    if frozen.keys() != fitted.keys():
        raise ValueError("Replayed signal family changed")
    with patch.object(trade, "sol_usd", lambda t: closed_quote(t, trade.SOLUSD)):
        corrected = evaluate(updated_lock, updated_test, series)
        # Retrospective subgroup only. A shared key is not proof of control.
        novel = without_dev_wallets(updated_dev, updated_test)
        sub = final.split_stats(novel, fitted[FOCUS], 2.0, 900)
        cost = updated_lock["cost_model"]
        tr = final.trades(novel, fitted[FOCUS], series, updated_lock["strategies"]["HOLD_15m"],
                          cost["primary"]["latency_s"], cost["primary"]["size_usd"], cost)
    flips = {name: sum(fn(r) != fitted[name](u) for r, u in zip(test, updated_test)) for name, fn in frozen.items()}
    pairs = zip(dev + test, updated_dev + updated_test)
    return {
        "alerts": len(dev) + len(test), "test_alerts": len(test),
        "changed_cap": sum(r["f"]["mc_usd"] != u["f"]["mc_usd"] for r, u in pairs),
        "changed_test_membership": flips, "search_budget": updated_lock["search_budget"],
        "headline_rules": [next(s["text"] for s in model["signals"] if s["id"] == lock["headline_signal"])
                           for model in (lock, updated_lock)],
        "published": baseline, "closed_hour": corrected,
        "no_observed_dev_wallet_overlap_15m_ridge": {
            "alerts": len(novel), "hits": sub["k"], "n": sub["n"],
            "rest_hits": sub["rest_k"], "rest_n": sub["rest_n"],
            "ci_diff": pde.cluster_boot_rate_diff(sub["boot"]), "trade": tr,
        },
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
