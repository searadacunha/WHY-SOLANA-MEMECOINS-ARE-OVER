"""Single-worker read transport. Secrets travel over a child pipe, never argv/logs.

The legacy file total remains a monotonically increasing reservation upper bound.
Provider usage, actual attempts and estimated billed credits are separate evidence.
"""
from __future__ import annotations

import base64
from contextlib import contextmanager
import fcntl
import gzip
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid

from . import collector as C, rpc
from .keys import fingerprint, keys_in_file

READ_METHODS = C.METHODS | {"getAccountInfo", "getMultipleAccounts", "getBlock",
                          "getTokenLargestAccounts", "getTokenSupply", "getBalance", "getSlot"}


class Blocked(rpc.RpcError):
    pass


class RetryLater(C.CacheMiss):
    retry_status = "WAITING_NETWORK"


def atomic(path, data):
    path = Path(path)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix="." + path.name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        Path(name).unlink(missing_ok=True)


def validate(body):
    if not isinstance(body, dict) or set(body) != {"method", "params"} or body["method"] not in READ_METHODS:
        raise ValueError("unsupported read method")
    method, params = body["method"], body["params"]
    if not isinstance(params, list) or not params or not isinstance(params[-1], dict):
        raise ValueError("explicit RPC options required")
    opts = params[-1]
    if opts.get("commitment") != "finalized":
        raise ValueError("finalized commitment required")
    if method == "getSlot":
        if len(params) != 1:
            raise ValueError("getSlot expects options only")
    elif len(params) != 2:
        raise ValueError("subject and options required")
    elif method == "getBlock":
        if type(params[0]) is not int or params[0] < 0:
            raise ValueError("invalid slot")
    elif method == "getMultipleAccounts":
        if not isinstance(params[0], list) or not 1 <= len(params[0]) <= 100:
            raise ValueError("invalid account batch")
        if any(not isinstance(x, str) or not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", x) for x in params[0]):
            raise ValueError("invalid account address")
    else:
        pattern = r"[1-9A-HJ-NP-Za-km-z]{64,88}" if method == "getTransaction" else r"[1-9A-HJ-NP-Za-km-z]{32,44}"
        if not isinstance(params[0], str) or not re.fullmatch(pattern, params[0]):
            raise ValueError("invalid subject")
    if method in {"getTransaction", "getTransactionsForAddress", "getBlock"}:
        if opts.get("encoding") != "json" or type(opts.get("maxSupportedTransactionVersion")) is not int:
            raise ValueError("explicit raw transaction encoding/version required")
        if opts["maxSupportedTransactionVersion"] not in (0, 1):
            raise ValueError("unsupported transaction version")
    if method in {"getSignaturesForAddress", "getTransactionsForAddress"}:
        if type(opts.get("limit")) is not int or not 1 <= opts["limit"] <= 1000:
            raise ValueError("invalid page limit")
    if method == "getTransactionsForAddress":
        if opts.get("transactionDetails") not in ("full", "signatures") or opts.get("sortOrder") not in ("asc", "desc"):
            raise ValueError("explicit history order and detail required")
    C.encoded(body)


def reserved_cost(body):
    if body["method"] == "getTransactionsForAddress":
        options = body["params"][-1]
        return 10 if options["transactionDetails"] == "signatures" else 10 * math.ceil(options["limit"] / 100)
    return 1


def billed_estimate(body, result):
    if body["method"] == "getTransactionsForAddress":
        if body["params"][-1]["transactionDetails"] == "signatures":
            return 10
        return 10 * max(1, math.ceil(len(result["data"]) / 100))
    return 1


def bounded_http(url, data, headers, deadline, lock_fd=None):
    """The parent kills the entire HTTP attempt at the monotonic deadline, including DNS/read stalls."""
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("end-to-end network deadline")
    command = [sys.executable, "-B", "-m", "forensics_v2.live", "--http-child"]
    child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             cwd=Path(__file__).resolve().parent.parent, pass_fds=() if lock_fd is None else (lock_fd,))
    request = C.encoded({"url": url, "data": None if data is None else base64.b64encode(data).decode(),
                         "headers": headers, "timeout": remaining})
    try:
        output, _ = child.communicate(request, timeout=max(0.001, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        child.kill()
        child.communicate()
        raise TimeoutError("end-to-end network deadline; HTTP child terminated") from None
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
    if child.returncode != 0:
        raise OSError("HTTP child failed without a usable response")
    reply = json.loads(output)
    if "error" in reply:
        raise OSError("HTTP transport: " + reply["error"])
    return reply["status"], base64.b64decode(reply["body"], validate=True)


def http_child():
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    doc = json.load(sys.stdin)
    # Keep a hard deadline even if the controlling worker is killed.
    signal.setitimer(signal.ITIMER_REAL, max(0.001, doc["timeout"]))
    data = None if doc["data"] is None else base64.b64decode(doc["data"], validate=True)
    req = urllib.request.Request(doc["url"], data=data, headers=doc["headers"])
    try:
        try:
            response = urllib.request.build_opener(NoRedirect()).open(req, timeout=doc["timeout"])
        except urllib.error.HTTPError as error:
            response = error
        with response:
            body = response.read(C.MAX_SOURCE + 1)
            if len(body) > C.MAX_SOURCE:
                raise ValueError("response too large")
            result = {"status": response.code, "body": base64.b64encode(body).decode()}
    except (OSError, ValueError, urllib.error.URLError) as error:
        result = {"error": type(error).__name__}
    sys.stdout.write(json.dumps(result))


class LiveCollector(C.Collector):
    def __init__(self, config, budget_path=None, transport=bounded_http):
        super().__init__(config)
        self.budget_path = Path(budget_path or rpc.SHARED_BUDGET_CONFIG)
        self.transport = self._http if transport is bounded_http else transport
        self.deadline = 0.0
        self.cycle_attempts = 0
        self.attempt_limit = 0
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS job_options(id TEXT PRIMARY KEY, options TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY, source TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS attempts(
              id TEXT PRIMARY KEY, request_id TEXT, day TEXT, reserved_at TEXT, reserved_credits INTEGER,
              counter_before INTEGER, counter_after INTEGER, status TEXT, started_at TEXT, received_at TEXT,
              http_status INTEGER, billed_estimate INTEGER, raw_object TEXT, raw_sha256 TEXT, sar_attempt TEXT);
            CREATE TABLE IF NOT EXISTS service_state(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)

    validate = staticmethod(validate)

    def _http(self, url, data, headers, deadline):
        # An orphaned HTTP child retains the same flock until it exits or its alarm fires.
        return bounded_http(url, data, headers, deadline, getattr(self, "_writer_fd", None))

    def options(self, job_id):
        row = self.db.execute("SELECT options FROM job_options WHERE id=?", (job_id,)).fetchone()
        return json.loads(row[0]) if row else {}

    def submit(self, body, consumer, options=None, scope=None):
        options = options or {}
        if set(options) - {"fresh", "window", "follow_pages", "fetch_transactions", "sar_ticket", "expires_at", "priority"}:
            raise ValueError("unknown queue options")
        if "window" in options:
            a, b = options["window"]
            if type(a) is not int or type(b) is not int or not 0 <= a < b:
                raise ValueError("invalid observation window")
        self.capacity(65536)
        with self.db:
            identity = self._enqueue(body, consumer, scope)
            self.db.execute("INSERT OR IGNORE INTO job_options VALUES(?,?)", (identity, C.encoded(options).decode()))
        return identity

    def _enqueue(self, body, consumer, root_id=None, parent=None):
        identity = super()._enqueue(body, consumer, root_id, parent)
        if parent:
            self.db.execute("INSERT OR IGNORE INTO job_options SELECT ?,options FROM job_options WHERE id=?", (identity, parent))
        return identity

    def next_job(self):
        background_full = self.background_used(C.utc()[:10]) >= 500
        return self.db.execute("SELECT r.* FROM requests r LEFT JOIN job_options o ON o.id=r.id "
            "WHERE r.status IN ('QUEUED','RUNNING','WAITING_CACHE','WAITING_NETWORK') AND r.next_at<=? "
            "AND (?=0 OR json_extract(o.options,'$.sar_ticket') IS NOT NULL "
            "OR json_extract(o.options,'$.fresh')=1 OR json_extract(o.options,'$.priority')=1) "
            "ORDER BY CASE WHEN json_extract(o.options,'$.sar_ticket') IS NOT NULL THEN 0 "
            "WHEN json_extract(o.options,'$.fresh')=1 OR json_extract(o.options,'$.priority')=1 THEN 1 "
            "ELSE 2 END,r.rowid LIMIT 1", (time.time(), int(background_full))).fetchone()

    def background_used(self, day):
        return self.db.execute("SELECT coalesce(sum(a.reserved_credits),0) FROM attempts a "
            "LEFT JOIN job_options o ON o.id=a.request_id WHERE a.day=? "
            "AND coalesce(json_extract(o.options,'$.fresh'),0)=0 "
            "AND coalesce(json_extract(o.options,'$.priority'),0)=0 "
            "AND json_extract(o.options,'$.sar_ticket') IS NULL", (day,)).fetchone()[0]

    def authorization(self):
        try:
            cfg = json.loads(self.budget_path.read_bytes())
            if cfg["schema_version"] != 2 or cfg["lock_protocol"] != "sibling-v1":
                raise ValueError("protocol")
            if not all(cfg.get(k) is True for k in ("enabled", "legacy_workers_drained", "runtime_migrated")):
                raise ValueError("migration")
            if not cfg["period_start"] <= C.utc()[:10] < cfg["period_end"]:
                raise ValueError("billing period expired")
            if time.time() > cfg["verified_at_epoch"] + 86400:
                raise ValueError("provider usage evidence expired")
            path = Path(cfg["counter_path"])
            if not path.is_absolute() or path.is_symlink() or not path.is_file():
                raise ValueError("counter")
            for name in ("baseline_counter", "remaining_at_baseline", "daily_attempt_cap", "daily_credit_cap"):
                if type(cfg[name]) is not int or cfg[name] < 0:
                    raise ValueError(name)
            if not 0 < cfg["daily_attempt_cap"] <= 2500 or not 0 < cfg["daily_credit_cap"] <= 2500:
                raise ValueError("daily limit")
            if cfg["plan"] != "free" or cfg["pricing_version"] != "helius-2026-12-16":
                raise ValueError("unverified plan/pricing")
            return cfg
        except (OSError, ValueError, KeyError, TypeError):
            raise RetryLater("RPC authorization missing, invalid, expired or migration incomplete") from None

    @contextmanager
    def budget_lock(self, cfg):
        path = Path(cfg["counter_path"])
        with open(path.with_name(path.name + ".lock"), "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if self.authorization() != cfg:
                raise RetryLater("RPC authorization changed")
            yield path

    def reserve(self, job, body):
        if not getattr(self, "_owns_writer", False):
            raise Blocked("network admission requires exclusive collector ownership")
        if time.monotonic() >= self.deadline or self.cycle_attempts >= self.attempt_limit:
            raise RetryLater("bounded cycle network allowance exhausted")
        self.capacity(2 * C.MAX_SOURCE + 131072)
        cfg = self.authorization()
        cost = reserved_cost(body)
        with self.budget_lock(cfg) as path:
            raw = path.read_bytes().strip()
            if not raw.isdigit():
                raise Blocked("malformed canonical credit counter")
            used = int(raw)
            if used < cfg["baseline_counter"]:
                raise Blocked("canonical counter rolled back")
            pending = self.db.execute("SELECT * FROM attempts WHERE counter_after>? ORDER BY counter_before", (used,)).fetchall()
            for intent in pending:
                if intent["status"] != "RESERVED" or intent["started_at"] is not None or intent["counter_before"] != used:
                    raise Blocked("counter rollback is not an interrupted unsent reservation")
                used = intent["counter_after"]
                atomic(path, str(used).encode())
                with self.db:
                    self.db.execute("UPDATE attempts SET status='INTERRUPTED_NOT_SENT' WHERE id=?", (intent["id"],))
            # A committed intent precedes the counter write; recovery never restores allowance.
            maximum = self.db.execute("SELECT max(counter_after) FROM attempts").fetchone()[0]
            if used != (maximum if maximum is not None else cfg["baseline_counter"]):
                raise Blocked("counter changed outside the collector; reconcile before admission")
            if used < cfg["baseline_counter"] or used + cost - cfg["baseline_counter"] > cfg["remaining_at_baseline"]:
                raise RetryLater("verified provider credit allowance exhausted")
            day = C.utc()[:10]
            count, credits = self.db.execute("SELECT count(*),coalesce(sum(reserved_credits),0) "
                                             "FROM attempts WHERE day=?", (day,)).fetchone()
            count += cfg.get("legacy_attempts_by_day", {}).get(day, 0)
            if count >= cfg["daily_attempt_cap"] or credits + cost > cfg["daily_credit_cap"]:
                raise RetryLater("global UTC daily allowance exhausted")
            options = self.options(job["id"])
            if not any(options.get(k) for k in ("sar_ticket", "fresh", "priority")):
                background = self.background_used(day)
                if background + cost > 500:
                    raise RetryLater("background queue credit share exhausted; SAR and recurrence retain priority")
            identity = uuid.uuid4().hex
            with self.db:
                self.db.execute("INSERT INTO attempts(id,request_id,day,reserved_at,reserved_credits,"
                                "counter_before,counter_after,status) VALUES(?,?,?,?,?,?,?,?)",
                                (identity, job["id"], day, C.utc(), cost, used, used + cost, "RESERVED"))
            atomic(path, str(used + cost).encode())
        self.cycle_attempts += 1
        return identity, cfg

    def key(self, cfg):
        keys = [k for k in keys_in_file(cfg["key_file"], False) if fingerprint(k) == cfg["key_fingerprint"]]
        if not keys:
            raise Blocked("authorized existing Helius key unavailable")
        return keys[0]

    def sar_callback(self, action, options, identity, deadline, status=None):
        if not options.get("sar_ticket"):
            return None
        if not re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}", self.config.get("sar_url", "")):
            raise Blocked("SAR callback must use literal IPv4 loopback")
        token = Path(self.config["sar_token_file"]).read_text().strip()
        body = {"action": action, "ticket": options["sar_ticket"], "attempt_id": identity, "status": status}
        http, raw = self.transport(self.config["sar_url"] + "/collector", C.encoded(body),
                                   {"X-SAR-Token": token, "Content-Type": "application/json"}, deadline)
        reply = json.loads(raw)
        if http != 200 or not reply.get("ok"):
            raise Blocked("SAR admission unavailable or expired")
        return reply.get("sar_attempt")

    def store_wire(self, identity, body, http, wire, received):
        wrapper = {**body, "http_status": http, "received_at": received, "attempt_id": identity,
                   "wire_sha256": C.sha(wire), "wire_base64": base64.b64encode(wire).decode()}
        payload = gzip.compress(C.encoded(wrapper), mtime=0)
        self.capacity(len(payload) + 65536)
        raw_dir = self.root / "raw"
        raw_dir.mkdir(exist_ok=True)
        path = raw_dir / (C.sha(payload) + ".json.gz")
        if not path.exists():
            atomic(path, payload)
            path.chmod(0o400)
        with self.db:
            self.db.execute("UPDATE attempts SET received_at=?,http_status=?,raw_object=?,raw_sha256=? WHERE id=?",
                            (received, http, str(path.relative_to(self.root)), C.sha(payload), identity))
        return path, wrapper

    def _source(self, body, job=None):
        prior = self.db.execute("SELECT source FROM receipts WHERE id=?", (job["id"],)).fetchone()
        if prior:
            source = json.loads(prior[0])
            raw = (self.root / source["raw_object"]).read_bytes()
            if C.sha(raw) != source["sha256"]:
                raise Blocked("receipt changed")
            return raw, json.loads(gzip.decompress(raw))["result"], source
        options = self.options(job["id"])
        if not options.get("fresh"):
            try:
                return super()._source(body, job)
            except C.CacheMiss:
                pass
        expires = options.get("expires_at", time.time() + 30)
        deadline = min(self.deadline, time.monotonic() + min(30, expires - time.time()))
        if deadline <= time.monotonic():
            raise Blocked("request admission expired")
        for retry in range(3):
            cfg = self.authorization()
            key = self.key(cfg)
            identity, cfg = self.reserve(job, body)
            sar_attempt = None
            received, estimate, status = None, None, "RESERVED_NOT_SENT"
            try:
                sar_attempt = self.sar_callback("admit", options, identity, deadline)
                with self.db:
                    self.db.execute("UPDATE attempts SET started_at=?,status='ATTEMPTED',sar_attempt=? WHERE id=?",
                                    (C.utc(), sar_attempt, identity))
                request = C.encoded({"jsonrpc": "2.0", "id": identity, **body})
                http, wire = self.transport("https://mainnet.helius-rpc.com/?api-key=" + key, request,
                                            {"Content-Type": "application/json"}, deadline)
                received = C.utc()
                status = "MALFORMED_RESPONSE"
                _, wrapper = self.store_wire(identity, body, http, wire, received)
                reply = json.loads(wire)
                if http == 200 and isinstance(reply, dict) and "result" in reply and reply.get("error") is None:
                    result = reply["result"]
                    estimate = billed_estimate(body, result)
                    status = "OK"
                    wrapper["result"] = result
                    payload = gzip.compress(C.encoded(wrapper), mtime=0)
                    path = self.root / "raw" / (C.sha(payload) + ".json.gz")
                    self.capacity(len(payload) + 65536)
                    atomic(path, payload)
                    path.chmod(0o400)
                    source = {"path": "Helius RPC", "sha256": C.sha(payload), "request_id": job["id"],
                              "raw_object": str(path.relative_to(self.root)), "collected_at": received,
                              "collection_time_status": "observed_response_received", "attempt_id": identity,
                              "key_fingerprint": cfg["key_fingerprint"], "wire_sha256": wrapper["wire_sha256"]}
                    with self.db:
                        self.db.execute("INSERT OR REPLACE INTO receipts VALUES(?,?)", (job["id"], C.encoded(source).decode()))
                    return payload, result, source
                error = reply.get("error") if isinstance(reply, dict) else None
                rpc_code = error.get("code") if isinstance(error, dict) else None
                status = "HTTP_" + str(http) if http != 200 else "RPC_" + str(rpc_code)
                if body["method"] == "getTransactionsForAddress":
                    estimate = 0  # Current provider docs explicitly make failed gTFA responses free.
                if http not in (408, 429, 500, 502, 503, 504) and rpc_code not in (429, -32429, -32005):
                    raise Blocked("permanent provider error: " + status)
            except (TimeoutError, OSError, ValueError, KeyError, TypeError) as error:
                status = "UNCERTAIN_" + type(error).__name__
            finally:
                with self.db:
                    self.db.execute("UPDATE attempts SET status=?,billed_estimate=? WHERE id=?", (status, estimate, identity))
                if sar_attempt:
                    try:
                        self.sar_callback("complete", options, identity, deadline, status)
                    except (Blocked, TimeoutError, OSError, ValueError):
                        with self.db:
                            self.db.execute("INSERT INTO errors(request_id,utc,code) VALUES(?,?,?)",
                                            (job["id"], C.utc(), "SAR completion unconfirmed; its reservation is retained"))
            if retry < 2 and deadline - time.monotonic() > 2 ** retry:
                time.sleep(2 ** retry)
            else:
                break
        raise RetryLater("network response unavailable within deadline; reservations retained")

    def _read_page(self, job, body, result):
        options = self.options(job["id"])
        if result is None and options.get("sar_ticket"):
            return [], [], None  # SAR callers distinguish unavailable raw results from empty history.
        if body["method"] == "getTransaction":
            return super()._read_page(job, body, result)
        if body["method"] not in C.METHODS:
            if result is None:
                raise ValueError("null auxiliary RPC result")
            return [], [], None
        full = body["method"] == "getTransactionsForAddress" and body["params"][-1]["transactionDetails"] == "full"
        if body["method"] == "getTransactionsForAddress":
            if not isinstance(result, dict) or not isinstance(result.get("data"), list) or "paginationToken" not in result:
                raise ValueError("invalid history result")
            txs = result["data"] if full else []
            rows = [rpc._transaction_row(tx) for tx in txs] if full else result["data"]
            cursor = result["paginationToken"]
        else:
            txs, rows = [], result
            cursor = rows[-1]["signature"] if isinstance(rows, list) and rows else None
        if not isinstance(rows, list) or len(rows) > body["params"][-1]["limit"]:
            raise ValueError("invalid page size")
        check = rpc._PageCheck(full=full)
        # _PageCheck's full mode expects ascending rows; reverse only for validation.
        ascending = body["params"][-1].get("sortOrder", "desc") == "asc"
        check.accept(rows if full == ascending else list(reversed(rows)), cursor)
        previous = set()
        parent = job["parent"]
        while parent:
            prior = self.db.execute("SELECT page,parent FROM requests WHERE id=?", (parent,)).fetchone()
            if not prior or not prior["page"]:
                raise ValueError("missing parent page")
            prior_page = json.loads(prior["page"])
            prior_rows = prior_page["rows"]
            if cursor and cursor == prior_page["cursor"]:
                raise ValueError("repeated history cursor")
            if parent == job["parent"] and rows and prior_rows:
                left, right = prior_rows[-1], rows[0]
                if (ascending and right["slot"] < left["slot"]) or (not ascending and right["slot"] > left["slot"]):
                    raise ValueError("history ordering changed across pages")
                if full and left["slot"] == right["slot"]:
                    if (ascending and right["transactionIndex"] <= left["transactionIndex"]) or (
                            not ascending and right["transactionIndex"] >= left["transactionIndex"]):
                        raise ValueError("transaction ordering changed across pages")
            previous.update(x["signature"] for x in prior_rows)
            parent = prior["parent"]
        if previous.intersection(x["signature"] for x in rows):
            raise ValueError("overlapping history pages")
        window = options.get("window")
        crossed = bool(window and rows and all(type(x.get("blockTime")) is int for x in rows)
                       and (max(x["blockTime"] for x in rows) >= window[1] if ascending
                            else min(x["blockTime"] for x in rows) < window[0]))
        next_body = None
        if options.get("follow_pages") and cursor and not crossed:
            next_body = json.loads(json.dumps(body))
            next_body["params"][-1]["paginationToken" if body["method"] == "getTransactionsForAddress" else "before"] = cursor
        return txs, rows, next_body

    def after_page(self, job, rows):
        options = self.options(job["id"])
        if options.get("fetch_transactions"):
            window = options.get("window")
            for row in rows:
                if window and (type(row.get("blockTime")) is not int or not window[0] <= row["blockTime"] < window[1]):
                    continue
                body = {"method": "getTransaction", "params": [row["signature"],
                        {"encoding": "json", "commitment": "finalized", "maxSupportedTransactionVersion": 1}]}
                identity = self._enqueue(body, "observed-signature")
                self.db.execute("INSERT OR IGNORE INTO job_options VALUES(?,?)",
                                (identity, C.encoded({"priority": True}).decode()))

    def run(self, max_jobs, max_seconds, code, max_attempts=6):
        if type(max_attempts) is not int or not 1 <= max_attempts <= 100:
            raise ValueError("invalid cycle attempt limit")
        self.deadline = time.monotonic() + max_seconds
        self.attempt_limit, self.cycle_attempts = max_attempts, 0
        return super().run(max_jobs, max_seconds, code)

    def heartbeat(self, status, run_id):
        atomic(self.root / "heartbeat.json", C.encoded({"schema_version": 2, "run_id": run_id, "utc": C.utc(),
               "status": status, "pid": os.getpid(), "network_attempts": self.cycle_attempts, "mode": "NETWORK"}))

    def snapshot(self, run_id, code):
        attempts = [dict(x) for x in self.db.execute("SELECT * FROM attempts ORDER BY reserved_at,id")]
        opts = [dict(x) for x in self.db.execute("SELECT * FROM job_options ORDER BY id")]
        files = {name: gzip.compress(b"".join(C.encoded(x) + b"\n" for x in values), mtime=0)
                 for name, values in (("attempts.jsonl.gz", attempts), ("job_options.jsonl.gz", opts))}
        extra = {"schema_version": 2, "mode": "NETWORK", "network_attempts": sum(x["started_at"] is not None for x in attempts),
                 "reservation_credits": sum(x["reserved_credits"] for x in attempts),
                 "billed_credit_estimate": sum(x["billed_estimate"] or 0 for x in attempts),
                 "billing_unknown_attempts": sum(x["billed_estimate"] is None for x in attempts),
                 "collection": {"imported_at": C.utc(),
                                "original_collection_time": "per source: observed receipt or unknown legacy time"}}
        pending = self.db.execute("SELECT 1 FROM requests WHERE status<>'DONE' LIMIT 1").fetchone()
        extra["status"] = "PARTIAL" if pending else "BOUNDED_READS_DONE"
        return super().snapshot(run_id, code, files, extra)


if __name__ == "__main__" and sys.argv[1:] == ["--http-child"]:
    http_child()
