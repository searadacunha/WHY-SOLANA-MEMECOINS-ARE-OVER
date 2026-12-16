"""Offline deBridge receipt replay, timing controls and optional ANSEM archive comparison."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import itertools
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

CASE = Path("investigations/dark-maga/investigations/2026-11-06_debridge_base_bsc_solana")
SYSTEM = "11111111111111111111111111111111"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
SAMPLES = ("lead5_by4_txs", "creation_slot_txs", "key_txs")
WINDOWS = (10, 30, 60, 120, 300, 600, 3600, 86400)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def csv_rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def epoch(value):
    dt = datetime.fromisoformat(value.removesuffix("Z"))
    require(dt.tzinfo is None, "expected UTC or naive UTC in the published table")
    return int(dt.replace(tzinfo=timezone.utc).timestamp())


def read_published(case, verifier):
    """Use only the manifested public receipts, ignoring any local collection caches."""
    root = (case / "evidence/fixtures").resolve()
    manifest = json.loads((root / "MANIFEST.json").read_bytes())
    evm, sol = {}, {}
    for group in ("cache", "sol"):
        for rel, desc in manifest[group].items():
            path = (root / rel).resolve()
            require(path.is_relative_to(root / group), "fixture outside manifested directory")
            data = path.read_bytes()
            require(len(data) == desc["bytes"] and hashlib.sha256(data).hexdigest() == desc["sha256"],
                    f"fixture integrity check failed for {rel}")
            if group == "sol":
                lines = data.splitlines()
                require(len(lines) == desc["transactions"], "unexpected transaction count")
                for line in lines:
                    tx = json.loads(line)
                    sig = tx["transaction"]["signatures"][0]
                    require(sol.setdefault(sig, tx) == tx, "conflicting Solana receipts")
                continue
            records = json.loads(data)
            for record in records if isinstance(records, list) else [records]:
                receipt = record.get("result") if isinstance(record, dict) else None
                if not isinstance(receipt, dict) or not {"transactionHash", "logs"} <= receipt.keys():
                    continue
                chain = verifier.request_chain(desc["request"])
                key = chain, receipt["transactionHash"].lower()
                receipt = dict(receipt, _evidence_chain_id=chain)
                previous = evm.setdefault(key, receipt)
                require(all(previous.get(k) == receipt.get(k) for k in ("logs", "blockHash", "blockNumber", "status")),
                        "conflicting EVM receipts")
    return evm, sol, {k: len(manifest[k]) for k in ("cache", "sol")}


def check_amount_binding(receipts, v):
    """Change one raw destination unit in each decoded order without touching the receipt."""
    tested = 0
    for receipt in receipts.values():
        for log in v.D.receipt_logs(receipt):
            if not log["topics"]:
                continue
            source = log["address"].lower() in v.SRC and log["topics"][0].lower() == v.D.CREATED_ORDER
            version = v.D.fulfilled_version(log)
            if not source and not version:
                continue
            order, emitted = v.D.raw_order(log["data"], 7 if source else 3 + version)
            changed = dict(order, takeAmount=order["takeAmount"] + 1)
            candidates = {v.O.order_id(changed)}
            if len(changed["externalCall"]) == 32:
                candidates.add("0x" + v.O.keccak256(v.O.encode_order(changed, True)).hex())
            require(emitted not in candidates, "modified amount still matched the original order")
            tested += 1
    return tested


def delivered(tx, receiver, mint):
    meta = tx["meta"]
    require(meta["err"] is None, "failed delivery")
    if mint == SYSTEM:
        keys = [k["pubkey"] for k in tx["transaction"]["message"]["accountKeys"]]
        require(keys.count(receiver) == 1, "ambiguous or missing recipient")
        index = keys.index(receiver)
        return meta["postBalances"][index] - meta["preBalances"][index]
    require(mint == USDC, "unexpected token in Solana receipts")

    def balance(side):
        return sum(int(p["uiTokenAmount"]["amount"]) for p in meta[side + "TokenBalances"]
                   if p.get("owner") == receiver and p["mint"] == mint)
    return balance("post") - balance("pre")


def controls(links, sol, v):
    """Enumerate all candidate pairs with fixed recipient and asset type."""
    rows = [r for r in links if r["dst_chain"] == "solana"]
    totals, counts = Counter(), Counter()
    deliveries = {}
    delays = []
    for r in rows:
        tx = sol[r["dst_tx"]]
        ids = v.S.order_ids(tx, v.S.DESTINATION)
        require(ids == {r["orderId"]}, "expected one successful DLN destination ID")
        require(r["dst_tx"] not in deliveries, "non-unique destination receipt")
        require(tx["blockTime"] == epoch(r["dst_utc"]), "published destination time disagrees with receipt")
        actual = delivered(tx, r["receiver"], r["take_token"])
        require(actual == int(r["take_amount_raw"]), "destination delta mismatch")
        deliveries[r["dst_tx"]] = (actual, next(iter(ids)), tx["blockTime"])
        unit = "lamports" if r["take_token"] == SYSTEM else "usdc_raw"
        totals[unit] += actual
        counts[unit] += 1
        delays.append(tx["blockTime"] - epoch(r["src_utc"]))

    wrong = []
    for source, other in itertools.permutations(rows, 2):
        if (source["receiver"], source["take_token"]) != (other["receiver"], other["take_token"]):
            continue
        amount, oid, timestamp = deliveries[other["dst_tx"]]
        wrong.append((timestamp - epoch(source["src_utc"]), source["src_chain"] == other["src_chain"],
                      amount == int(source["take_amount_raw"]), oid == source["orderId"]))
    windows = {}
    for w in WINDOWS:
        possible = [p for p in wrong if 0 <= p[0] <= w]
        windows[str(w)] = {"true_pairs": sum(0 <= dt <= w for dt in delays), "false_pairs": len(possible),
                           "false_same_source_chain": sum(p[1] for p in possible)}
    return {"deliveries": len(rows), "receivers": len({r["receiver"] for r in rows}), "totals": totals,
            "counts": counts, "seconds": {"min": min(delays), "median": median(delays), "max": max(delays)},
            "wrong_pairs": len(wrong), "wrong_exact_amount": sum(p[2] for p in wrong),
            "wrong_exact_order_id": sum(p[3] for p in wrong), "timing_candidates": windows}


def ansem_overlap(root, sol):
    """Compare only keys present in the two published archives, without inferring identity."""
    raw = root / "investigations/ansem_network/evidence/raw"
    unique, fingerprints, counts = {}, {}, {}
    for name in SAMPLES:
        b = (raw / (name + ".json.gz")).read_bytes()
        fingerprints[name] = hashlib.sha256(b).hexdigest()
        records = json.loads(gzip.decompress(b))
        counts[name] = len(records)
        for tx in records.values() if isinstance(records, dict) else records:
            signature = tx["transaction"]["signatures"][0]
            msg = tx["transaction"]["message"]
            extra = tx["meta"].get("loadedAddresses") or {}
            keys = msg["accountKeys"] + extra.get("writable", []) + extra.get("readonly", [])
            signers = msg["accountKeys"][:msg["header"]["numRequiredSignatures"]]
            identity = tx["slot"], tuple(keys), tuple(signers)
            require(unique.setdefault(signature, identity) == identity, "inconsistent duplicate ANSEM keys")
    all_keys = {k for _, keys, _ in unique.values() for k in keys}
    signers = {k for _, _, keys in unique.values() for k in keys}
    bridge_signers = {k["pubkey"] for tx in sol.values() for k in tx["transaction"]["message"]["accountKeys"]
                      if k["signer"]}
    return {"sha256": fingerprints, "archive_rows": counts, "ansem_unique_signatures": len(unique),
            "ansem_keys": len(all_keys), "ansem_signers": len(signers), "bridge_fixture_signers": len(bridge_signers),
            "common_signers": len(signers & bridge_signers),
            "bridge_signers_in_ansem_keys": len(all_keys & bridge_signers)}


def run(repo_root, ansem_root):
    case = repo_root / CASE
    sys.path.insert(0, str(case / "scripts"))
    import s13_orderid_check as v

    evm, sol, files = read_published(case, v)
    events = [e for receipt in evm.values() for e in v.check(receipt)]
    links = csv_rows(case / "CROSSCHAIN_LINKS.csv")
    index = csv_rows(case / "evidence/debridge_api_receivers_extract.csv")
    coverage = v.validate_links(links, events, sol, index)
    tampered = check_amount_binding(evm, v)
    require(tampered == len(events), "incomplete negative controls")
    result = {"manifest_files": files, "evm_receipts": len(evm), "evm_events": len(events),
              "solana_fixture_signatures": len(sol), "coverage": coverage, "modified_amounts_rejected": tampered,
              "solana_destinations": controls(links, sol, v)}
    if ansem_root is not None:
        result["ansem_overlap"] = ansem_overlap(ansem_root, sol)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--ansem-root", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = run(args.repo_root.resolve(), args.ansem_root)
    if args.check:
        expected = json.loads(Path(__file__).with_suffix(".expected.json").read_bytes())
        if args.ansem_root is None:
            expected.pop("ansem_overlap", None)
        require(result == expected, "result differs from saved reference")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
