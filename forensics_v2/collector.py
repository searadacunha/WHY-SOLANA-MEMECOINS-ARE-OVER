"""One cache-only collector, a durable request queue and immutable research snapshots.

No key loading or network transport lives here. Cache misses remain requests, never
empty histories. Live collection requires the separate budget migration in COLLECTOR.md.
"""
from __future__ import annotations

import argparse
import base64
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
import fcntl
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import struct
import subprocess
import time
import uuid

from . import decode, rpc, storage

CONFIG = Path.home() / ".config/forensics_v2/collector.json"
METHODS = {"getTransaction", "getTransactionsForAddress", "getSignaturesForAddress"}
MAX_SOURCE = 32 * 1024 * 1024
SCHEMA_VERSION = 1


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def cache_key(method, params):
    # Match the existing SAR/hrpc cache exactly, including its JSON whitespace.
    return sha(json.dumps([method, params], sort_keys=True).encode())


def validate_request(body):
    if set(body) != {"method", "params"} or body["method"] not in METHODS:
        raise ValueError("only the three read-only history/transaction methods are accepted")
    method, params = body["method"], body["params"]
    if not isinstance(params, list) or len(params) != 2 or not isinstance(params[1], dict):
        raise ValueError("expected [subject, options]")
    subject, opts = params
    pattern = r"[1-9A-HJ-NP-Za-km-z]{64,88}" if method == "getTransaction" else r"[1-9A-HJ-NP-Za-km-z]{32,44}"
    if not isinstance(subject, str) or not re.fullmatch(pattern, subject):
        raise ValueError("invalid base58 subject")
    if opts.get("commitment") != "finalized":
        raise ValueError("collector requires an explicit finalized request")
    if method != "getSignaturesForAddress":
        if opts.get("encoding") != "json" or type(opts.get("maxSupportedTransactionVersion")) is not int:
            raise ValueError("raw JSON and an explicit transaction version ceiling are required")
        if opts["maxSupportedTransactionVersion"] not in (0, 1):
            raise ValueError("unsupported transaction version ceiling")
    if method != "getTransaction":
        if type(opts.get("limit")) is not int or not 1 <= opts["limit"] <= 1000:
            raise ValueError("page limit must be between 1 and 1000")
    if method == "getTransactionsForAddress":
        if opts.get("sortOrder") != "asc" or opts.get("transactionDetails") != "full":
            raise ValueError("full history must use ascending transaction order")
        window = opts.get("filters", {}).get("blockTime", {})
        end = window.get("lt", window.get("lte"))
        if type(window.get("gte")) is not int or type(end) is not int or not 0 <= window["gte"] < end:
            raise ValueError("a bounded blockTime window is required")
    encoded(body)


def normalize(raw):
    identity = rpc._transaction_row(raw)
    meta, message = raw["meta"], raw["transaction"]["message"]
    version = raw.get("version")
    if version != "legacy" and (type(version) is not int or version not in (0, 1)):
        raise ValueError("unknown transaction version")
    keys = decode.account_keys(raw)
    required = message["header"]["numRequiredSignatures"]
    if (type(required) is not int or not 1 <= required <= len(message["accountKeys"])
            or required != len(raw["transaction"]["signatures"]) or not keys
            or "err" not in meta or type(meta["fee"]) is not int or meta["fee"] < 0):
        raise ValueError("incomplete signer or execution metadata")
    for field in ("preBalances", "postBalances"):
        if len(meta[field]) != len(keys) or any(type(n) is not int or n < 0 for n in meta[field]):
            raise ValueError("invalid lamport balances")
    for field in ("preTokenBalances", "postTokenBalances"):
        indexes = [item["accountIndex"] for item in meta.get(field) or []]
        if len(set(indexes)) != len(indexes) or any(type(n) is not int or not 0 <= n < len(keys) for n in indexes):
            raise ValueError("invalid token balance index")
    groups = [group["index"] for group in meta.get("innerInstructions") or []]
    if len(set(groups)) != len(groups) or any(type(n) is not int or not 0 <= n < len(message["instructions"]) for n in groups):
        raise ValueError("invalid inner instruction index")
    for _, instruction in decode._walk_instructions(raw):
        if any(type(n) is not int or not 0 <= n < len(keys)
               for n in [instruction["programIdIndex"], *instruction["accounts"]]):
            raise ValueError("invalid instruction account index")
    result = decode.decode(raw)
    return {**identity, "version": version, "execution_error": meta["err"],
            "fee_lamports": result.fee, "signers": result.signers, "account_keys": keys,
            "owner_deltas": {key: asdict(value) for key, value in result.owners.items()},
            "transfers": [asdict(item) for item in result.transfers],
            "conserved": result.conserved, "residual": result.residual,
            "missing_metadata": [name for name in ("innerInstructions", "preTokenBalances", "postTokenBalances")
                                 if meta.get(name) is None]}


class CacheMiss(RuntimeError):
    pass


class Collector:
    def __init__(self, config):
        self.config = config
        self.root = Path(config["state_root"]).expanduser()
        self.caches = [Path(p).expanduser() for p in config["read_caches"]]
        if not self.root.is_absolute() or any(not p.is_absolute() for p in self.caches):
            raise ValueError("state and cache paths must be absolute")
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.root.stat().st_mode & 0o077:
            raise ValueError("collector state must be private (mode 700)")
        self.quota = config.get("max_state_bytes", 512 * 1024 * 1024)
        if type(self.quota) is not int or not 0 < self.quota <= 1024 ** 3:
            raise ValueError("state quota must be in (0, 1 GiB]")
        self.capacity(0)
        self.db = sqlite3.connect(self.root / "queue.sqlite", timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS requests(
              id TEXT PRIMARY KEY, root_id TEXT NOT NULL, parent TEXT, body TEXT NOT NULL,
              status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, next_at REAL NOT NULL DEFAULT 0,
              updated_at TEXT NOT NULL, error TEXT, page TEXT, next_id TEXT);
            CREATE TABLE IF NOT EXISTS consumers(request_id TEXT, name TEXT, PRIMARY KEY(request_id,name));
            CREATE TABLE IF NOT EXISTS sources(request_id TEXT PRIMARY KEY, record TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS observations(
              signature TEXT, body_sha TEXT, record TEXT NOT NULL, PRIMARY KEY(signature,body_sha));
            CREATE TABLE IF NOT EXISTS provenance(
              request_id TEXT, signature TEXT, body_sha TEXT, PRIMARY KEY(request_id,signature,body_sha));
            CREATE TABLE IF NOT EXISTS errors(id INTEGER PRIMARY KEY, request_id TEXT, utc TEXT, code TEXT);
        """)

    def close(self):
        self.db.close()

    def capacity(self, extra):
        used = sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file())
        if used + extra > self.quota:
            raise storage.StorageError("collector state quota reached; originals are preserved")
        if shutil.disk_usage(self.root).free - extra < storage.INTERNAL_MIN_FREE_BYTES:
            raise storage.StorageError("disk floor would be crossed")

    @contextmanager
    def writer(self):
        if getattr(self, "_owns_writer", False):
            yield
            return
        with open(self.root / "collector.lock", "a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError("another collector owns the writer lock") from None
            self._owns_writer = True
            self._writer_fd = lock.fileno()
            try:
                yield
            finally:
                self._owns_writer = False
                self._writer_fd = None

    def validate(self, body):
        validate_request(body)

    def _enqueue(self, body, consumer, root_id=None, parent=None):
        self.validate(body)
        if not isinstance(consumer, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", consumer):
            raise ValueError("invalid consumer name")
        digest = sha(encoded([body, root_id]))
        self.db.execute("INSERT OR IGNORE INTO requests(id,root_id,parent,body,status,updated_at) VALUES(?,?,?,?,?,?)",
                        (digest, root_id or digest, parent, encoded(body).decode(), "QUEUED", utc()))
        self.db.execute("INSERT OR IGNORE INTO consumers VALUES(?,?)", (digest, consumer))
        return digest

    def enqueue(self, body, consumer):
        self.capacity(65536)
        with self.db:
            return self._enqueue(body, consumer)

    def _source(self, body, job=None):
        name = cache_key(body["method"], body["params"]) + ".json.gz"
        for directory in self.caches:
            path = directory / name
            try:
                with path.open("rb") as stream:
                    before = os.fstat(stream.fileno())
                    raw = stream.read(MAX_SOURCE + 1)
                    after = os.fstat(stream.fileno())
            except FileNotFoundError:
                continue
            if len(raw) > MAX_SOURCE or (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise ValueError("oversized or changing cache entry")
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
                data = stream.read(MAX_SOURCE + 1)
            if len(data) > MAX_SOURCE:
                raise ValueError("decompressed cache entry exceeds limit")
            value = json.loads(data)
            if value.get("method") != body["method"] or value.get("params") != body["params"] or "result" not in value:
                raise ValueError("cache identity mismatch")
            if value.get("error") is not None:
                raise ValueError("cached RPC error")
            return raw, value["result"], {"path": str(path), "sha256": sha(raw),
                   "cache_mtime_hint_utc": datetime.fromtimestamp(after.st_mtime, timezone.utc).isoformat(),
                   "collected_at": None, "collection_time_status": "not_recorded_by_legacy_cache"}
        raise CacheMiss("not in the configured caches; live budget migration is pending")

    def _read_page(self, job, body, result):
        method = body["method"]
        if method == "getTransaction":
            if result is None:
                raise CacheMiss("cached null is not proof of transaction absence")
            row = rpc._transaction_row(result, body["params"][0])
            return [result], [row], None
        full = method == "getTransactionsForAddress"
        check = rpc._PageCheck(full=full)
        ancestors, parent = [], job["parent"]
        while parent:
            prior = self.db.execute("SELECT * FROM requests WHERE id=?", (parent,)).fetchone()
            if prior is None or prior["status"] != "DONE":
                raise ValueError("missing completed parent page")
            ancestors.append(json.loads(prior["page"]))
            parent = prior["parent"]
        for prior in reversed(ancestors):
            check.accept(prior["rows"], prior["cursor"])
        if full:
            if not isinstance(result, dict) or not isinstance(result.get("data"), list) or "paginationToken" not in result:
                raise ValueError("malformed full history page")
            txs = result["data"]
            rows = [rpc._transaction_row(tx) for tx in txs]
            cursor = result["paginationToken"]
        else:
            txs, rows = [], result
            cursor = rows[-1]["signature"] if isinstance(rows, list) and rows else None
        check.accept(rows, cursor)
        if len(rows) > body["params"][1]["limit"]:
            raise ValueError("page exceeds requested limit")
        next_body = None
        if cursor is not None:
            next_body = json.loads(json.dumps(body))
            next_body["params"][1]["paginationToken" if full else "before"] = cursor
        return txs, rows, next_body

    def process(self, job):
        body = json.loads(job["body"])
        raw, result, source = self._source(body, job)
        txs, rows, next_body = self._read_page(job, body, result)
        now = utc()
        observations = []
        for tx in txs:
            identity = rpc._transaction_row(tx)
            # transactionIndex belongs to the provider's page, not the transaction body.
            body_sha = sha(encoded({k: v for k, v in tx.items() if k != "transactionIndex"}))
            available = source.get("collected_at") or now
            record = {**identity, "body_sha256": body_sha, "first_seen_at": now, "available_at": available,
                      "observation_mode": "network" if source.get("collected_at") else "historical_cache",
                      "commitment_requested": body["params"][1]["commitment"],
                      "finalization_independently_verified": False}
            try:
                record["normalized"] = normalize(tx)
                record["status"] = "NORMALIZED"
            except (KeyError, IndexError, ValueError, TypeError, AttributeError, struct.error, rpc.RpcError):
                record["status"] = "RAW_ONLY_SCHEMA_UNSUPPORTED"
            observations.append((identity["signature"], body_sha, encoded(record).decode()))
        self.capacity(len(raw) + sum(len(x[2]) for x in observations) * 2 + 131072)
        raw_dir = self.root / "raw"
        raw_dir.mkdir(exist_ok=True)
        path = raw_dir / (source["sha256"] + ".json.gz")
        if path.exists():
            if sha(path.read_bytes()) != source["sha256"]:
                raise ValueError("immutable raw object was modified")
        else:
            with path.open("xb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            path.chmod(0o400)
        source.update({"request_id": job["id"], "imported_at": now, "raw_object": str(path.relative_to(self.root))})
        cursor = next_body["params"][1].get("paginationToken", next_body["params"][1].get("before")) if next_body else None
        with self.db:
            self.db.executemany("INSERT OR IGNORE INTO observations VALUES(?,?,?)", observations)
            self.db.executemany("INSERT OR IGNORE INTO provenance VALUES(?,?,?)",
                                [(job["id"], sig, digest) for sig, digest, _ in observations])
            self.db.execute("INSERT OR REPLACE INTO sources VALUES(?,?)", (job["id"], encoded(source).decode()))
            self.after_page(job, rows)
            next_id = self._enqueue(next_body, "pagination", job["root_id"], job["id"]) if next_body else None
            self.db.execute("UPDATE requests SET status='DONE',error=NULL,updated_at=?,page=?,next_id=? WHERE id=?",
                            (now, encoded({"rows": rows, "cursor": cursor}).decode(), next_id, job["id"]))

    def after_page(self, job, rows):
        pass

    def heartbeat(self, status, run_id):
        data = encoded({"schema_version": SCHEMA_VERSION, "run_id": run_id, "utc": utc(), "status": status,
                        "pid": os.getpid(), "network_attempts": 0, "mode": "CACHE_ONLY"})
        tmp = self.root / "heartbeat.tmp"
        tmp.write_bytes(data)
        os.replace(tmp, self.root / "heartbeat.json")

    def snapshot(self, run_id, code, extra_files=None, extra_manifest=None):
        # shortcut: metadata is materialized; stream it before increasing the bounded state quota.
        rows = [dict(r) for r in self.db.execute("SELECT * FROM requests ORDER BY id")]
        observations = [json.loads(r[0]) for r in self.db.execute("SELECT record FROM observations ORDER BY signature,body_sha")]
        conflicts = {r[0] for r in self.db.execute("SELECT signature FROM observations GROUP BY signature HAVING count(*)>1")}
        for item in observations:
            if item["signature"] in conflicts:
                item["status"] = "CONTRADICTORY_BODIES"
        sources = [json.loads(r[0]) for r in self.db.execute("SELECT record FROM sources ORDER BY request_id")]
        provenance = [dict(r) for r in self.db.execute("SELECT * FROM provenance ORDER BY request_id,signature,body_sha")]
        consumers = [dict(r) for r in self.db.execute("SELECT * FROM consumers ORDER BY request_id,name")]
        files = {name: gzip.compress(b"".join(encoded(row) + b"\n" for row in values), mtime=0)
                 for name, values in (("observations.jsonl.gz", observations), ("requests.jsonl.gz", rows),
                                      ("sources.jsonl.gz", sources), ("provenance.jsonl.gz", provenance),
                                      ("consumers.jsonl.gz", consumers))}
        files.update(extra_files or {})
        self.capacity(sum(map(len, files.values())) + 65536)
        snapshots = self.root / "snapshots"
        snapshots.mkdir(exist_ok=True)
        temp = snapshots / (".partial-" + run_id)
        temp.mkdir()
        for name, data in files.items():
            (temp / name).write_bytes(data)
        slots = [x["slot"] for x in observations]
        times = [x["blockTime"] for x in observations if type(x["blockTime"]) is int]
        manifest = {"schema_version": SCHEMA_VERSION, "run_id": run_id, **code, "created_at": utc(),
                    "config": self.config, "config_sha256": sha(encoded(self.config)), "mode": "CACHE_ONLY",
                    "status": "PARTIAL" if any(r["status"] != "DONE" for r in rows) or conflicts else "CACHE_REPLAY_DONE",
                    "network_attempts": 0, "coverage": {"history_complete": False, "basis": "cached_requests_only",
                    "transactions": len(observations), "distinct_signatures": len({x["signature"] for x in observations}),
                    "normalized": sum(x["status"] == "NORMALIZED" for x in observations),
                    "raw_only": sum(x["status"] == "RAW_ONLY_SCHEMA_UNSUPPORTED" for x in observations),
                    "contradictory_signatures": len(conflicts), "requests": len(rows),
                    "completed_requests": sum(r["status"] == "DONE" for r in rows),
                    "slots": [min(slots), max(slots)] if slots else None,
                    "block_time": [min(times), max(times)] if times else None,
                    "missing_block_time": sum(x["blockTime"] is None for x in observations)},
                    "collection": {"imported_at": utc(), "original_collection_time": "unknown; see sources"},
                    "source_manifest": "sources.jsonl.gz",
                    "reproduction": "python -m forensics_v2.collector --config <same private config> "
                                    "run --max-jobs 25 --max-seconds 30; verify <snapshot>",
                    "files": {name: sha(data) for name, data in files.items()}}
        manifest.update(extra_manifest or {})
        if manifest["mode"] == "NETWORK":
            manifest["coverage"]["basis"] = "bounded_network_and_cached_requests; see per-source collection times"
            if conflicts:
                manifest["status"] = "PARTIAL"
        (temp / "manifest.json").write_bytes(encoded(manifest) + b"\n")
        for file in temp.iterdir():
            with file.open("rb") as stream:
                os.fsync(stream.fileno())
            file.chmod(0o400)
        target = snapshots / run_id
        os.rename(temp, target)
        target.chmod(0o500)
        return target

    def next_job(self):
        return self.db.execute("SELECT * FROM requests WHERE status IN ('QUEUED','WAITING_CACHE','WAITING_NETWORK') "
                               "AND next_at<=? ORDER BY rowid LIMIT 1", (time.time(),)).fetchone()

    def run(self, max_jobs, max_seconds, code):
        if not 1 <= max_jobs <= 1000 or not 0 < max_seconds <= 300:
            raise ValueError("cycle must be bounded to 1..1000 requests and at most 300 seconds")
        run_id = datetime.now(timezone.utc).strftime("m1-%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]
        start = time.monotonic()
        with self.writer():
            self.capacity(131072)
            with self.db:
                self.db.execute("UPDATE requests SET status='QUEUED' WHERE status='RUNNING'")
            self.heartbeat("RUNNING", run_id)
            try:
                for _ in range(max_jobs):
                    if time.monotonic() - start >= max_seconds:
                        break
                    job = self.next_job()
                    if job is None:
                        break
                    with self.db:
                        self.db.execute("UPDATE requests SET status='RUNNING',attempts=attempts+1 WHERE id=?", (job["id"],))
                    try:
                        self.process(job)
                    except (CacheMiss, ValueError, KeyError, TypeError, rpc.RpcError, EOFError, OSError) as exc:
                        status = getattr(exc, "retry_status", "WAITING_CACHE") if isinstance(exc, CacheMiss) else "ERROR"
                        code_name = type(exc).__name__ + ": " + rpc.redact(str(exc))[:300]
                        next_at = time.time() + min(3600, 60 * 2 ** min(job["attempts"], 6))
                        with self.db:
                            self.db.execute("UPDATE requests SET status=?,error=?,updated_at=?,next_at=? WHERE id=?",
                                            (status, code_name, utc(), next_at, job["id"]))
                            self.db.execute("INSERT INTO errors(request_id,utc,code) VALUES(?,?,?)",
                                            (job["id"], utc(), code_name))
                    self.heartbeat("RUNNING", run_id)
                snapshot = self.snapshot(run_id, code)
                self.heartbeat("STOPPED_AFTER_BOUNDED_CYCLE", run_id)
                return snapshot
            except BaseException:
                self.heartbeat("INTERRUPTED", run_id)
                raise


def code_identity():
    root = Path(__file__).resolve().parent.parent
    deployment = root / "DEPLOYMENT.json"
    if deployment.exists():
        identity = json.loads(deployment.read_bytes())
        for name, digest in identity["code_files"].items():
            if Path(name).is_absolute() or ".." in Path(name).parts or sha((root / name).read_bytes()) != digest:
                raise ValueError("deployed code differs from its manifest")
        return identity
    commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    dirty = bool(subprocess.check_output(["git", "-C", str(root), "status", "--porcelain",
                                         "--untracked-files=normal"], text=True))
    files = {str(p.relative_to(root)): sha(p.read_bytes())
             for p in (Path(__file__), root / "forensics_v2/rpc.py", root / "forensics_v2/decode.py",
                       root / "forensics_v2/live.py", root / "forensics_v2/collector_service.py",
                       root / "forensics_v2/sar_bridge.py")}
    return {"code_sha": commit, "code_dirty": dirty, "code_files": files}


def verify_snapshot(path, state_root):
    manifest = json.loads((path / "manifest.json").read_bytes())
    for name, digest in manifest["files"].items():
        if Path(name).name != name or sha((path / name).read_bytes()) != digest:
            raise ValueError("snapshot file hash mismatch")
    with gzip.open(path / "sources.jsonl.gz", "rt") as stream:
        for line in stream:
            source = json.loads(line)
            relative = Path(source["raw_object"])
            if relative.is_absolute() or ".." in relative.parts or sha((state_root / relative).read_bytes()) != source["sha256"]:
                raise ValueError("raw source hash mismatch")
    if "attempts.jsonl.gz" in manifest["files"]:
        with gzip.open(path / "attempts.jsonl.gz", "rt") as stream:
            for line in stream:
                attempt = json.loads(line)
                if attempt["raw_object"] is None:
                    continue
                relative = Path(attempt["raw_object"])
                if relative.is_absolute() or ".." in relative.parts:
                    raise ValueError("invalid attempt raw path")
                raw = (state_root / relative).read_bytes()
                if sha(raw) != attempt["raw_sha256"]:
                    raise ValueError("attempt raw hash mismatch")
                wrapper = json.loads(gzip.decompress(raw))
                if sha(base64.b64decode(wrapper["wire_base64"], validate=True)) != wrapper["wire_sha256"]:
                    raise ValueError("wire response hash mismatch")
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=CONFIG)
    commands = parser.add_subparsers(dest="command", required=True)
    enqueue = commands.add_parser("enqueue")
    enqueue.add_argument("request", type=Path)
    enqueue.add_argument("--consumer", required=True)
    run = commands.add_parser("run")
    run.add_argument("--max-jobs", type=int, default=25)
    run.add_argument("--max-seconds", type=int, default=30)
    commands.add_parser("status")
    verify = commands.add_parser("verify")
    verify.add_argument("snapshot", type=Path)
    args = parser.parse_args(argv)
    config = json.loads(args.config.read_bytes())
    if config.get("network_enabled"):
        from .live import LiveCollector
        collector = LiveCollector(config)
    else:
        collector = Collector(config)
    try:
        if args.command == "enqueue":
            print(collector.enqueue(json.loads(args.request.read_bytes()), args.consumer))
        elif args.command == "run":
            snapshot = collector.run(args.max_jobs, args.max_seconds, code_identity())
            manifest = verify_snapshot(snapshot, collector.root)
            print(json.dumps({"snapshot": str(snapshot), "status": manifest["status"],
                              "network_attempts": manifest["network_attempts"]}))
            if manifest["status"] == "PARTIAL":
                raise SystemExit(2)
        elif args.command == "verify":
            print(json.dumps(verify_snapshot(args.snapshot, collector.root), indent=2))
        else:
            rows = collector.db.execute("SELECT status,count(*) AS n FROM requests GROUP BY status")
            heartbeat = collector.root / "heartbeat.json"
            print(json.dumps({"mode": "NETWORK" if config.get("network_enabled") else "CACHE_ONLY",
                              "requests": [dict(r) for r in rows],
                              "heartbeat": json.loads(heartbeat.read_text()) if heartbeat.exists() else None}, indent=2))
    finally:
        collector.close()


if __name__ == "__main__":
    main()
