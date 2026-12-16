"""Offline, selected-case transfer replay. No RPC client or credentials.

Copyright (c) 2026 Benjamin Da Cunha. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import importlib.util
import json
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from forensics_v2 import decode as D  # noqa: E402

spec = importlib.util.spec_from_file_location("ansem_signatures", ROOT / "audits/ansem-signatures/verify.py")
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)
RUN = "ansem-convergence-20261216"
FK = "FkCcgvCoR6p6BRucCnU1t1DXP97Y3rJeMYBiU1o31nuv"
POOL = "FnzKY6x7entQ1eR3D225dQyT7ybfka4PskBMQhb8L3CC"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def utc(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()


def read(path):
    data = path.read_bytes()
    return json.loads(gzip.decompress(data) if path.suffix == ".gz" else data,
                      object_pairs_hook=V.unique_object)


def economic_identity(row):
    # RPC providers omit these two non-economic presentation fields differently.
    return {k: v for k, v in row.items() if k != "transactionIndex"} | {
        "meta": {k: v for k, v in row["meta"].items() if k != "rewards"}}


def add_row(rows, row):
    signature = row["transaction"]["signatures"][0]
    if signature in rows:
        old = rows[signature]
        V.require(economic_identity(old) == economic_identity(row), "conflicting transaction capture")
        if "transactionIndex" in old and "transactionIndex" in row:
            V.require(old["transactionIndex"] == row["transactionIndex"], "conflicting block position")
        elif "transactionIndex" in row:
            rows[signature] = old | {"transactionIndex": row["transactionIndex"]}
    else:
        rows[signature] = row


def resolved_keys(row):
    keys = D.account_keys(row)
    msg, m = row["transaction"]["message"], row["meta"]
    for kind in ("writable", "readonly"):
        expected = sum(len(t[kind + "Indexes"]) for t in msg.get("addressTableLookups", []))
        V.require(len(m.get("loadedAddresses", {}).get(kind, [])) == expected, "loaded address partition mismatch")
    V.require(len(keys) == len(m["preBalances"]) == len(m["postBalances"]), "invalid balance vector")
    for key in keys:
        V.b58(key, 32)
    return keys


def snapshot(cache, seeds_file, target):
    """Export only public RPC bodies from an explicit audit cache; never fetch misses."""
    seeds = set(read(seeds_file)["addresses"])
    V.require(not target.exists(), "snapshot target already exists")
    for key in seeds:
        V.b58(key, 32)
    rows, sources, counts = {}, [], Counter()
    for path in sorted(cache.glob("*.json.gz")):
        V.require(not path.is_symlink(), "symlink cache file refused")
        raw = path.read_bytes()
        entry = json.loads(gzip.decompress(raw), object_pairs_hook=V.unique_object)
        method, params, result = entry["method"], entry["params"], entry["result"]
        expected = sha(json.dumps([method, params], sort_keys=True).encode())
        V.require(path.name == expected + ".json.gz", "cache request hash mismatch")
        counts[method] += 1
        if method in ("getTransaction", "getTransactionsForAddress") and params[1].get("encoding") != "json":
            counts["skipped_nonraw_requests"] += 1
            continue
        if result is None:
            counts["null_results"] += 1
            continue
        if method == "getTransaction":
            V.require(result["transaction"]["signatures"][0] == params[0], "request transaction mismatch")
            candidates = [result]
        elif method == "getTransactionsForAddress" and params[1]["transactionDetails"] == "full":
            candidates = result["data"]
        else:
            continue
        selected = []
        counts["empty_candidate_pages"] += not candidates
        for row in candidates:
            counts["candidate_rows"] += 1
            keys = resolved_keys(row)
            if method == "getTransactionsForAddress":
                V.require(params[0] in keys, "request address not in transaction")
            # Selection window is a calendar day, not the capture's history coverage.
            if row.get("blockTime") is None:
                counts["rows_missing_time"] += 1
                continue
            if utc(row["blockTime"])[:10] != "2026-06-16":
                counts["outside_day"] += 1
                continue
            if not seeds.intersection(keys):
                counts["outside_seed_set"] += 1
                continue
            counts["selected_row_instances"] += 1
            add_row(rows, row)
            selected.append(row["transaction"]["signatures"][0])
        if selected:
            sources.append({"cache_file": path.name, "sha256": sha(raw), "method": method,
                            "params": params, "selected_txids": selected,
                            "original_collection_utc": None,
                            "gzip_header_time_utc": utc(int.from_bytes(raw[4:8], "little"))
                            if int.from_bytes(raw[4:8], "little") else None})
    V.require(rows, "no selected raw transactions; not evidence of inactivity")
    counts["unique_selected_transactions"] = len(rows)
    payload = {"run_id": RUN, "schema_version": 1, "sources": sources,
               "archive_read_utc": utc(datetime.now(timezone.utc).timestamp()),
               "history_complete": False, "cache_files_by_method": dict(counts),
               "selection": read(seeds_file), "transactions": rows}
    target.write_bytes(gzip.compress(json.dumps(payload, sort_keys=True).encode(), mtime=0))
    print(json.dumps({"transactions": len(rows), "source_files": len(sources), "sha256": sha(target.read_bytes())}))


def validate(row):
    """Require metadata that the historical decoder otherwise defaults or overlooks."""
    message, signers = V.verify(row)
    m = row["meta"]
    V.require("err" in m and isinstance(m["innerInstructions"], list)
              and isinstance(m["logMessages"], list), "missing execution metadata")
    keys = resolved_keys(row)
    V.require(len(set(keys)) == len(keys), "duplicate resolved key")
    for name in ("preBalances", "postBalances"):
        V.require(len(m[name]) == len(keys) and all(type(v) is int and v >= 0 for v in m[name]),
                  "invalid balance vector")
    V.require(type(m["fee"]) is int and m["fee"] >= 0, "invalid fee")
    V.require(type(row["slot"]) is int and row["slot"] >= 0, "invalid slot")
    V.require(type(row["blockTime"]) is int, "missing block time")
    outer = row["transaction"]["message"]["instructions"]
    inner = m["innerInstructions"]
    V.require(len({g["index"] for g in inner}) == len(inner), "duplicate inner instruction group")
    for group in inner:
        V.require(type(group["index"]) is int and 0 <= group["index"] < len(outer), "invalid CPI parent")
    for _, ix in D._walk_instructions(row):
        V.require(type(ix["programIdIndex"]) is int and 0 <= ix["programIdIndex"] < len(keys), "program index")
        V.require(all(type(i) is int and 0 <= i < len(keys) for i in ix["accounts"]), "account index")
    owners = defaultdict(set)
    for name in ("preTokenBalances", "postTokenBalances"):
        V.require(isinstance(m[name], list), "missing token balances")
        seen = set()
        for b in m[name]:
            i = b["accountIndex"]
            V.require(type(i) is int and 0 <= i < len(keys) and i not in seen, "token account index")
            seen.add(i)
            amount = b["uiTokenAmount"]["amount"]
            V.require(isinstance(amount, str) and amount.isascii() and amount.isdecimal()
                      and str(int(amount)) == amount, "invalid token amount")
            V.require(type(b["uiTokenAmount"]["decimals"]) is int
                      and 0 <= b["uiTokenAmount"]["decimals"] <= 255, "invalid token decimals")
            V.b58(b["mint"], 32)
            if b.get("owner") is not None:
                V.b58(b["owner"], 32)
            owners[i].add((b["mint"], b.get("owner"), b.get("programId"), b["uiTokenAmount"]["decimals"]))
    V.require(all(len(values) == 1 for values in owners.values()), "token owner or configuration changed")
    d = D.decode(row)
    V.require(d.conserved, "lamports do not conserve including fees")
    return d, signers, sha(message)


def ledger(row, source):
    d, signers, message_hash = validate(row)
    instructions = dict(D._walk_instructions(row))
    out = []
    for t in d.transfers:
        if t.kind not in ("sol_transfer", "spl"):
            continue
        ix = instructions[t.path]
        program = d.keys[ix["programIdIndex"]]
        acc = [d.keys[i] for i in ix["accounts"]]
        data = V.b58(ix["data"])
        if program == D.SYSTEM:
            tag = int.from_bytes(data[:4], "little")
            authority = acc[{2: 0, 5: 4, 11: 1}[tag]]
            decimals, asset = 9, "SOL"
        else:
            tag = data[0]
            authority = acc[2 if tag == 3 else 3]
            token = d.token_accounts.get(t.src) or d.token_accounts.get(t.dst)
            decimals, asset = token.decimals if token else None, t.mint
            if tag in (12, 26):
                signed_decimals = data[9 if tag == 12 else 10]
                V.require(decimals is None or decimals == signed_decimals, "signed decimals mismatch")
                decimals = signed_decimals
            for name in ("preTokenBalances", "postTokenBalances"):
                for b in row["meta"][name]:
                    if d.keys[b["accountIndex"]] in (t.src, t.dst):
                        V.require(b["mint"] == asset and b.get("programId", program) == program,
                                  "token mint or program mismatch")
                        V.require(decimals is None or b["uiTokenAmount"]["decimals"] == decimals,
                                  "token decimals mismatch")
        V.require(type(t.amount) is int and t.amount >= 0, "invalid transfer quantity")
        owner = t.src_owner if t.kind == "spl" else t.src
        owner_authorized = authority == owner and authority in signers
        authority_status = "owner_signed" if owner_authorized else (
            "other_authority_signed" if authority in signers else "program_or_multisig_unresolved")
        out.append({"edge_id": d.signature + ":" + t.path, "chain": "solana-mainnet-beta",
                    "asset": asset, "amount_raw": t.amount, "decimals": decimals,
                    "source": t.src, "destination": t.dst,
                    "source_owner": t.src_owner, "destination_owner": t.dst_owner,
                    "signature": d.signature, "slot": d.slot, "block_time_utc": utc(d.block_time),
                    "block_index": row.get("transactionIndex"), "instruction_path": t.path,
                    "instruction_program": program, "instruction_tag": tag,
                    "authority": authority, "authority_status": authority_status,
                    "signers": list(signers), "fee_payer": d.fee_payer, "fee_lamports": d.fee,
                    "rpc_success": d.ok, "finality": "not_independently_verified",
                    "signed_message_sha256": message_hash, "provenance": source,
                    "source_pre_lamports": row["meta"]["preBalances"][d.keys.index(t.src)],
                    "source_post_lamports": row["meta"]["postBalances"][d.keys.index(t.src)],
                    "lamport_residual": d.residual, "token_residual": d.token_residual})
    return out


def proceeds_bound(receipts, payment):
    """Conservative selected-path bound; missing history never earns a positive lower bound."""
    V.require(payment["amount_raw"] >= 0, "negative payment")
    eligible = 0
    for r in receipts:
        V.require(r["amount_raw"] >= 0 and r["asset"] == payment["asset"]
                  and r["destination"] == payment["source"], "incompatible path leg")
        # shortcut: same-slot receipts remain possible for the upper bound until block order is proved.
        if r["slot"] <= payment["slot"]:
            eligible += r["amount_raw"]
    return {"lower_raw": 0, "upper_raw": min(eligible, payment["amount_raw"]),
            "same_slot_order_unknown": any(r["slot"] == payment["slot"] for r in receipts),
            "basis": "partial_history_mixed_balance; not identifiable lamports"}


def match_swap_receipt(d, group, instructions):
    """One observed sell, one target-token debit, one gross WSOL receipt and unwrap."""
    sell = hashlib.sha256(b"global:sell").digest()[:8]
    swaps = [ix for _, ix in instructions if d.keys[ix["programIdIndex"]] == D.PUMPSWAP
             and V.b58(ix["data"])[:8] == sell]
    if len(swaps) != 1:
        return None
    named = {d.keys[i] for i in swaps[0]["accounts"]}
    if not {POOL, V.CREATOR, V.MINT, D.WSOL} <= named:
        return None
    debits = [e for e in group if e["source_owner"] == V.CREATOR and e["destination_owner"] == POOL]
    credits = [e for e in group if e["source_owner"] == POOL and e["destination_owner"] == V.CREATOR]
    if len(debits) != 1 or len(credits) != 1:
        return None
    debit, credit = debits[0], credits[0]
    if not (debit["asset"] == V.MINT and debit["authority_status"] == "owner_signed"
            and credit["asset"] == D.WSOL and credit["decimals"] == 9):
        return None
    if not any(t.kind == "close_refund" and t.src == credit["destination"] and t.dst == V.CREATOR
               and tuple(map(int, t.path.split("."))) > tuple(map(int, credit["instruction_path"].split(".")))
               for t in d.transfers):
        return None
    return {"signature": d.signature, "slot": d.slot, "asset": "SOL", "destination": V.CREATOR,
            "amount_raw": credit["amount_raw"], "receipt_edge": credit["edge_id"],
            "token_debit_edge": debit["edge_id"], "net_owner_gain_lamports": d.owners[V.CREATOR].sol,
            "basis": "gross WSOL from named pool in same outer group as one identified sell, then unwrapped"}


def historical_cases():
    sources = V.read_evidence(repo=ROOT)
    cases = {}
    for sig, row in sources["key_txs"].items():
        cases[sig] = {"edges": ledger(row, {"git_commit": V.COMMIT, "path": "raw/key_txs.json.gz"}),
                      "rpc_success": row["meta"]["err"] is None, "slot": row["slot"],
                      "block_time_utc": utc(row["blockTime"])}
    # These are archived primary-source responses, not fresh X reads.
    import os
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"}
    post_bytes = subprocess.check_output(
        ["git", "-C", str(ROOT), "show", f"{V.COMMIT}:{V.ROOT}/x_posts.jsonl"], env=env)
    posts = {r["id"]: r for r in (json.loads(line) for line in post_bytes.splitlines())}
    selected = []
    for identifier in ("2066989048497905753", "2075325346547650772", "2066991697842655572"):
        p = posts[identifier]
        derived = utc(((int(identifier) >> 22) + 1288834974657) / 1000)
        V.require(p["readable"] and p["screen_name"] == "blknoiz06", "post author or readability mismatch")
        V.require(derived[:19] == p["created_at"][:19], "post ID time mismatch")
        selected.append({"post_id": identifier, "author": p["screen_name"],
                         "created_at": p["created_at"], "id_time_utc": derived,
                         "collected_at": utc(p["fetched_at_unix"]), "links": p["links"],
                         "reported_raw_sha256": p["sha256_raw"], "fresh_original_read": False})
    V.require(any(V.RECIPIENT in v for v in posts["2066989048497905753"]["links"].values()), "profile link mismatch")
    V.require("I CTOd the $ANSEM token" in posts["2075325346547650772"]["text"], "CTO statement missing")
    return {"source_commit": V.COMMIT, "post_file_sha256": sha(post_bytes), "posts": selected,
            "transactions": cases}


def replay(fixture, out_dir):
    V.require(not out_dir.exists(), "output directory already exists; choose a fresh run directory")
    capture = read(fixture)
    expected = read(fixture.parent / "inputs.json")
    V.require(sha(fixture.read_bytes()) == expected["snapshot_sha256"], "snapshot hash mismatch")
    V.require(capture["run_id"] == RUN and capture["schema_version"] == 1, "wrong snapshot schema")
    rows = {}
    for key, row in capture["transactions"].items():
        V.require(key == row["transaction"]["signatures"][0], "transaction key mismatch")
        add_row(rows, row)
    V.require(rows, "empty transaction snapshot")
    edges = []
    fixture_hash = sha(fixture.read_bytes())
    for sig, row in rows.items():
        edges += ledger(row, {"fixture_sha256": fixture_hash, "txid": sig})
    # Display order only: signature lexical order is NOT block execution order.
    edges.sort(key=lambda e: (e["slot"], e["signature"], tuple(map(int, e["instruction_path"].split(".")))))
    V.require(len({e["edge_id"] for e in edges}) == len(edges), "duplicate instruction edge")
    direct = [e for e in edges if e["asset"] == "SOL" and e["instruction_program"] == D.SYSTEM
              and e["instruction_tag"] == 2 and "." not in e["instruction_path"]
              and e["authority_status"] == "owner_signed"]
    burst = [e for e in direct if e["destination"] == V.CREATOR and e["slot"] == 426929835]
    seeds = {e["source"] for e in burst}
    to_fk = [e for e in direct if e["source"] in seeds - {FK} and e["destination"] == FK]
    returns = [e for e in direct if e["source"] == V.CREATOR and e["destination"] == FK]
    public_links = [e for e in edges if V.RECIPIENT in
                    (e["source"], e["destination"], e["source_owner"], e["destination_owner"])]
    # Gross receipts are identified by swap legs; net balance gains remain separate diagnostics.
    sale_receipts = []
    by_tx = defaultdict(list)
    for e in edges:
        by_tx[e["signature"]].append(e)
    for sig, row in rows.items():
        d = D.decode(row)
        for parent in range(len(row["transaction"]["message"]["instructions"])):
            group = [e for e in by_tx[sig] if e["instruction_path"].split(".")[0] == str(parent)]
            ix = [(path, instruction) for path, instruction in D._walk_instructions(row)
                  if path.split(".")[0] == str(parent)]
            receipt = match_swap_receipt(d, group, ix)
            if receipt:
                sale_receipts.append(receipt)
    bounds = [{"payment_edge": e["edge_id"], **proceeds_bound(sale_receipts, e)} for e in returns]
    summary = {"run_id": RUN, "schema_version": 1, "history_complete": False,
               "transactions": len(rows), "rpc_failed": sum(r["meta"]["err"] is not None for r in rows.values()),
               "slots": [min(r["slot"] for r in rows.values()), max(r["slot"] for r in rows.values())],
               "period_utc": [utc(min(r["blockTime"] for r in rows.values())),
                              utc(max(r["blockTime"] for r in rows.values()))],
               "transfer_instructions": len(edges), "burst_senders": sorted(seeds),
               "burst_lamports": sum(e["amount_raw"] for e in burst), "burst_edges": [e["edge_id"] for e in burst],
               "burst_senders_to_fk": sorted({e["source"] for e in to_fk}),
               "to_fk_lamports": sum(e["amount_raw"] for e in to_fk), "to_fk_edges": [e["edge_id"] for e in to_fk],
               "deployer_to_fk": returns, "public_wallet_links": public_links,
               "target_token_sale_receipts": sale_receipts, "return_attribution_bounds": bounds,
               "new_rpc_attempts": 0, "control_common": "not_established"}
    commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    execution = {"run_id": RUN, "schema_version": 1, "code_sha": commit,
                 "code_file_sha256": sha(Path(__file__).read_bytes()),
                 "executed_at_utc": utc(datetime.now(timezone.utc).timestamp()),
                 "decoder_sha256": sha((ROOT / "forensics_v2/decode.py").read_bytes()),
                 "verifier_sha256": sha((ROOT / "audits/ansem-signatures/verify.py").read_bytes())}
    summary["source_manifest"] = {"fixture_sha256": fixture_hash, "archive_read_utc": capture["archive_read_utc"],
                                  "original_collection_utc": None,
                                  "sources_embedded_in_fixture": len(capture["sources"])}
    summary["status"] = "PARTIAL_HISTORY_EXPLORATORY"
    execution.update({k: summary[k] for k in ("status", "source_manifest", "period_utc", "slots", "history_complete")})
    cases = historical_cases()
    sale_ids = {r[k] for r in sale_receipts for k in ("receipt_edge", "token_debit_edge")}
    sale_edges = [e for e in edges if e["edge_id"] in sale_ids]
    graph_edges = {e["edge_id"]: e for e in burst + to_fk + returns + public_links + sale_edges}
    graph = {"run_id": RUN, "schema_version": 1, "history_complete": False,
             "scope": "dated selected edges; no common-control clusters", "edges": list(graph_edges.values())}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "execution.json").write_text(json.dumps(execution, indent=2, sort_keys=True) + "\n")
    (out_dir / "historical_cases.json").write_text(json.dumps(cases, indent=2, sort_keys=True) + "\n")
    (out_dir / "graph.json").write_text(json.dumps(graph, indent=2, sort_keys=True) + "\n")
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    (out_dir / "ledger.jsonl").write_text("".join(json.dumps(e, sort_keys=True) + "\n" for e in edges))
    for name, selected in (("ledger.csv", edges), ("evidence_ledger.csv", list(graph_edges.values()))):
        with (out_dir / name).open("w") as f:
            if selected:
                w = csv.DictWriter(f, fieldnames=list(selected[0]))
                w.writeheader()
                w.writerows({k: json.dumps(v, sort_keys=True) if isinstance(v, (dict, list)) else v
                            for k, v in e.items()} for e in selected)
    print(json.dumps({k: summary[k] for k in (
        "transactions", "rpc_failed", "transfer_instructions", "burst_lamports", "to_fk_lamports")}))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("snapshot")
    s.add_argument("--cache", type=Path, required=True)
    s.add_argument("--seeds", type=Path, required=True)
    s.add_argument("--out", type=Path, required=True)
    r = sub.add_parser("replay")
    r.add_argument("--fixture", type=Path, required=True)
    r.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.command == "snapshot":
        snapshot(a.cache, a.seeds, a.out)
    else:
        replay(a.fixture, a.out)


if __name__ == "__main__":
    main()
