"""Read-only, offline Ed25519 verification of three pinned Solana JSON captures."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path

COMMIT = "0fe9f55cbf742d5f7f5af027145471c628824332"
ROOT = "investigations/ansem_network/evidence"
HASHES = {
    "raw/key_txs.json.gz": "79a86f3497be1dcfe930f41b73f251cdf0861cfef0abd1c3afd3d64bcd1512a3",
    "raw/creation_slot_txs.json.gz": "3a073529738fb40d9f6a5810af59aa6e064953e0f350ed1750b50bce828f2b61",
    "raw/lead5_by4_txs.json.gz": "7befe42cface19ae4e2710aaafc772bcf1cffaa8394ac6bab05e58b1588818d6",
    "creation_slot.json": "37935d8ac06a8a52776c9c32dd647666af62a5612298807d357530875f3046e6",
}
ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
DIGITS = {c: i for i, c in enumerate(ALPHABET)}
MINT = "9cRCn9rGT8V2imeM2BaKs13yhMEais3ruM3rPvTGpump"
CREATOR = "yHCxHBEaJW5tbndqC8JciSThr7U1cqLpdcsvHcx6PRe"
RECIPIENT = "GV6UUmNxz2RpKxmNAPadYKb7uQpszwqQAu3qLJxVdC52"
GIFT = "5SGKQKgDfKYRv8XerDKWWEycXpz44JCdThmm4Rx6FzuaJujoGRhyYWf1dCVdakkHZPSeKTy3R9KgAR9TNfmEB3Db"
ATA = "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL"
TOKEN = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
FEE_PROGRAM = "pfeeUxB6jkeY1Hxd7CsFCAjcbHA9rWtchMGdZ6VojVZ"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def b58(text, size=None):
    require(isinstance(text, str), "expected base58 string")
    number = 0
    for char in text:
        require(char in DIGITS, "invalid base58 digit")
        number = number * 58 + DIGITS[char]
    raw = bytes(len(text) - len(text.lstrip("1"))) + number.to_bytes((number.bit_length() + 7) // 8, "big")
    require(size is None or len(raw) == size, "invalid decoded width")
    return raw


def short_u16(n):
    require(type(n) is int and 0 <= n <= 65535, "invalid compact-u16")
    out = bytearray()
    while n >= 128:
        out.append((n & 127) | 128)
        n >>= 7
    out.append(n)
    return bytes(out)


def indexes(values, limit):
    require(isinstance(values, list) and all(type(i) is int and 0 <= i < limit for i in values),
            "invalid account index")
    return short_u16(len(values)) + bytes(values)


def wire_message(row):
    """Serialize legacy/v0 JSON messages independently of RPC status and ALT resolution."""
    version = row["version"]
    require(version == "legacy" or type(version) is int and version == 0, "unsupported transaction version")
    msg = row["transaction"]["message"]
    keys = msg["accountKeys"]
    h = msg["header"]
    counts = [h["numRequiredSignatures"], h["numReadonlySignedAccounts"], h["numReadonlyUnsignedAccounts"]]
    require(all(type(x) is int and 0 <= x < 256 for x in counts), "invalid header")
    required, signed_ro, unsigned_ro = counts
    require(signed_ro < required <= len(keys) and required < 128 and unsigned_ro <= len(keys) - required,
            "inconsistent signer counts")
    require(len(keys) == len(set(keys)), "duplicate static address")
    wire = bytearray(b"\x80" if version == 0 else b"")
    wire += bytes(counts) + short_u16(len(keys))
    for key in keys:
        wire += b58(key, 32)
    wire += b58(msg["recentBlockhash"], 32)
    lookups = msg.get("addressTableLookups", [])
    require(isinstance(lookups, list) and (version == 0 or not lookups), "invalid lookup tables")
    total = len(keys) + sum(len(t["writableIndexes"]) + len(t["readonlyIndexes"]) for t in lookups)
    require(total <= 256, "too many accounts")
    wire += short_u16(len(msg["instructions"]))
    for ix in msg["instructions"]:
        program = ix["programIdIndex"]
        require(type(program) is int and 0 < program < len(keys), "invalid program index")
        data = b58(ix["data"])
        wire += bytes([program]) + indexes(ix["accounts"], total) + short_u16(len(data)) + data
    if version == 0:
        wire += short_u16(len(lookups))
        for t in lookups:
            wire += b58(t["accountKey"], 32)
            wire += indexes(t["writableIndexes"], 256) + indexes(t["readonlyIndexes"], 256)
    return bytes(wire)


def verify(row, index_key=None):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    message = wire_message(row)
    tx = row["transaction"]
    signatures = tx["signatures"]
    n = tx["message"]["header"]["numRequiredSignatures"]
    require(len(signatures) == n, "signature count mismatch")
    require(index_key is None or index_key == signatures[0], "wrong transaction index key")
    signers = tx["message"]["accountKeys"][:n]
    for pos, (key, signature) in enumerate(zip(signers, signatures)):
        try:
            Ed25519PublicKey.from_public_bytes(b58(key, 32)).verify(b58(signature, 64), message)
        except InvalidSignature as exc:
            raise InvalidSignature(f"Ed25519 mismatch for {signatures[0]} at signer position {pos}") from exc
    return message, tuple(signers)


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def read_evidence(evidence=None, repo=Path(".")):
    sources = {}
    for path, digest in HASHES.items():
        if evidence is not None:
            data = (evidence / path).read_bytes()
        else:
            data = subprocess.check_output(
                ["git", "-C", str(repo), "show", f"{COMMIT}:{ROOT}/{path}"],
                env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"})
        require(hashlib.sha256(data).hexdigest() == digest, f"source hash mismatch for {path}")
        sources[Path(path).name.split(".")[0]] = json.loads(
            gzip.decompress(data) if path.endswith(".gz") else data, object_pairs_hook=unique_object)
    return sources


def gift_instruction(row):
    """Connect recipient to transfer using only E10's signed static keys and instructions."""
    message = row["transaction"]["message"]
    keys = message["accountKeys"]
    create, transfer = message["instructions"][-2:]
    require(keys[create["programIdIndex"]] == ATA and create["data"] == "", "unexpected ATA instruction")
    payer, destination, owner, mint, system, token = [keys[i] for i in create["accounts"]]
    require((payer, owner, mint, system, token) == (CREATOR, RECIPIENT, MINT, "1" * 32, TOKEN),
            "unexpected destination account configuration")
    source, asset, target, authority = [keys[i] for i in transfer["accounts"]]
    require(keys[transfer["programIdIndex"]] == TOKEN and source != target
            and (asset, target, authority) == (MINT, destination, CREATOR), "transfer reference mismatch")
    data = b58(transfer["data"], 10)
    require(data[0] == 12, "expected TransferChecked")
    return {"recipient": owner, "destination_token_account": destination,
            "base_units": int.from_bytes(data[1:9], "little"), "decimals": data[9]}


def slot_table(rows, table, keys):
    """Check internal consistency only. Block indexes and execution status are unsigned."""
    all_indices = set()
    overlaps = []
    mint_rows = 0
    for group in ("rows", "same_signer_other_tx"):
        last = -1
        for saved in table[group]:
            index = saved["index_in_block"]
            require(type(index) is int and last < index < table["transactions_in_block"]
                    and index not in all_indices, "invalid block index")
            all_indices.add(index)
            last = index
            row = rows[len(all_indices) - 1]
            tx = row["transaction"]
            sig = tx["signatures"][0]
            require(saved["signature"] == sig and row["slot"] == table["slot"], "slot table mismatch")
            require(saved["ok"] == (row["meta"]["err"] is None), "RPC status mismatch")
            loaded = row["meta"]["loadedAddresses"]
            accounts = tx["message"]["accountKeys"] + loaded["writable"] + loaded["readonly"]
            require((MINT in accounts) == (group == "rows"), "mint group mismatch")
            mint_rows += MINT in accounts
            if sig in keys:
                require(keys[sig]["transactionIndex"] == index, "RPC block index mismatch")
                overlaps.append(index)
    require(len(all_indices) == len(rows), "slot table incomplete")
    return {"slot": table["slot"], "indexed_rows": len(all_indices),
            "block_size_reported": table["transactions_in_block"],
            "mint_rows": mint_rows, "mint_successes": sum(s["ok"] for s in table["rows"]),
            "matching_indexes_in_key_file": overlaps}


def record(index, key, value, reason):
    require(index.setdefault(key, value) == value, reason)


def cohort_screen(seen):
    """Compare roles against hash-locked summaries of the 2024 funding cohort."""
    from decimal import Decimal
    source = Path(__file__).resolve().parents[2] / "forensics_v2/reports/nine_wallets"

    def read(name, digest):
        data = (source / name).read_bytes()
        require(hashlib.sha256(data).hexdigest() == digest, f"cohort input changed: {name}")
        return json.loads(data, parse_float=Decimal, object_pairs_hook=unique_object)

    group = read("group15_detail.json", "4415822b1d464c1add7649cf396beaf54b940dfe0c99f3eba4ac6b843526bf7d")
    rec = read("reconciliation.json", "7515b814fb132a266d02c3562deaede8ffa8b2b550f165e905f96c94179f95db")
    fleet = read("fleet_deployers.json", "3b4b3dbf1da3a23fc7ac399c41b3eaa62a6cf668667867bb54e9198cb61b743a")
    paths = read("../fleet_structure/hypotheses.json",
                 "9f72f5cf3779f5f05ff7195cd2e5c9c2bbfbfa5af0f651f679d80f59184e9e14")
    hub = read("../fleet_structure/hub_float.json",
               "5936986ed1e959b8e6990700f672dba74ffb457f1c056c7582c2da9f8faaeedf")
    (sample,) = (g for g in paths["groups"] if g["group"] == "published_fleet")
    # Keep path topology separate from fund tracing. The snapshots overlap.
    seeds = {row["wallet"] for row in sample["paths"]}
    first = {k for row in sample["paths"] for k, _, _ in row["out_top"]}
    second = set()
    for path in sample["paths"]:
        require(set(path["second_hop"]) <= {v[0] for v in path["out_top"]}, "missing first hop")
        second.update(k for links in path["second_hop"].values() for k, _, _ in links)
    creators = {r["creator"] for r in fleet["tokens"]}
    require(len(creators) == len(fleet["tokens"]), "duplicate creator in the archived group")
    funders = Counter(r["creator_first_funder"] for r in fleet["tokens"] if r["creator_first_funder"])
    recipients = {r["wallet"] for r in rec["wallets"]}
    sweeps = group["sweeps"]
    swept = sum(r["lamports"] for r in sweeps)
    require(swept == group["summary"]["swept_to_common_sol"] * 10**9
            and len({(r["sig"], r["instruction"]) for r in sweeps}) == len(sweeps)
            and all(r["wallet"] in recipients for r in sweeps), "sweep mismatch")
    credits = {(c["wallet"], c["sig"], c["slot"], c["lamports"]) for c in group["credits"]}
    require(credits == {(r["wallet"], r["credit_signature"], r["slot"], r["lamports"]) for r in rec["wallets"]}
            and len(credits) == len(group["credits"]) == len(rec["wallets"]), "credit mismatch")
    pnl = [r["realised"] for r in group["tokens"]]
    require(sum(pnl) * 10**9 == sum(w["realised_lamports"] for w in group["wallets"]), "PnL mismatch")
    groups = {
        "recipients": recipients,
        "funding_signers": {k for r in rec["wallets"] for k in r["signers"]},
        "creators": creators,
        "creator_first_funders": set(funders),
        "path_seeds": seeds,
        "top_destinations": first,
        "second_hop_destinations": second,
        "hub_sample_peers": {k for side in ("top_sources", "top_destinations") for k, _ in hub[side]},
        "mints": {r["mint"] for r in group["tokens"]},
        "other_inflows": set(group["other_inflows_sol"]),
        "other_outflows": set(group["other_outflows_sol"]),
    }
    # Keep a role-blind baseline, then separate two documented infrastructure addresses.
    service = {"CebN5WGQ4jvEPvsVU4EoHEpgzq1VV7AbicfhtW4xC9iM": "Pump fee recipient",
               "NEXTbLoCkB51HpLBLojQfpyVAMorm3zzKg7w9NFdqid": "NextBlock tip recipient"}
    present, signers = Counter(), Counter()
    succeeded = Counter()
    for row in seen.values():
        msg = row["transaction"]["message"]
        loaded = row["meta"].get("loadedAddresses") or {}
        accounts = set(msg["accountKeys"]) | set(loaded.get("writable", [])) | set(loaded.get("readonly", []))
        signers.update(msg["accountKeys"][:msg["header"]["numRequiredSignatures"]])
        present.update(accounts)
        if row["meta"]["err"] is None:
            succeeded.update(accounts)
    hits = set().union(*groups.values()).intersection(present)
    return {
        "total_credited_lamports": sum(c[3] for c in credits),
        "path_screen": {"sweeps": len(sweeps), "swept_lamports": swept,
                        "first_sweep_utc": min(r["utc"] for r in sweeps),
                        "distinct_path_keys": len(seeds | first | second),
                        "paths_incomplete": sum(not r["complete"] for r in sample["paths"]),
                        "hub_is_second_hop": hub["hub"] in second,
                        "creators_first_funded_by_hub": funders[hub["hub"]],
                        "creators_also_first_funders": len(creators & set(funders))},
        "reported_realised_sol": str(sum(pnl)),
        "without_best_mint_sol": str(sum(pnl) - max(pnl)),
        "by_role": {role: {"keys": len(keys), "overlap": sorted(keys & hits)} for role, keys in groups.items()},
        "overlap": {k: {"role": service.get(k, "unclassified"), "references": present[k],
                        "rpc_successes": succeeded[k], "signatures": signers[k]} for k in sorted(hits)},
        "unclassified_overlap": sorted(hits - service.keys()),
    }


def audit(sources):
    keys = sources["key_txs"]
    seen = {}
    by_signature = {}
    by_message = {}
    roles = {}
    counts = {}
    overlaps = []
    for name in ("key_txs", "creation_slot_txs", "lead5_by4_txs"):
        capture = sources[name]
        stats = Counter()
        for index, row in (capture.items() if isinstance(capture, dict) else ((None, r) for r in capture)):
            message, signers = verify(row, index)
            sigs = tuple(row["transaction"]["signatures"])
            stats["rows"] += 1
            stats["signatures"] += len(sigs)
            stats["legacy" if row["version"] == "legacy" else "v0"] += 1
            stats["rpc_failed"] += row["meta"]["err"] is not None
            record(by_message, message, sigs, "one message with different signature vectors")
            for signer, sig in zip(signers, sigs):
                record(by_signature, sig, (message, signer), "one signature with different messages or signers")
            if sigs[0] in seen:
                other = seen[sigs[0]]
                missing = object()
                diff = [k for k in set(row) | set(other)
                        if k != "meta" and other.get(k, missing) != row.get(k, missing)]
                diff += ["meta." + k for k in set(row["meta"]) | set(other["meta"])
                         if row["meta"].get(k, missing) != other["meta"].get(k, missing)]
                overlaps.append({"txid": sigs[0], "different_fields": sorted(diff)})
            else:
                seen[sigs[0]] = row
                roles[sigs[0]] = signers
        counts[name] = dict(stats)
    gift = gift_instruction(keys[GIFT])
    gift["signers"] = roles[GIFT]
    gift["rpc_slot"] = keys[GIFT]["slot"]
    gift["rpc_index"] = keys[GIFT]["transactionIndex"]
    fee_messages = []
    for txid, row in keys.items():
        msg = row["transaction"]["message"]
        if MINT not in msg["accountKeys"]:
            continue
        for ix in msg["instructions"]:
            if msg["accountKeys"][ix["programIdIndex"]] != FEE_PROGRAM:
                continue
            data = b58(ix["data"])
            tag = data[:8].hex()
            if tag in {"bd0d8863bba4ed23", "6ffb31064e4e6a12"} and data[8:] == (
                    b"\x01\x00\x00\x00" + b58(RECIPIENT) + b"\x10\x27"):
                fee_messages.append({"txid": txid, "signers": roles[txid], "discriminator": data[:8].hex(),
                                     "rpc_slot": row["slot"], "rpc_failed": row["meta"]["err"] is not None})
    recipient_txs = [k for k, s in roles.items() if RECIPIENT in s]
    first = min(recipient_txs, key=lambda k: (seen[k]["slot"], seen[k]["transactionIndex"]))
    creation = slot_table(sources["creation_slot_txs"], sources["creation_slot"], keys)
    creation["indexed_messages"] = [
        {"txid": r["signature"], "signers": roles[r["signature"]], "rpc_index": r["index_in_block"]}
        for r in sources["creation_slot"]["rows"] if r["signature"] in keys
    ]
    addressed = [
        {"txid": k, "signers": roles[k], "rpc_slot": row["slot"]}
        for k, row in keys.items() if {RECIPIENT, MINT} <= set(row["transaction"]["message"]["accountKeys"])
        and CREATOR in roles[k]
    ]
    return {"source_commit": COMMIT, "captures": counts, "unique_transactions": len(seen),
            "funding_cohort_2024": cohort_screen(seen),
            "unique_messages": len(by_message), "unique_verified_signatures": len(by_signature),
            "unique_signers": len(set(key for group in roles.values() for key in group)),
            "duplicate_rows": overlaps, "creation_rpc": creation, "gift": gift,
            "fee_messages": sorted(fee_messages, key=lambda x: x["rpc_slot"]),
            "creator_signed_with_mint_and_recipient_static": sorted(addressed, key=lambda x: x["rpc_slot"]),
            "recipient_signed": len(recipient_txs), "first_recipient_signature_in_sample_rpc_slot": seen[first]["slot"],
            "recipient_creator_cosigned": sum(CREATOR in roles[k] for k in recipient_txs)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--evidence-dir", type=Path, help="directory containing raw/ and creation_slot.json")
    source.add_argument("--repo", type=Path, default=Path("."), help="Git checkout containing the pinned objects")
    args = parser.parse_args()
    try:
        from cryptography.exceptions import InvalidSignature
    except ImportError:
        parser.error("this optional audit requires cryptography")
    try:
        result = audit(read_evidence(args.evidence_dir, args.repo))
    except InvalidSignature as exc:
        parser.error(str(exc))
    except (ValueError, KeyError, TypeError, IndexError, OSError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
