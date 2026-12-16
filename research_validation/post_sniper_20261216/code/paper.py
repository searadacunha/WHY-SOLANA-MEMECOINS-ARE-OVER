"""Offline, fail-closed paper replay of dated features and exact-amount quotes.

No RPC, signing, daemon or automatic edge declaration. Amounts are atomic units.
Source hashes prove provenance, not the correctness of the upstream decoder.
"""

from __future__ import annotations

import argparse
import hashlib
import heapq
import json
import math
import statistics
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

STUDY = Path(__file__).resolve().parents[1]
LAMPORTS = 1_000_000_000
RULE_FIELDS = {
    "fresh_funding": ("fresh_funded_wallets", "fresh_history_complete"),
    "dormant_return": ("dormant_days", "dormancy_history_complete"),
    "external_demand": ("external_buyers_60s", "external_net_sol_60s"),
    "inventory_retained": ("group_sold_fraction",),
    "migration_liquidity": ("migrated", "pool_reserve_sol"),
    "dispersed_flow": ("buy_hhi", "sell_hhi", "exit_top_share"),
    "group_repeat": ("previous_five_net",),
    "late_buyer": ("buyer", "buyer_buy_at", "anchor_at", "anchor_kind"),
}


def finite(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("Expected finite numeric measurement")
    return value


def atomic(value):
    if type(value) is not int or value < 0:
        raise ValueError("Expected nonnegative integer atomic amount")
    return value


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_snapshot(root):
    root = root.resolve()
    manifest = json.loads((root / "manifest.json").read_text())
    for key in ("run_id", "schema_version", "code_sha", "period", "collected_at", "sources", "coverage", "status"):
        if key not in manifest:
            raise ValueError(f"Missing manifest field {key}")
    if manifest["schema_version"] != "wsmo-post-sniper-input/1":
        raise ValueError("Snapshot requires an explicitly versioned upstream adapter")
    sources = manifest["sources"]
    for rel, expected in sources.items():
        path = (root / rel).resolve()
        if not path.is_relative_to(root) or not path.is_file() or digest(path) != expected:
            raise ValueError(f"Missing, escaped or changed source: {rel}")
    if not {"events.json", "quotes.json", "nomination.json"} <= sources.keys():
        raise ValueError("Unhashed input")
    return manifest, *(json.loads((root / name).read_text()) for name in
                       ("events.json", "quotes.json", "nomination.json"))


def signal(event, rule, nomination):
    """None is unidentifiable, False is a measured absence, True is an alert."""
    observed = finite(event["available_at"])
    vals = {}
    for name in RULE_FIELDS[rule]:
        feature = event["features"].get(name)
        if feature is None:
            return None
        for key in ("available_at", "window_start", "window_end"):
            finite(feature[key])
        if (feature["available_at"] > observed or feature["window_end"] > feature["available_at"]
                or feature["window_start"] > feature["window_end"]):
            raise ValueError(f"Future or reversed feature: {name}")
        if feature["complete"] is not True:
            return None
        vals[name] = feature["value"]
    features = event["features"]
    if rule in ("external_demand", "inventory_retained", "dispersed_flow"):
        start = finite(event["first_snipe_at"])
        if any(features[k]["window_start"] != start or features[k]["window_end"] != start + 60
               for k in RULE_FIELDS[rule]):
            raise ValueError("Requires the first completed 60-second post-snipe window")
    if rule == "fresh_funding":
        f = features["fresh_funded_wallets"]
        if f["window_end"] != event["event_at"] or f["window_start"] != event["event_at"] - 3600:
            raise ValueError("Funding requires the preceding hour")
        return atomic(vals["fresh_funded_wallets"]) >= 2 if vals["fresh_history_complete"] is True else None
    if rule == "dormant_return":
        days = finite(vals["dormant_days"])
        f = features["dormant_days"]
        if days < 0 or f["window_end"] != event["event_at"] or f["window_start"] > event["event_at"] - days * 86400:
            raise ValueError("Dormancy must have a fully covered lookback")
        return days >= 7 if vals["dormancy_history_complete"] is True else None
    if rule == "external_demand":
        return finite(vals["external_buyers_60s"]) >= 5 and finite(vals["external_net_sol_60s"]) >= 1
    if rule == "inventory_retained":
        fraction = finite(vals["group_sold_fraction"])
        if not 0 <= fraction <= 1:
            raise ValueError("Invalid inventory fraction")
        return fraction <= 0.5
    if rule == "migration_liquidity":
        if observed - features["pool_reserve_sol"]["window_end"] > 2:
            return None
        return vals["migrated"] is True and finite(vals["pool_reserve_sol"]) >= 100
    if rule == "dispersed_flow":
        values = [finite(vals[k]) for k in ("buy_hhi", "sell_hhi", "exit_top_share")]
        if not all(0 < v <= 1 for v in values):
            raise ValueError("Concentration needs positive observed flow")
        return all(v <= limit for v, limit in zip(values, (0.25, 0.5, 0.5)))
    if rule == "group_repeat":
        previous = vals["previous_five_net"]
        if len(previous) != 5:
            return None
        if len({x["mint"] for x in previous}) != 5 or event["mint"] in {x["mint"] for x in previous}:
            raise ValueError("Repeated or current launch in past outcomes")
        if any(finite(x["settled_at"]) > finite(x["available_at"]) or x["available_at"] > observed
               or x["rule"] != "group_reference" or x["group"] != event["group"] or x["status"] != "closed"
               for x in previous):
            raise ValueError("Future or different-rule outcome")
        if [x["available_at"] for x in previous] != sorted(x["available_at"] for x in previous):
            raise ValueError("Past outcomes must be ordered")
        values = [finite(x["net"]) for x in previous]
        return sum(x > 0 for x in values) >= 3 and statistics.median(values) > 0
    buyer = vals["buyer"]
    if vals["anchor_kind"] not in ("first_snipe", "own_entry"):
        raise ValueError("Unknown late-buyer anchor")
    bought, anchor = finite(vals["buyer_buy_at"]), finite(vals["anchor_at"])
    if bought > observed or anchor > observed:
        raise ValueError("Future buy or anchor")
    return buyer in nomination["wallets"].get(event["group"], []) and 0 < bought - anchor <= 300


def metrics(values):
    if not values:
        return {"n": 0, "mean": None, "median": None, "loss_probability": None,
                "worst": None, "expected_shortfall_5pct": None}
    ordered = sorted(values)
    tail = ordered[:max(1, math.ceil(len(values) * 0.05))]
    return {"n": len(values), "mean": statistics.mean(values), "median": statistics.median(values),
            "loss_probability": sum(x < 0 for x in values) / len(values),
            "worst": ordered[0], "expected_shortfall_5pct": statistics.mean(tail)}


def validate(events, quotes, nomination, manifest):
    for key in ("run_id", "schema_version", "code_sha", "period", "collected_at", "sources", "coverage", "status"):
        if key not in manifest:
            raise ValueError(f"Missing manifest field {key}")
    if manifest["schema_version"] != "wsmo-post-sniper-input/1" or manifest["status"] not in ("complete", "synthetic"):
        raise ValueError("Unsupported or incomplete snapshot")
    collected = finite(manifest["collected_at"])
    start, end = map(finite, manifest["period"])
    if start > end or end > collected or manifest["coverage"].get("complete") is not True:
        raise ValueError("Coverage cannot establish an observable universe")
    known_hashes = set(manifest["sources"].values())
    finite(nomination["frozen_at"])
    finite(nomination["test_start"])
    finite(nomination["test_end"])
    if not nomination["frozen_at"] < nomination["test_start"] < nomination["test_end"]:
        raise ValueError("Nomination must precede the test")
    if nomination["scope"] not in ("A", "B") or not nomination["groups"]:
        raise ValueError("Precisely identified group membership required")
    if nomination["scope"] == "A" and len(nomination["groups"]) != 1:
        raise ValueError("A reserves one preselected group")
    if nomination["scope"] == "B":
        if nomination["funding_coverage_complete"] is not True:
            raise ValueError("B requires known connected funding networks")
        for name in ("development_components", "selection_components"):
            if set(nomination[name]).intersection(nomination["test_components"]):
                raise ValueError("Development/selection and test funding networks overlap")
        if set(nomination["groups"]).intersection(nomination["development_groups"] + nomination["selection_groups"]):
            raise ValueError("Development/selection and test groups overlap")
    for group in nomination["groups"].values():
        if not group["members"] or finite(group["available_at"]) > nomination["frozen_at"]:
            raise ValueError("Undated or empty group membership")
        if group["source_sha256"] not in known_hashes:
            raise ValueError("Unverified registry source")
        if group["funding_component"] not in nomination["test_components"]:
            raise ValueError("Unregistered group-to-component mapping")
    if not set(nomination["wallets"]) <= set(nomination["groups"]):
        raise ValueError("Nominee wallets must have an explicit group mapping")
    ids = set()
    for e in events:
        if not e["id"] or e["id"] in ids:
            raise ValueError("Duplicate event ID")
        ids.add(e["id"])
        if finite(e["event_at"]) > finite(e["available_at"]):
            raise ValueError("Event observed before it occurred")
        if not start <= e["event_at"] <= e["available_at"] <= end:
            raise ValueError("Event is outside snapshot coverage")
        if finite(e["group_available_at"]) > e["available_at"]:
            raise ValueError("Future group attribution")
        if e["source_sha256"] not in known_hashes:
            raise ValueError("Unverified event source")
        if e["group"] in nomination["groups"]:
            group = nomination["groups"][e["group"]]
            if (e["group_available_at"] != group["available_at"]
                    or e["group_member"] not in group["members"]
                    or e["funding_component"] != group["funding_component"]):
                raise ValueError("Event does not match the dated nominated group")
        for f in e["features"].values():
            if f["source_sha256"] not in known_hashes:
                raise ValueError("Unverified feature source")
    ids = set()
    for q in quotes:
        if q["id"] in ids:
            raise ValueError("Duplicate quote ID")
        ids.add(q["id"])
        if q["side"] not in ("entry", "exit") or q["status"] not in ("ok", "no_route", "failed"):
            raise ValueError("Unsupported quote status or mechanism")
        if q["mechanism"] != "atomic_exact_in" or q["fees_and_impact_included"] is not True:
            raise ValueError("Explicit atomic exact-in net quote required")
        if finite(q["state_at"]) > finite(q["received_at"]):
            raise ValueError("Quote state is in the future")
        if not start <= q["state_at"] <= q["received_at"] <= end:
            raise ValueError("Quote is outside snapshot coverage")
        atomic(q["in_amount"])
        atomic(q["network_fee_lamports"])
        atomic(q["tip_lamports"])
        atomic(q["out_amount"])
        if q["source_sha256"] not in known_hashes:
            raise ValueError("Unverified quote source")
        if q["status"] != "ok" and q["out_amount"]:
            raise ValueError("Atomic failure cannot partially fill")
        if q["status"] == "no_route" and (q["network_fee_lamports"] or q["tip_lamports"]):
            raise ValueError("A non-submitted no-route quote cannot charge network fees")


def replay(events, quotes, nomination, manifest, config, rule):
    validate(events, quotes, nomination, manifest)
    if manifest["status"] != "synthetic":
        raise ValueError("Real paper replay is blocked until the upstream adapter and terminal analysis are frozen")
    if rule not in config["rules"]:
        raise ValueError("Unregistered rule")
    p = config["paper"]
    size = round(p["size_sol"] * LAMPORTS)
    max_fee = round(p["max_network_tip_sol_per_leg"] * LAMPORTS)
    cash = round(p["initial_sol"] * LAMPORTS)
    initial = cash
    indexed = defaultdict(list)
    for q in sorted(quotes, key=lambda x: (x["received_at"], x["id"])):
        indexed[q["mint"], q["side"], q["in_amount"]].append(q)

    def quote(mint, side, amount, ready, deadline):
        return next((q for q in indexed[mint, side, amount]
                     if ready <= q["received_at"] <= deadline
                     and q["received_at"] - q["state_at"] <= p["quote_max_age_s"]), None)

    decisions, queue, positions, seen_mints = [], [], {}, set()
    realized = 0
    status_counts = Counter()
    peak = initial
    max_dd = 0.0
    equity = initial
    for e in events:
        if not nomination["test_start"] <= e["event_at"] <= e["available_at"] < nomination["test_end"]:
            status_counts["outside_test"] += 1
            continue
        if e["group"] not in nomination["groups"]:
            status_counts["outside_nominated_groups"] += 1
            continue
        if e["funding_component"] not in nomination["test_components"]:
            raise ValueError("Unregistered funding component")
        s = signal(e, rule, nomination)
        if s is not True:
            status_counts["missing_features" if s is None else "no_signal"] += 1
            continue
        heapq.heappush(queue, (e["available_at"] + p["decision_delay_s"], 1, e["mint"], e["id"], e))
    while queue:
        now, kind, mint, eid, e = heapq.heappop(queue)
        if kind == 0:
            pos = positions[mint]
            q = e
            fees = q["network_fee_lamports"] + q["tip_lamports"]
            if q["status"] == "ok":
                received = q["out_amount"] * (10000 - p["slippage_bps"]) // 10000
                cash += received - fees
                net = received - fees - size - pos["entry_fees"]
                pos.update(status="closed", exit_at=now, exit_quote=q["id"], net_sol=net / LAMPORTS,
                           net_return=net / size)
                equity += net + pos["entry_fees"]
                realized += net + pos["entry_fees"]
                del positions[mint]
            else:
                cash -= fees
                pos.update(status="exposed_exit_failed" if q["status"] == "failed" else "exposed_no_route",
                           exit_attempt_fees=fees, exit_quote=q["id"])
                equity -= fees
                realized -= fees
            peak = max(peak, equity)
            max_dd = max(max_dd, (peak - equity) / peak)
            continue
        if kind == 1:
            if mint in seen_mints:
                status_counts["duplicate_mint_signal"] += 1
                continue
            seen_mints.add(mint)
            q = quote(mint, "entry", size, now, e["available_at"] + p["entry_expiry_s"])
            if q is None:
                status_counts["unidentifiable_entry"] += 1
                continue
            heapq.heappush(queue, (q["received_at"], 2, mint, eid, {"event": e, "quote": q}))
            continue
        event, q = e["event"], e["quote"]
        fees = q["network_fee_lamports"] + q["tip_lamports"]
        if fees > max_fee:
            status_counts["fee_policy_rejected"] += 1
            continue
        # Reserve one maximum exit fee per open position; unavailable capital is never reused.
        if len(positions) >= p["max_positions"] or cash < size + fees + (len(positions) + 1) * max_fee:
            status_counts["budget_rejected"] += 1
            continue
        if q["status"] != "ok":
            cash -= fees
            equity -= fees
            realized -= fees
            peak = max(peak, equity)
            max_dd = max(max_dd, (peak - equity) / peak)
            decisions.append({"mint": mint, "group": event["group"], "status": q["status"],
                              "entry_at": now, "net_sol": -fees / LAMPORTS, "net_return": None})
            continue
        amount = q["out_amount"] * (10000 - p["slippage_bps"]) // 10000
        if not amount:
            raise ValueError("Positive entry must acquire tokens")
        cash -= size + fees
        equity -= fees
        realized -= fees
        peak = max(peak, equity)
        max_dd = max(max_dd, (peak - equity) / peak)
        pos = {"mint": mint, "group": event["group"], "funding_component": event["funding_component"],
               "event_id": event["id"], "anchor_kind": event["features"].get("anchor_kind", {}).get("value"),
               "buyer": event["features"].get("buyer", {}).get("value"),
               "status": "exposed_missing_exit", "entry_at": now,
               "entry_quote": q["id"], "entry_fees": fees, "quantity": amount, "net_sol": None,
               "net_return": None, "observation_delay_s": event["available_at"] - event["event_at"],
               "decision_delay_s": now - event["available_at"], "total_delay_s": now - event["event_at"]}
        positions[mint] = pos
        decisions.append(pos)
        ready = now + p["hold_s"]
        out = quote(mint, "exit", amount, ready, ready + p["exit_expiry_s"])
        if out is not None:
            if out["network_fee_lamports"] + out["tip_lamports"] > max_fee:
                pos["status"] = "exposed_exit_fee_policy"
            else:
                heapq.heappush(queue, (out["received_at"], 0, mint, eid, out))
    for d in decisions:
        status_counts[d["status"]] += 1
    closed = [d for d in decisions if d["status"] == "closed"]
    event_by_id = {e["id"]: e for e in events}
    for d in decisions:
        if "event_id" not in d or rule != "late_buyer":
            continue
        event = event_by_id[d["event_id"]]
        d["anchor_at"] = event["features"]["anchor_at"]["value"]
        followup = event.get("buyer_followup")
        d["buyer_sold_before_exit"] = None
        if followup is not None and d["status"] == "closed":
            if finite(followup["observed_through"]) > manifest["collected_at"]:
                raise ValueError("Future wallet follow-up coverage")
            sales = []
            for sale in followup["sales"]:
                if (sale["wallet"] != d["buyer"] or sale["source_sha256"] not in manifest["sources"].values()
                        or not finite(sale["event_at"]) <= finite(sale["available_at"]) <= manifest["collected_at"]):
                    raise ValueError("Invalid wallet follow-up sale")
                if d["entry_at"] <= sale["event_at"] <= d["exit_at"]:
                    sales.append(sale)
            d["observed_buyer_sales_before_exit"] = sales
            if followup["complete"] is True and followup["observed_through"] >= d["exit_at"]:
                d["buyer_sold_before_exit"] = bool(sales)
    by_group = {g: metrics([d["net_return"] for d in closed if d["group"] == g])
                for g in nomination["groups"]}
    return {
        "run_id": config["run_id"], "schema_version": config["schema_version"],
        "status": "NO_EDGE_VALIDATED", "scope": nomination["scope"], "rule": rule,
        "source_run_id": manifest["run_id"], "input_manifest": manifest,
        "events": len(events), "counts": dict(status_counts), "trades": decisions,
        "closed_trade_metrics": metrics([d["net_return"] for d in closed]), "by_group": by_group,
        "by_anchor": {anchor: metrics([d["net_return"] for d in closed if d["anchor_kind"] == anchor])
                      for anchor in ("first_snipe", "own_entry")},
        "cash_sol": cash / LAMPORTS, "exposed_positions": len(positions),
        "realized_pnl_sol": realized / LAMPORTS,
        "conservative_equity_sol": (cash - len(positions) * max_fee) / LAMPORTS,
        "conservative_pnl_sol": (cash - len(positions) * max_fee - initial) / LAMPORTS,
        "settled_equity_drawdown": max_dd,
        "limitations": ["Quotes are simulated opportunities, not demonstrated fills.",
                        "Unresolved inventory is retained; zero liquidation value is a sensitivity.",
                        "No terminal inference, matching or edge promotion is implemented."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--rule", choices=list(RULE_FIELDS), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    manifest, events, quotes, nomination = load_snapshot(args.snapshot)
    config = json.loads((STUDY / "config.json").read_text())
    if manifest["collected_at"] < nomination["test_end"] + config["paper"]["hold_s"] + 60:
        raise ValueError("Single terminal analysis only: test and last holding window must be finished")
    result = replay(events, quotes, nomination, manifest, config, args.rule)
    result["code_sha"] = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=STUDY, text=True).strip()
    result["config_sha256"] = digest(STUDY / "config.json")
    result["nomination_sha256"] = digest(args.snapshot / "nomination.json")
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "paper.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    from registre import enregistrer
    enregistrer(str(STUDY), test=f"paper_{nomination['scope']}_{args.rule}", declare=False,
                n=len(events), agent="Codex", sortie=str((args.out / "paper.json").resolve()),
                donnees="synthetiques" if manifest["status"] == "synthetic" else "reelles",
                params={"scope": nomination["scope"], "rule": args.rule,
                        "input_sha256": digest(args.snapshot / "manifest.json")},
                note="Terminal descriptive simulation; inferential gates not implemented; no edge validation.")
    print(json.dumps({"status": result["status"], "counts": result["counts"], "out": str(args.out)}))


if __name__ == "__main__":
    main()
