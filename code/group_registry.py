"""Offline, case-sensitive inventory of pinned public archives. No RPC or owner clustering."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timedelta, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from forensics_v2.decode import b58decode, decode  # noqa: E402

STUDY = "investigations/group_registry_20261216"
ANSEM = "investigations/ansem_network/"
MINT = "9cRCn9rGT8V2imeM2BaKs13yhMEais3ruM3rPvTGpump"
BY4 = "BY4StcU9Y2BpgH8quZzorg31EGE4L1rjomN8FNsCBEcx"
GROUPS = {
    "Deployer family": "ansem_deployer_network",
    "Ansem wallet and exits": "claimed_wallet_and_flow_recipients",
    "Served by the Ansem wallet on 28 June": "gift_recipients",
    "Early holders and first buyers": "token_traders",
    "Others: other senders, fee pushers, denied wallet": "other_unresolved",
    "Services and pools": "infrastructure",
}


def utc(value):
    if isinstance(value, int):
        return datetime.fromtimestamp(value, timezone.utc)
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return result.replace(tzinfo=timezone.utc) if result.tzinfo is None else result.astimezone(timezone.utc)


def iso(value):
    return utc(value).isoformat().replace("+00:00", "Z")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def address(value):
    if not isinstance(value, str) or len(b58decode(value)) != 32:
        raise ValueError("invalid full Solana address")
    return value  # Base58 is case-sensitive; never normalize.


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def window_rows(rows, field, reference, days):
    end = utc(reference)
    start = end - timedelta(days=days)
    return [r for r in rows if r[field] is not None and start <= utc(r[field]) <= end]


def causal_edges(edges, decision):
    return [e for e in edges if e["available_at"] and e["event_end_utc"]
            and utc(e["available_at"]) <= utc(decision) and utc(e["event_end_utc"]) <= utc(decision)]


def raw_transactions(archives):
    """Deduplicate archives but reject inconsistent transaction identity or content."""
    transactions = {}
    for source, data in archives:
        if not isinstance(data, (dict, list)) or not data:
            raise ValueError("empty or invalid required archive: " + source)
        pairs = data.items() if isinstance(data, dict) else [(None, tx) for tx in data]
        for key, tx in pairs:
            if not isinstance(tx, dict) or not isinstance(tx.get("meta"), dict) or "err" not in tx["meta"]:
                raise ValueError("missing transaction or metadata: " + source)
            signature = tx["transaction"]["signatures"][0]
            if key is not None and key != signature:
                raise ValueError("signature key disagrees with transaction")
            if tx.get("blockTime") is None or not isinstance(tx.get("slot"), int):
                raise ValueError("missing event time or slot")
            message = tx["transaction"]["message"]
            if "numRequiredSignatures" not in message.get("header", {}):
                raise ValueError("missing signer header")
            instructions = message["instructions"] + [ix for group in tx["meta"].get("innerInstructions") or []
                                                       for ix in group["instructions"]]
            if any(not isinstance(ix.get("data"), str) or not isinstance(ix.get("accounts"), list)
                   or not isinstance(ix.get("programIdIndex"), int) for ix in instructions):
                raise ValueError("missing raw instruction fields")
            # transactionIndex is RPC metadata, not part of the signed message.
            body = {k: v for k, v in tx.items() if k != "transactionIndex"}
            body["meta"] = dict(tx["meta"])
            if body["meta"].get("rewards") in (None, []):
                body["meta"]["rewards"] = []
            if signature in transactions:
                if transactions[signature][0] != body:
                    raise ValueError("conflicting copies of " + signature)
                transactions[signature][1].append(source)
            else:
                transactions[signature] = (body, [source])
    return transactions


def transfer_edges(decoded, registry, sources, available_at):
    result = []
    if not decoded.ok:
        return result
    for transfer in decoded.transfers:
        src, dst = transfer.src, transfer.dst
        mentions = {src, dst, transfer.src_owner, transfer.dst_owner}
        if not src or not dst or not transfer.amount or not (mentions & registry.keys()):
            continue
        direct = (transfer.kind == "sol_transfer" and "." not in transfer.path
                  and src in decoded.signers and not decoded.venues)
        result.append({
            "source": src, "target": dst, "kind": transfer.kind,
            "source_owner_snapshot": transfer.src_owner, "target_owner_snapshot": transfer.dst_owner,
            "owner_mapping": "snapshot only; instruction-time ownership not established",
            "amount_raw": transfer.amount, "mint": transfer.mint,
            "event_start_utc": iso(decoded.block_time), "event_end_utc": iso(decoded.block_time),
            "slot": decoded.slot, "signature": decoded.signature, "instruction_path": transfer.path,
            "source_signed": src in decoded.signers, "external_signed_sol_transfer": direct,
            "evidence": "RECOMPUTED_INSTRUCTION_FROM_ARCHIVED_RPC",
            "sources": sources, "available_at": available_at,
            "owner_merge_allowed": False, "bundle_status": "unknown", "bundle_id": None,
        })
    return result


def transaction_mentions(tx, decoded):
    snapshots = (tx["meta"].get("preTokenBalances") or []) + (tx["meta"].get("postTokenBalances") or [])
    return set(decoded.keys) | {row["owner"] for row in snapshots if row.get("owner")}


def activity_row(entity, transactions, launches, reference, days):
    key = entity["address"]
    rows = window_rows([r for r in transactions if key in r["involved"]], "utc", reference, days)
    created = window_rows([r for r in launches if r["creator"] == key], "utc", reference, days)
    times = sorted([r["utc"] for r in rows] + [r["utc"] for r in created])
    balances = sorted([r for r in rows if key in r.get("native_post_balances", {})],
                      key=lambda r: (r["utc"], r["slot"]))
    latest = balances[-1] if balances else None
    ambiguous_balance = latest is not None and sum(r["slot"] == latest["slot"] for r in balances) > 1
    if ambiguous_balance:
        # shortcut: no within-slot order, require a verified transaction index before choosing a balance.
        latest = None
    return {
        "address": key, "group_id": entity["group_id"], "days": days,
        "window_start": iso(int((utc(reference) - timedelta(days=days)).timestamp())),
        "window_end": reference, "raw_transaction_involvements": len(rows),
        "signed_raw_transactions": sum(key in r["signers"] for r in rows),
        "failed_raw_transactions": sum(not r["ok"] for r in rows),
        "reported_launch_rows": len(created),
        "first_observed_event": times[0] if times else None,
        "last_observed_event": times[-1] if times else None,
        "status": "OBSERVED_IN_PARTIAL_ARCHIVE" if times else "ACTIVITY_UNKNOWN",
        "coverage": "selected records; no continuous interval certified",
        "wallet_creation": None, "last_buy": None, "last_sale": None,
        "current_balance": None, "receipts_total": None, "exits_total": None, "bridges": None,
        "last_observed_native_balance_lamports": latest["native_post_balances"][key] if latest else None,
        "balance_snapshot_utc": latest["utc"] if latest else None,
        "balance_snapshot_signature": latest["signature"] if latest else None,
        "balance_snapshot_status": "AMBIGUOUS_WITHIN_SLOT" if ambiguous_balance else "SAMPLED" if latest else "UNKNOWN",
        "available_at": entity["available_at"],
    }


def build(config):
    manifest = []

    def read(revision, path):
        blob = git("show", revision + ":" + path)
        manifest.append({"path": path, "revision": revision, "sha256": digest(blob), "bytes": len(blob),
                         "registry_available_at": config["available_at"], "original_collection_utc": None,
                         "collection_note": "See source RUN_MANIFEST; exact per-record collection time unavailable"})
        return blob

    def ansem(path):
        return read(config["ansem_sha"], ANSEM + path)

    def main(path):
        return read(config["main_sha"], path)

    def source(path, row=None):
        return ANSEM + path + ("#" + str(row) if row is not None else "")

    available = config["available_at"]
    if utc(available) < utc(config["reference_utc"]):
        raise ValueError("registry availability must not predate this investigation")
    if config["rpc_budget"] != 0:
        raise ValueError("this replay cannot collect data")
    wallets = list(csv.DictReader(io.StringIO(ansem("WALLETS.csv").decode())))
    original_graph = json.loads(ansem("evidence/graph.json"))
    tokens = list(csv.DictReader(io.StringIO(ansem("TOKENS.csv").decode())))
    correction = json.loads(ansem("evidence/lead5_by4.json"))
    for path in ["PLAN.md", "AMENDMENTS.md", "STATE.md", "RUN_MANIFEST.json", "LEAD5_BY4StcU9.md",
                 "REPORT.md", "EVIDENCE_LEDGER.csv"]:
        ansem(path)
    fleet = json.loads(main("forensics_v2/reports/nine_wallets/group15.json"))
    detail = json.loads(main("forensics_v2/reports/nine_wallets/group15_detail.json"))
    fleet_fixture = json.loads(main("forensics_v2/tests/fixtures/h2w6_public_txs.json"))
    main("forensics_v2/reports/fleet_structure/network_links.json")
    main("forensics_v2/reports/fleet_structure/README.md")
    services = json.loads(main("forensics_v2/service_attributions.json"))["entries"]
    for path in ["LICENSE", "LICENSE-CONTENT.md", "forensics_v2/decode.py", "forensics_v2/PROJECT_STATE.md"]:
        main(path)
    for path in ["LICENSE", "LICENSE-CONTENT.md"]:
        read(config["ansem_sha"], path)
    registry = {}
    for i, row in enumerate(wallets, 2):
        key = address(row["address"])
        if key in registry:
            raise ValueError("duplicate wallet in registry")
        group = GROUPS[row["group"]]
        registry[key] = {
            "address": key, "chain": "solana-mainnet", "group_id": group,
            "role": row["role"], "evidence_level": row["evidence_level"],
            "source": source("WALLETS.csv", i), "available_at": available,
            "first_historical_row_reported": row["first_row_read_utc"] or None,
            "historical_history_claim": row["history_read"],
            "valid_from": None, "valid_to": None, "validity": "historical observations only",
            "stop_owner_propagation": group == "infrastructure", "common_control": "NOT_ESTABLISHED",
        }
    for row in services:
        key = address(row["address"])
        if key not in registry:
            registry[key] = {"address": key, "chain": "solana-mainnet", "group_id": "infrastructure",
                             "role": row["name"], "evidence_level": "REPORTED_SOURCE_ATTRIBUTION",
                             "source": "forensics_v2/service_attributions.json", "available_at": available,
                             "valid_from": None, "valid_to": None, "validity": "historical attribution",
                             "stop_owner_propagation": True, "common_control": "NOT_ESTABLISHED"}
        registry[key]["stop_owner_propagation"] = True
        registry[key]["additional_service_source"] = row
    fleet_detail = {r["wallet"]: r for r in detail["wallets"]}
    for key in fleet["group"]:
        address(key)
        if key in registry:
            raise ValueError("fleet overlap requires explicit resolution")
        registry[key] = {
            "address": key, "chain": "solana-mainnet", "group_id": "fleet_20241213",
            "role": "Historical coordinated trading cohort; not an ownership label",
            "source": "forensics_v2/reports/nine_wallets/group15.json",
            "evidence_level": "REPORTED_COORDINATED_EXECUTION", "available_at": available,
            "last_historical_row_reported": fleet_detail[key]["last_utc"],
            "valid_from": "2024-12-13T00:00:00Z", "valid_to": "2024-12-17T23:59:59Z",
            "validity": "reported historical cohort interval, not creation or extinction",
            "stop_owner_propagation": False, "common_control": "NOT_ESTABLISHED",
        }
    registry[BY4]["role_before_correction"] = registry[BY4]["role"]
    registry[BY4]["role"] = "Service by the historical plan's test; operator unknown"
    registry[BY4]["evidence_level"] = "REPORTED_DATED_AMENDMENT_14"
    registry[BY4]["role_source"] = source("LEAD5_BY4StcU9.md")
    registry[BY4]["role_intervals"] = [
        {"from": iso(correction[k]["first_utc"]), "to": iso(correction[k]["last_utc"]),
         "reported_counterparties": correction[k]["counterparties_strict"],
         "denominator_transactions": correction[k]["transactions"]}
        for k in ["A_up_to_the_funding_of_the_deployer", "B_most_recent"]]
    registry[BY4]["stop_owner_propagation"] = True
    launches = [{"mint": address(t["mint"]), "creator": address(t["creator_wallet"]),
                 "utc": iso(t["created_utc"]), "signature": t["create_signature"],
                 "source": source("TOKENS.csv", i), "evidence": "REPORTED_LAUNCH_ROW",
                 "available_at": available} for i, t in enumerate(tokens, 2)]
    archives = []
    for path in ["evidence/raw/key_txs.json.gz", "evidence/raw/creation_slot_txs.json.gz",
                 "evidence/raw/lead5_by4_txs.json.gz"]:
        archives.append((source(path), json.loads(gzip.decompress(ansem(path)))))
    unique = raw_transactions(archives)
    source_counts = []
    seen_signatures = set()
    for path, data in archives:
        rows = list(data.values()) if isinstance(data, dict) else data
        sigs = {t["transaction"]["signatures"][0] for t in rows}
        source_counts.append({"path": path, "records_read": len(rows), "empty": 0, "invalid": 0,
                              "duplicates_within_source": len(rows) - len(sigs),
                              "duplicates_from_earlier_sources": len(sigs & seen_signatures),
                              "new_distinct_records": len(sigs - seen_signatures), "rpc": "NOT_APPLICABLE"})
        seen_signatures.update(sigs)
    tx_rows, raw_edges = [], []
    for signature, (tx, sources) in sorted(unique.items()):
        d = decode(tx)
        if not d.conserved:
            raise ValueError("lamport conservation failed: " + signature)
        involved = sorted(transaction_mentions(tx, d) & registry.keys())
        tx_rows.append({"signature": signature, "utc": iso(d.block_time), "slot": d.slot,
                        "ok": d.ok, "involved": involved, "signers": d.signers, "venues": d.venues,
                        "sources": sources, "available_at": available,
                        "involvement_definition": "account key or token-owner snapshot; not necessarily an action",
                        "inner_instructions_available": tx["meta"].get("innerInstructions") is not None,
                        "lamport_residuals": d.residual, "token_residuals": d.token_residual,
                        "movement_coverage": "PARTIAL_INSTRUCTION_DECODER; residuals are not counterparty flows",
                        "native_post_balances": {k: tx["meta"]["postBalances"][i]
                                                 for i, k in enumerate(d.keys) if k in registry},
                        "bundle_status": "unknown", "bundle_id": None})
        raw_edges.extend(transfer_edges(d, registry, sources, available))
    edges = []
    for i, edge in enumerate(original_graph["edges"]):
        edges.append({"source": edge["s"], "target": edge["t"], "kind": edge["kind"],
                      "event_start_utc": iso(edge["t0"]) if edge.get("t0") else None,
                      "event_end_utc": iso(edge["t1"]) if edge.get("t1") else None,
                      "available_at": available, "signature": edge.get("sig"),
                      "source_row": source("evidence/graph.json", "edges/" + str(i)),
                      "reported_summary": edge, "evidence": "IMPORTED_SUMMARY_NOT_REVERIFIED",
                      "owner_merge_allowed": False, "bundle_status": "unknown", "bundle_id": None})
    for kind in ("credits", "sweeps"):
        for i, row in enumerate(detail[kind]):
            edges.append({"source": fleet_fixture["g2y"] if kind == "credits" else row["wallet"],
                          "target": row["wallet"] if kind == "credits" else fleet_fixture["common_wallet"],
                          "kind": "sol_transfer", "amount_raw": row["lamports"], "signature": row["sig"],
                          "event_start_utc": iso(row["utc"]), "event_end_utc": iso(row["utc"]),
                          "source_row": "forensics_v2/reports/nine_wallets/group15_detail.json#" + kind + "/" + str(i),
                          "endpoint_source": "forensics_v2/tests/fixtures/h2w6_public_txs.json",
                          "instruction_path": row["instruction"], "available_at": available,
                          "evidence": "IMPORTED_FLEET_TRANSFER_NOT_REVERIFIED", "owner_merge_allowed": False,
                          "bundle_status": "unknown", "bundle_id": None})
    edges.extend(raw_edges)
    service_crossings = []
    for key, entity in registry.items():
        if not entity["stop_owner_propagation"]:
            continue
        neighbors = set()
        evidence_edges = []
        for i, edge in enumerate(edges):
            other = edge["target"] if edge["source"] == key else edge["source"] if edge["target"] == key else None
            if other in registry and registry[other]["group_id"] != "infrastructure":
                neighbors.add(registry[other]["group_id"])
                evidence_edges.append(i)
        if len(neighbors) > 1:
            service_crossings.append({"address": key, "observation_sets_touched": sorted(neighbors),
                                      "edge_indices": evidence_edges, "owner_link": "PROHIBITED",
                                      "available_at": available})
    activity = [activity_row(entity, tx_rows, launches, config["reference_utc"], days)
                for entity in registry.values() for days in config["windows_days"]]
    groups = []
    for group in sorted({r["group_id"] for r in registry.values()}):
        members = [r["address"] for r in registry.values() if r["group_id"] == group]
        historical = [r for r in launches if r["creator"] in members]
        groups.append({"group_id": group, "version": config["run_id"], "members": members,
                       "group_kind": "source-defined observation set, not an operator label",
                       "available_at": available, "membership_rule": "explicit source rows; no transitive closure",
                       "common_control": "NOT_ESTABLISHED", "successors_confirmed": [],
                       "reported_launches": len(historical),
                       "first_reported_launch": min((r["utc"] for r in historical), default=None),
                       "last_reported_launch": max((r["utc"] for r in historical), default=None),
                       "cadence": "NOT_ESTIMABLE_FROM_SELECTED_ARCHIVES",
                       "windows": [{"days": days, "wallets": len(members),
                                    "wallets_with_observed_records": sum(
                                        r["status"] == "OBSERVED_IN_PARTIAL_ARCHIVE" for r in activity
                                        if r["group_id"] == group and r["days"] == days),
                                    "reported_launch_rows": sum(r["reported_launch_rows"] for r in activity
                                                                if r["group_id"] == group and r["days"] == days)}
                                   for days in config["windows_days"]]})
    successors = []
    for key, row in registry.items():
        if row.get("historical_history_claim") == "not walked" and row["group_id"] == "ansem_deployer_network":
            links = [e for e in edges if e["target"] == key and e["source"] in registry
                     and registry[e["source"]]["group_id"] == "ansem_deployer_network"]
            successors.append({"address": key, "group_id": row["group_id"], "status": "UNRESOLVED_OLD_FLOW_LEAD",
                               "independent_evidence_families": ["reported_capital_flow"] if links else [],
                               "signatures": sorted({e["signature"] for e in links if e["signature"]}),
                               "source_edges": [edges.index(e) for e in links],
                               "available_at": available, "ownership_probability": None,
                               "alternatives": ["service customer", "payment recipient", "same controller"],
                               "missing": ["recent history", "independent control evidence", "matched controls"]})
    common = {k: config[k] for k in ["schema_version", "run_id", "reference_utc", "available_at"]}
    code_sha = git("log", "-1", "--format=%H", "--", "code/group_registry.py", "forensics_v2/decode.py",
                   STUDY + "/config.json", STUDY + "/PLAN.md").decode().strip()
    common.update({"code_sha": code_sha,
                   "period": {"start": iso(min(tx[0]["blockTime"] for tx in unique.values())),
                              "end": iso(max(tx[0]["blockTime"] for tx in unique.values()))},
                   "slots": {"min": min(tx[0]["slot"] for tx in unique.values()),
                             "max": max(tx[0]["slot"] for tx in unique.values())},
                   "coverage": "PARTIAL_ARCHIVE_ONLY", "status": "RECENT_HISTORY_INCOMPLETE",
                   "collection": {"rpc_attempts": 0, "rpc_credits": 0, "network_collection": False,
                                  "initial_registry_available_at": available,
                                  "timing_note": "First registry knowledge; fixed on replay; not RPC collection time"},
                   "source_manifest": "manifest.json"})
    aliases = [{"alias": name, "chain": None, "address": None, "status": "UNRESOLVED",
                "minimum_clarification": "full address and chain, mint or primary-source link"}
               for name in ["Ethena", "Ensemble"]]
    aliases.append({"alias": "ANSEM", "chain": "solana-mainnet", "address": MINT,
                    "role": "token mint, not a person or operator", "status": "SOURCE_RESOLVED",
                    "source": source("REPORT.md")})
    nodes = {n["id"]: n for n in original_graph["nodes"]}
    nodes.update({k: {"id": k, "group_id": r["group_id"], "role": r["role"],
                     "stop_owner_propagation": r["stop_owner_propagation"]} for k, r in registry.items()})
    for edge in edges:
        for key in (edge["source"], edge["target"]):
            nodes.setdefault(key, {"id": key, "role": "unclassified endpoint; never an owner label"})
    watch = [{"address": k, "group_id": r["group_id"], "reason": r["role"], "source": r["source"],
              "available_at": available, "purpose": "observe only; no trading action",
              "stop_owner_propagation": r["stop_owner_propagation"]}
             for k, r in registry.items() if r["group_id"] in {
                 "ansem_deployer_network", "claimed_wallet_and_flow_recipients", "fleet_20241213", "infrastructure"}]
    manifest += [{"path": p, "sha256": digest((ROOT / p).read_bytes()), "revision": common["code_sha"],
                  "bytes": (ROOT / p).stat().st_size} for p in
                 ["code/group_registry.py", "forensics_v2/decode.py", STUDY + "/config.json", STUDY + "/PLAN.md"]]
    for item in manifest:
        if item.get("revision") == common["code_sha"]:
            if digest(git("show", common["code_sha"] + ":" + item["path"])) != item["sha256"]:
                raise ValueError("uncommitted code/configuration: " + item["path"])
    return {
        "manifest.json": {**common, "configuration": config, "sources": manifest, "archive_counts": source_counts,
                          "raw_unique_transactions": len(unique), "raw_failed_transactions": sum(not r["ok"]
                                                                                                 for r in tx_rows),
                          "reproduce": "python code/group_registry.py --out NEW_EMPTY_DIRECTORY"},
        "registry.json": {**common, "aliases": aliases, "entities": list(registry.values()), "groups": groups},
        "watchlist.json": {**common, "wallets": watch, "successor_candidates": successors},
        "clustering_limits.json": {**common, "service_crossings": service_crossings,
                                   "denominator_service_addresses": sum(r["stop_owner_propagation"]
                                                                        for r in registry.values()),
                                   "false_merge_rate": None, "matched_recent_controls": None,
                                   "reason": "No independent owner truth or period/size/activity matched recent sample",
                                   "merges_performed": [], "splits_performed": [],
                                   "ownership_probabilities": None},
        "graph_retrospective.json": {**common, "nodes": list(nodes.values()), "edges": edges,
                                     "scope": "imported graph; decoded transfers selected by accounts/owner snapshots",
                                     "owner_level_completeness": "UNKNOWN: ownership can change within a transaction"},
        "graph_causal.json": {**common, "decision_at": config["reference_utc"], "nodes": [],
                              "edges": causal_edges(edges, config["reference_utc"]),
                              "reason": "This registry became known after the reference instant"},
        "activity.json": {**common, "wallet_windows": activity, "transactions": tx_rows,
                          "reported_launches": launches},
        "handoff.json": {**common,
                         "session_4": {"paths": "graph_retrospective.json", "registry": "registry.json",
                                       "candidates": "watchlist.json#successor_candidates",
                                       "rule": "Amounts on successive edges do not identify fungible proceeds"},
                         "session_5": {"graph_at_reference": "graph_causal.json", "features": [
                             {"name": name, "available_at": available, "status": status}
                             for name, status in [("explicit_source_group_membership", "OBSERVATION_SET_NOT_OWNER"),
                                                  ("infrastructure_stop_flag", "HISTORICAL_ROLE"),
                                                  ("sampled_7_30_90_day_counts", "INCOMPLETE_HISTORY"),
                                                  ("successor_common_control", "NOT_ESTABLISHED")]],
                                       "rule": "Require available_at <= decision; no retroactive labels"}},
        "collector_request.json": {**common, "submission_status": "NOT_SUBMITTED_NO_VERIFIED_SHARED_QUEUE",
                                   "addresses": [r["address"] for r in watch], "windows_days": config["windows_days"],
                                   "priority": ["complete recent histories", "non-service outflows",
                                                "candidate successors"],
                                   "budget_authorized_by_this_request": 0,
                                   "requires": ["one global ledger including legacy workers", "single collector lease",
                                                "charged attempts and retries", "coverage checkpoints", "disk guard"]},
    }


def main_cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    config = json.loads((ROOT / STUDY / "config.json").read_text())
    if args.out.exists():
        raise ValueError("output directory must be new; never overwrite evidence")
    payloads = build(config)
    args.out.mkdir(parents=True)
    for name, payload in payloads.items():
        (args.out / name).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    hashes = {p.name: digest(p.read_bytes()) for p in sorted(args.out.iterdir())}
    (args.out / "SHA256SUMS.json").write_text(json.dumps(hashes, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": "ARCHIVE_REPLAY_COMPLETE", "files": len(hashes),
                      "raw_transactions": payloads["manifest.json"]["raw_unique_transactions"], "rpc_attempts": 0}))


if __name__ == "__main__":
    main_cli()
