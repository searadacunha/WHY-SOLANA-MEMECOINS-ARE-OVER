"""Registered descriptive replay. Historical TEST is already development data."""

from __future__ import annotations

import heapq
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
from unittest.mock import patch

from paper import STUDY, digest, metrics
from registre import enregistrer

ROOT = STUDY.parents[1]
sys.path.insert(0, str(ROOT / "research_validation"))
import closed_hour_replay as old  # noqa: E402


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def summarize(trades):
    ok = [t for t in trades if t["status"] == "ok"]
    out = {"alerts": len(trades), "statuses": dict(Counter(t["status"] for t in trades)),
           "observed_net": metrics([t["net"] for t in ok]),
           "groups": len({t["group"] for t in trades}), "days": len({t["day"] for t in trades}),
           "unique_mints": len({t["mint"] for t in trades})}
    if not ok:
        return out
    out["pointwise_cluster_ci"] = old.pde.cluster_boot_mean([(t["group"], t["net"]) for t in ok])
    out["pointwise_day_ci"] = old.pde.cluster_boot_mean([(t["day"], t["net"]) for t in ok])
    grouped, days = defaultdict(list), defaultdict(list)
    for t in ok:
        grouped[t["group"]].append(t["net"])
        days[t["day"]].append(t["net"])
    out["by_group"] = {g: metrics(v) for g, v in sorted(grouped.items())}
    out["by_day"] = {g: metrics(v) for g, v in sorted(days.items())}
    dominant = min(grouped, key=lambda g: (-len(grouped[g]), g))
    best_day = min(days, key=lambda d: (-sum(days[d]), d))
    best = min(ok, key=lambda t: (-t["net"], t["mint"]))
    out["dominant_group"] = dominant
    out["dominant_trade_share"] = len(grouped[dominant]) / len(ok)
    out["without_best_token"] = metrics([t["net"] for t in ok if t["mint"] != best["mint"]])
    out["without_best_day"] = metrics([t["net"] for t in ok if t["day"] != best_day])
    out["without_dominant_group"] = metrics([t["net"] for t in ok if t["group"] != dominant])
    out["all_alerts_missing_at_total_loss"] = (sum(t["net"] for t in ok) - len(trades) + len(ok)) / len(trades)
    out["all_alerts_optimistic_capped_bound"] = old.capped_best_case(
        len(trades), len(ok), out["observed_net"]["mean"], 2)
    out["bound_note"] = ("Missing at -100% excludes unknown failed fees; "
                         "only an assumed sensitivity, not a strict lower bound.")
    return out


def portfolio(trades, alert_end, price_end):
    """Historical cash diagnostic, no future coverage filter for admission."""
    cash, initial, size = 5000.0, 5000.0, 500.0
    equity, peak, dd = initial, initial, 0.0
    positions, queue, counts = {}, [], Counter()
    for t in trades:
        if t["entry_at"] is None:
            counts["missing_entry"] += 1
        else:
            heapq.heappush(queue, (t["entry_at"], 1, t["alert_at"], t["mint"], t))
    while queue:
        _, kind, _, mint, t = heapq.heappop(queue)
        if kind == 0:
            cash += size * (1 + t["net"]) + t["fixed_fee_usd"]
            equity += size * t["net"] + t["fixed_fee_usd"]
            peak = max(peak, equity)
            dd = max(dd, (peak - equity) / peak)
            del positions[mint]
            counts["settled"] += 1
            continue
        reserved_exit_fees = sum(pos["fixed_fee_usd"] for pos in positions.values())
        if len(positions) == 10 or cash < size + 2 * t["fixed_fee_usd"] + reserved_exit_fees:
            counts["budget_rejected"] += 1
            continue
        cash -= size + t["fixed_fee_usd"]
        equity -= t["fixed_fee_usd"]
        peak = max(peak, equity)
        dd = max(dd, (peak - equity) / peak)
        positions[mint] = t
        counts["entered"] += 1
        if t["status"] == "ok":
            heapq.heappush(queue, (t["exit_at"], 0, t["alert_at"], mint, t))
    exit_reserve = sum(t["fixed_fee_usd"] for t in positions.values())
    return {"initial_usd": initial, "size_usd": size, "max_positions": 10,
            "counts": dict(counts), "cash_usd": cash, "settled_pnl_usd": equity - initial,
            "exposed_positions": len(positions), "conservative_pnl_usd": cash - initial - exit_reserve,
            "settled_equity_drawdown": dd, "last_alert": iso(alert_end), "price_snapshot_end": iso(price_end),
            "last_simulated_exit": iso(max((t["exit_at"] for t in trades if t["exit_at"]), default=alert_end)),
            "limitation": ("Estimated fixed fees are debited at entry and reserved for exits. "
                           "Actual failed fees and intra-trade mark-to-market are unknown. "
                           "This is not executable portfolio PnL.")}


def planning(config):
    z = statistics.NormalDist().inv_cdf(1 - config["alpha"] / config["family_comparisons"])
    zpower = statistics.NormalDist().inv_cdf(config["power"])
    return {"simultaneous_one_sided_z": z,
            "independent_units_for_precision": math.ceil(
                (z * config["design_sd"] / config["precision_half_width"]) ** 2),
            "independent_units_for_80pct_power": math.ceil(
                ((z + zpower) * config["design_sd"] / config["minimum_useful_mean_net"]) ** 2),
            "assumption": ("Normal approximation, SD=1, independent units, no design effect. "
                           "Actual clustered/fat-tailed power is not established.")}


@contextmanager
def count_estimators():
    """Count nested legacy validation and all descriptive estimator calls, without editing them."""
    counts = Counter()
    functions = {
        old.pde.auc: "auc", old.pde.fisher_greater: "fisher",
        old.pde.rate_cell: "rate_computations_including_display_repeats",
        old.pde.cluster_boot_mean: "bootstrap_mean", old.pde.cluster_boot_rate_diff: "bootstrap_rate_difference",
        old.blocked_tail: "blocked_tail", old.capped_best_case: "capped_bound",
        old.final.split_stats: "split_stats", old.final.trades: "trade_summary",
        metrics: "descriptive_metrics", portfolio: "portfolio",
    }
    codes = {fn.__code__: name for fn, name in functions.items()}
    search_file = old.search.__file__

    def profile(frame, event, arg):
        if event != "return":
            return
        name = codes.get(frame.f_code)
        if name:
            counts[name] += 1
        elif frame.f_code.co_filename == search_file and frame.f_code.co_name == "val_of":
            counts["legacy_rule_validation"] += 1

    if sys.getprofile() is not None:
        raise RuntimeError("Refuse to replace an existing profiler")
    sys.setprofile(profile)
    try:
        yield counts
    finally:
        sys.setprofile(None)


def analyze(counts):
    config = json.loads((STUDY / "config.json").read_text())
    provenance = json.loads((STUDY / "provenance.json").read_text())
    replay = old.run()
    lock, dev, test = old.read_inputs()
    updated_dev = [old.reprice(r, old.trade.SOLUSD) for r in dev]
    updated_test = [old.reprice(r, old.trade.SOLUSD) for r in test]
    corrected = old.refit(updated_dev, updated_test)
    series = old.pde.load_series()
    diagnostics = {}
    with patch.object(old.trade, "sol_usd", lambda t: old.closed_quote(t, old.trade.SOLUSD)):
        for rule in ("R_2x@5m", "L_2x@15m"):
            sig = next(s for s in corrected["signals"] if s["id"] == rule)
            member = old.final.member_fn(sig)
            cost = corrected["cost_model"]
            strategy = corrected["strategies"][corrected["strategies"]["primary_for_target"][str(sig["target"][1])]]
            trades = []
            for row in updated_test:
                if not member(row):
                    continue
                points = series.get(row["mint"], [])
                entry = old.pde.entry_point(points, cost["primary"]["latency_s"])
                s = old.trade.simulate(points, row["fine"], cost["primary"]["latency_s"],
                                       strategy["tp"], strategy["sl"], strategy["timeout_s"])
                t = {"mint": row["mint"], "group": row["cluster"], "day": int(row["t"]) // 86400,
                     "alert_at": row["t"], "entry_at": row["t"] + entry[0] if entry else None,
                     "status": s["status"], "net": None, "exit_at": None,
                     "fixed_fee_usd": cost["fixed_sol_per_tx"] * old.trade.sol_usd(row["t"])}
                if s["status"] == "ok":
                    t["net"] = old.trade.net_return(s["gross"], s["entry_mult"], row["p0"],
                                                    row["f"]["p0_source"], row["t"], 500, cost)
                    t["exit_at"] = t["entry_at"] + s["dt"]
                trades.append(t)
            summary = summarize(trades)
            if not math.isclose(summary["observed_net"]["mean"], replay["closed_hour"][rule]["net"]):
                raise ValueError("Per-launch and PR27 returns disagree")
            snapshot = json.loads((old.STUDY / "data/SNAPSHOT.json").read_text())
            diagnostics[rule] = {"rule": sig["text"], "summary": summary,
                                 "portfolio": portfolio(trades, max(r["t"] for r in test), snapshot["t_snap"]),
                                 "trades": trades}
    sources = {str(path.relative_to(ROOT)): digest(path) for path in (
        old.STUDY / "derived" / old.DEV, old.STUDY / "derived" / old.TEST,
        old.STUDY / "data/series.txt.gz", old.STUDY / "data/sol_usd_hourly.json",
        old.STUDY / "data/SNAPSHOT.json", old.STUDY / "tables/LOCK.json")}
    comparison_terms = {"original_search_budget": sum(lock["search_budget"].values()),
                        "corrected_search_budget_two_runs": 2 * sum(corrected["search_budget"].values()),
                        "estimator_calls_including_repeats": dict(sorted(counts.items()))}
    comparisons = (comparison_terms["original_search_budget"] + comparison_terms["corrected_search_budget_two_runs"]
                   + sum(counts.values()))
    out = {"schema_version": config["schema_version"], "run_id": config["run_id"],
           "code_sha": provenance["code_sha"], "status": "NO_EDGE_VALIDATED",
           "classification": "EXPLORATORY",
           "period": {s: [iso(min(r["t"] for r in dev + test if r["split"] == s)),
                          iso(max(r["t"] for r in dev + test if r["split"] == s))] for s in ("train", "val", "test")},
           "collected_at": json.loads((old.STUDY / "data/SNAPSHOT.json").read_text())["t_snap_utc"],
           "source_manifest": sources, "config_sha256": digest(STUDY / "config.json"),
           "coverage": ("1657 detector-selected alerts, not a census of launches; "
                        "missing executions remain unidentified."),
           "rpc_attempts": 0, "rpc_credits": 0, "planning": planning(config),
           "comparison_accounting": comparison_terms, "n_comparisons": comparisons,
           "effective_independent_units": None,
           "comparison_note": ("Conservative invocation accounting includes repeated searches and estimators. "
                               "Group/day counts are observed counts, not estimates of effective sample size."),
           "pr27_replay": replay, "diagnostics": diagnostics}
    path = STUDY / "derived/history.json"
    path.parent.mkdir(exist_ok=True)
    if path.exists():
        raise FileExistsError("Preserve prior run; use fresh reproduction directory")
    path.write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    enregistrer(str(STUDY), test="historical_replay_and_two_diagnostics", declare=False,
                n=len(dev) + len(test),
                agent="Codex", n_comparaisons=comparisons, sortie="derived/history.json",
                params={"searches": 3, "rules": ["R_2x@5m", "L_2x@15m"], "rpc_attempts": 0},
                note=("Exhausted historical panel. Includes repeated original searches conservatively; "
                      "no confirmatory p-value."))
    print(json.dumps({"status": out["status"], "output": "derived/history.json", "comparisons": comparisons}))


def run():
    with count_estimators() as counts:
        analyze(counts)


if __name__ == "__main__":
    run()
