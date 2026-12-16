"""Private, offline audit of an explicit wallet registry against the existing SQLite transaction cache.

No ownership discovery, trip cutting, valuation, network client or historical-file replacement.
See docs/LEDGER_SNAPSHOT.md for the evidence boundary and reproduction command.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import sqlite3
import struct
import subprocess
import zlib
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from .. import decode as D
from .trades_ledger import row_from_raw

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "private_trades" / "snapshot_runs"
ROLES = {"declared_wallet", "verified_attribution", "candidate", "exchange_deposit"}
PERSONAL = {"declared_wallet", "verified_attribution"}


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def integer(value: Any) -> int:
    if type(value) is not int or value < 0:
        raise ValueError("expected a nonnegative integer")
    return value


def registry(path: Path) -> dict[str, dict[str, Any]]:
    rows = json.loads(path.read_text())
    if not isinstance(rows, list) or not rows:
        raise ValueError("wallet registry must be a nonempty list")
    out = {}
    for r in rows:
        w = r["wallet"]
        if len(D.b58decode(w)) != 32 or D.b58encode(D.b58decode(w)) != w:
            raise ValueError("invalid wallet address")
        if w in out or r["role"] not in ROLES or not r.get("source") or "available_at" not in r:
            raise ValueError("duplicate wallet or missing attribution evidence")
        out[w] = r
    return out


def validate(raw: dict[str, Any], sig: str) -> list[str]:
    if raw["transaction"]["signatures"][0] != sig:
        raise ValueError("cache signature differs from transaction")
    keys = D.account_keys(raw)
    m = raw["meta"]
    if "err" not in m:
        raise ValueError("missing transaction status")
    if len(set(keys)) != len(keys) or len(keys) != len(m["preBalances"]) or len(keys) != len(m["postBalances"]):
        raise ValueError("duplicate keys or balance dimensions differ")
    for n in [raw["slot"], m["fee"], *m["preBalances"], *m["postBalances"]]:
        integer(n)
    if raw.get("blockTime") is not None:
        integer(raw["blockTime"])
    if raw.get("transactionIndex") is not None:
        integer(raw["transactionIndex"])
    for side in ("preTokenBalances", "postTokenBalances"):
        seen = set()
        if not isinstance(m.get(side), list):
            raise ValueError("missing token balance array")
        for b in m[side]:
            i = integer(b["accountIndex"])
            amount = b["uiTokenAmount"]["amount"]
            if i >= len(keys) or i in seen or not isinstance(amount, str) or not re.fullmatch(r"[0-9]+", amount):
                raise ValueError("invalid token balance")
            integer(b["uiTokenAmount"]["decimals"])
            if not isinstance(b.get("owner"), str) or not b["owner"] or not b.get("mint"):
                raise ValueError("missing token owner or mint")
            seen.add(i)
    if m["err"] is not None:
        delta = [post - pre for pre, post in zip(m["preBalances"], m["postBalances"])]
        token_pre = {(b["accountIndex"], b["mint"], b["owner"]): b["uiTokenAmount"]["amount"]
                     for b in m["preTokenBalances"]}
        token_post = {(b["accountIndex"], b["mint"], b["owner"]): b["uiTokenAmount"]["amount"]
                      for b in m["postTokenBalances"]}
        if delta != [-m["fee"]] + [0] * (len(keys) - 1) or token_pre != token_post:
            raise ValueError("failed transaction changes more than its network fee")
    return keys


def observations(raw: dict[str, Any], wallet: str, keys: list[str]) -> list[dict[str, Any]]:
    """Account snapshots, not a balance manufactured by summing the extracted flows."""
    m = raw["meta"]
    common = {"wallet": wallet, "sig": raw["transaction"]["signatures"][0], "slot": raw["slot"],
              "transaction_index": raw.get("transactionIndex"), "t": raw.get("blockTime")}
    out = []
    if wallet in keys:
        i = keys.index(wallet)
        out.append({**common, "account": wallet, "asset": "SOL_NATIVE", "decimals": 9,
                    "pre": m["preBalances"][i], "post": m["postBalances"][i]})
    before = {b["accountIndex"]: b for b in m["preTokenBalances"]}
    after = {b["accountIndex"]: b for b in m["postTokenBalances"]}
    for i in sorted(before.keys() | after.keys()):
        b, a = before.get(i), after.get(i)
        sample = a or b
        if wallet not in {x.get("owner") for x in (b, a) if x}:
            continue
        if b and a and (b["mint"], b.get("owner"), b["uiTokenAmount"]["decimals"]) != (
            a["mint"], a.get("owner"), a["uiTokenAmount"]["decimals"]
        ):
            raise ValueError("token account owner, mint or decimals changed")
        # A missing side is zero only when the account did not exist on that side.
        pre = int(b["uiTokenAmount"]["amount"]) if b else 0 if m["preBalances"][i] == 0 else None
        post = int(a["uiTokenAmount"]["amount"]) if a else 0 if m["postBalances"][i] == 0 else None
        if pre is None or post is None:
            raise ValueError("missing token endpoint on an existing account")
        out.append({**common, "account": keys[i], "asset": sample["mint"],
                    "decimals": sample["uiTokenAmount"]["decimals"], "pre": pre, "post": post})
    return out


def reconcile(obs: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    groups = defaultdict(list)
    for r in obs:
        groups[(r["wallet"], r["account"], r["asset"])].append(r)
    balances, anomalies = [], []
    for (wallet, account, asset), rs in sorted(groups.items()):
        rs.sort(key=lambda r: (r["slot"], r["transaction_index"] if r["transaction_index"] is not None else -1, r["sig"]))
        counts = Counter(r["slot"] for r in rs)
        ordered = all(counts[r["slot"]] == 1 or r["transaction_index"] is not None for r in rs)
        indices = [(r["slot"], r["transaction_index"]) for r in rs]
        ordered = ordered and len(indices) == len(set(indices))
        known = all(r["pre"] is not None and r["post"] is not None for r in rs)
        base = {"wallet": wallet, "account": account, "asset": asset}
        gaps = []
        if ordered and known:
            for prev, cur in zip(rs, rs[1:]):
                gap = cur["pre"] - prev["post"]
                if gap:
                    gaps.append(gap)
                    anomalies.append({**base, "kind": "balance_gap", "previous_sig": prev["sig"],
                                      "sig": cur["sig"], "gap_raw": gap})
        else:
            anomalies.append({**base, "kind": "unknown_order_or_balance"})
        delta = sum(r["post"] - r["pre"] for r in rs) if known else None
        opening, closing = (rs[0]["pre"], rs[-1]["post"]) if ordered else (None, None)
        residual = closing - opening - delta if ordered and known else None
        balances.append({**base, "decimals": rs[0]["decimals"], "observations": len(rs),
                         "first_slot": rs[0]["slot"], "last_slot": rs[-1]["slot"],
                         "first_sig": rs[0]["sig"], "last_sig": rs[-1]["sig"],
                         "first_pre_raw": opening, "last_post_raw": closing,
                         "observed_delta_raw": delta, "residual_raw": residual, "gap_count": len(gaps),
                         "status": "UNKNOWN" if not ordered or not known else "GAPS" if gaps else "OBSERVED_CHAIN_ONLY",
                         "period_opening_known": False, "history_complete": False})
    return balances, anomalies


def scan(cache: Path, wallets: dict[str, dict[str, Any]], start: int, end: int) -> dict[str, Any]:
    """One read-only SQLite snapshot. No RpcClient (even a cache miss cannot spend credits)."""
    rows, obs, anomalies, sources, transfers = [], [], [], [], []
    counts = Counter()
    digest = hashlib.sha256()
    with sqlite3.connect(cache.resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.execute("BEGIN")
        for sig, body in db.execute("SELECT sig, body FROM tx ORDER BY sig"):
            counts["cached"] += 1
            for part in (sig.encode(), body):
                digest.update(len(part).to_bytes(8, "big"))
                digest.update(part)
            try:
                raw_bytes = zlib.decompress(body)
                raw = json.loads(raw_bytes)
                keys = validate(raw, sig)
                owners = {b.get("owner") for side in ("preTokenBalances", "postTokenBalances") for b in raw["meta"][side]}
                selected = sorted(wallets.keys() & (set(keys) | owners))
                if not selected:
                    counts["outside_registry"] += 1
                    continue
                if raw.get("blockTime") is None:
                    counts["missing_time"] += 1
                    anomalies.append({"sig": sig, "kind": "missing_time", "wallets": selected})
                    continue
                if not start <= raw["blockTime"] < end:
                    counts["outside_period"] += 1
                    continue
                # Stage a whole transaction so a bad owner cannot leave half a transaction in the export.
                txrows, txobs = [], []
                decoded = D.decode(raw)
                for wallet in selected:
                    r = row_from_raw(wallet, sig, raw)
                    r["role"] = wallets[wallet]["role"]
                    r["transaction_index"] = raw.get("transactionIndex")
                    r["economic_sol_delta"] = r["native"] + r["wsol"] + r["rent"]
                    r["network_fee_paid"] = r["fee"] if wallet == r["payer"] else 0
                    r["tips_paid"] = sum(m["n"] for m in r["moves"]
                                         if m["k"] == "sol_transfer" and m["src"] == wallet and m["dst"] in D.JITO_TIP)
                    r["token_residual"] = decoded.token_residual
                    txrows.append(r)
                    txobs.extend(observations(raw, wallet, keys))
                rows.extend(txrows)
                obs.extend(txobs)
                sources.append({"sig": sig, "slot": raw["slot"], "t": raw["blockTime"],
                                "raw_sha256": hashlib.sha256(raw_bytes).hexdigest(), "collected_at": None})
                counts["selected"] += 1
            except (ValueError, KeyError, TypeError, IndexError, zlib.error, OverflowError, struct.error) as e:
                counts["invalid"] += 1
                anomalies.append({"sig": sig, "kind": "invalid_transaction", "error": type(e).__name__, "detail": str(e)})
    for r in rows:
        if not r["conserved"] or r["unresolved"] or r["token_residual"]:
            anomalies.append({"wallet": r["w"], "sig": r["sig"], "kind": "decoder_residual",
                              "conserved": r["conserved"], "unresolved_lamports": r["unresolved"],
                              "token_residual": r["token_residual"]})
        for index, (src, dst, amount, basis) in enumerate(r["edges"]):
            # Keep each edge once when both ends are selected; equal repeated instructions remain distinct.
            if dst == r["w"] and src in wallets:
                continue
            transfers.append({"sig": r["sig"], "edge_index": index, "slot": r["slot"], "t": r["t"],
                              "src": src, "dst": dst, "lamports": amount, "basis": basis,
                              "internal_personal": all(wallets.get(w, {}).get("role") in PERSONAL for w in (src, dst)),
                              "to_exchange_deposit": wallets.get(dst, {}).get("role") == "exchange_deposit"})
    balances, gaps = reconcile(obs)
    anomalies.extend(gaps)
    for wallet in wallets:
        if not any(r["w"] == wallet for r in rows):
            anomalies.append({"wallet": wallet, "kind": "no_observations_not_inactivity"})
    assert counts["cached"] == sum(counts[k] for k in ("selected", "outside_registry", "outside_period",
                                                      "missing_time", "invalid"))
    return {"rows": rows, "observations": obs, "balances": balances, "anomalies": anomalies,
            "sources": sources, "transfers": transfers, "counts": dict(counts), "cache_content_sha256": digest.hexdigest()}


def csv_write(path: Path, rows: list[dict[str, Any]], empty_columns: list[str]) -> None:
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else empty_columns)
        writer.writeheader()
        writer.writerows({k: json.dumps(v, sort_keys=True) if isinstance(v, (dict, list)) else v for k, v in r.items()}
                         for r in rows)


def run(cache: Path, wallet_file: Path, output: Path, start: int, end: int, parquet: bool = False) -> dict[str, Any]:
    if start >= end:
        raise ValueError("empty or reversed period")
    registry_hash = sha(wallet_file)
    wallets = registry(wallet_file)
    if output.exists():
        raise FileExistsError("run already exists; choose a fresh run_id")
    output.mkdir(mode=0o700, parents=True)
    (output / "INCOMPLETE").write_text("Outputs are not valid until manifest.json exists.\n")
    result = scan(cache, wallets, start, end)
    if sha(wallet_file) != registry_hash:
        raise ValueError("wallet registry changed during the scan")
    for name in ("rows", "observations", "balances", "transfers"):
        csv_write(output / (name + ".csv"), result[name], ["wallet", "sig"])
    for name in ("anomalies", "sources"):
        (output / (name + ".jsonl")).write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in result[name]))
    (output / "wallet_registry.json").write_text(json.dumps(list(wallets.values()), indent=2) + "\n")
    if parquet:
        import duckdb
        with duckdb.connect() as db:
            # Parquet has no INT128: DECIMAL(38,0) keeps integer units; HUGEINT would be written as DOUBLE.
            columns = {"slot", "t", "transaction_index", "fee", "pre", "post", "native", "wsol", "rent",
                       "unresolved", "economic_sol_delta", "network_fee_paid", "tips_paid"}
            projection = ", ".join('CAST("%s" AS DECIMAL(38,0)) AS "%s"' % (c, c) if c in columns else '"%s"' % c
                                   for c in result["rows"][0]) if result["rows"] else "*"
            table = db.read_csv(str(output / "rows.csv"), all_varchar=True).project(projection)
            table.write_parquet(str(output / "rows.parquet"))
    times = [r["t"] for r in result["rows"]]
    slots = [r["slot"] for r in result["rows"]]
    git_root = ROOT.parent
    code_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=git_root, text=True).strip()
    changed = subprocess.check_output(["git", "status", "--porcelain"], cwd=git_root, text=True).strip()
    code_paths = [Path(__file__), ROOT / "decode.py", ROOT / "investigations/trades_ledger.py",
                  ROOT / "investigations/trades_2024.py", ROOT / "trace.py", ROOT / "rpc.py"]
    manifest = {
        "run_id": output.name, "schema_version": 1, "code_sha": code_sha, "working_tree_dirty": bool(changed),
        "code_files": {str(p.relative_to(git_root)): sha(p) for p in code_paths},
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "period": {"start_inclusive": start, "end_exclusive": end},
        "observed": {"time_min": min(times) if times else None, "time_max": max(times) if times else None,
                     "slot_min": min(slots) if slots else None, "slot_max": max(slots) if slots else None},
        "collection": {"mode": "read_only_cache", "rpc_attempts": 0, "credits": 0, "original_collected_at": None},
        "source_manifest": "sources.jsonl", "cache": str(cache.resolve()),
        "cache_content_sha256": result["cache_content_sha256"], "registry_sha256": registry_hash,
        "configuration": {"roles": sorted(ROLES), "personal_roles": sorted(PERSONAL), "parquet": parquet},
        "counts": result["counts"], "wallet_rows": len(result["rows"]), "anomalies": len(result["anomalies"]),
        "anomaly_scope": "invalid_transaction covers the entire cache; other anomalies concern selected wallets",
        "coverage": "INCOMPLETE_CACHE_NO_SIGNATURE_CENSUS",
        "status": "PARTIAL_WITH_ANOMALIES" if result["anomalies"] else "PARTIAL",
        "realized_sol": None, "unrealized_sol": None, "usd": None,
        "valuation": "Not computed: no complete attributed cost basis or dated liquidation quotes supplied.",
        "reproduce": ["python", "-m", "forensics_v2.investigations.ledger_snapshot", "--cache", str(cache.resolve()),
                      "--wallets", str(wallet_file.resolve()), "--start", str(start), "--end", str(end),
                      "--run-id", output.name + "-repro"] + (["--parquet"] if parquet else []),
    }
    report = ["# Private cache reconciliation", "", "Status: " + manifest["status"], "",
              "This is an observed transaction ledger, not personal trading PnL.",
              "Attribution comes only from the supplied registry.",
              "Exchange deposit senders remain unattributed; exchange deposits and rent refunds are not profit.",
              "No signature census or independent period-end balances were supplied.",
              "Even a gap-free chain is not proof of completeness.",
              "The first observed pre-balance is not the period opening balance; its origin and cost basis remain unknown.",
              "", f"Cached transactions examined: {result['counts'].get('cached', 0)}; wallet rows: {len(result['rows'])}.",
              f"Anomalies: {len(result['anomalies'])}. RPC attempts and credits: 0.", "",
              "Invalid-transaction anomalies concern the entire cache, not necessarily registered wallets.",
              "Network fees, standalone tips, native SOL, wrapped SOL and token-account rent are separate columns.",
              "Fees and tips are already included in the economic SOL delta; their columns must not be subtracted again.",
              "Tips are charged once to the paying transaction; no same-slot trade association is asserted.",
              "Technical transfer rows and economic owner deltas are alternative views and must not be added together.",
              "Token residuals describe the whole transaction and must not be summed across wallet rows.",
              "", "Not established: realized/latent PnL, USD results, capital at risk, liquidity, slippage, portfolio drawdown,",
              "MFE/MAE, result concentration or representative best/worst trades. No price is a realizable exit quote here.",
              "Next: restore the private wallet evidence and signature census, compare these rows with the old ledger,",
              "resolve anomalies, obtain dated prices and the Kraken export, then review cost basis before computing PnL."]
    (output / "REPORT.md").write_text("\n".join(report) + "\n")
    manifest["outputs"] = {p.name: sha(p) for p in sorted(output.iterdir()) if p.is_file() and p.name != "INCOMPLETE"}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (output / "INCOMPLETE").unlink()
    for p in output.iterdir():
        p.chmod(0o600)
    return manifest


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--wallets", type=Path, required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--start", type=int, required=True, help="UTC Unix timestamp, inclusive")
    p.add_argument("--end", type=int, required=True, help="UTC Unix timestamp, exclusive")
    p.add_argument("--parquet", action="store_true", help="use the already installed DuckDB; never installs anything")
    a = p.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,100}", a.run_id):
        p.error("run_id must be a simple directory name")
    os.umask(0o077)
    manifest = run(a.cache, a.wallets, PRIVATE / a.run_id, a.start, a.end, a.parquet)
    print(json.dumps({k: manifest[k] for k in ("run_id", "status", "wallet_rows", "anomalies")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
