"""SAR submits to the shared queue; its server admits each attempt on its own DB thread.

Tickets expire with the caller. A restarted SAR never silently revives an old
permission. The collector owns network transport; this module has no RPC client.
"""
import gzip
import json
import threading
import time
import uuid

from . import collector as C
from .live import LiveCollector

_LOCK = threading.RLock()
_TICKETS = {}


def handle(payload):
    from sar import rpc
    with _LOCK:
        if payload.get("action") == "status":
            return {"ok": True, "schema_version": 2, "code_sha": C.code_identity()["code_sha"], "pending": len(_TICKETS)}
        ticket = _TICKETS.get(payload.get("ticket"))
        if ticket is None or time.time() >= ticket["expires_at"]:
            return {"ok": False, "error": "admission expired"}
        identity = payload.get("attempt_id")
        if not isinstance(identity, str) or len(identity) != 32:
            return {"ok": False, "error": "invalid attempt identity"}
        if payload.get("action") == "admit":
            if "error" in ticket:
                return {"ok": False, "error": "SAR caller admission already refused"}
            if identity not in ticket["attempts"]:
                try:
                    attempt = rpc.reserve(ticket["ctx"], ticket["method"], ticket["digest"])
                except (rpc.BudgetExceeded, rpc.RpcFatal) as error:
                    ticket["error"] = error
                    return {"ok": False, "error": "SAR budget or resource guard refused admission"}
                ticket["attempts"][identity] = (attempt, time.monotonic())
            return {"ok": True, "sar_attempt": ticket["attempts"][identity][0]}
        if payload.get("action") == "complete" and identity in ticket["attempts"]:
            attempt, started = ticket["attempts"][identity]
            status = payload.get("status")
            if not isinstance(status, str) or len(status) > 80:
                return {"ok": False, "error": "invalid completion status"}
            if identity not in ticket.setdefault("completed", set()):
                rpc._complete(attempt, "collector:" + status, started)
                ticket["completed"].add(identity)
                if status == "OK":
                    rpc.db.set_counter("rpc_consecutive_errors", 0)
                else:
                    failures = rpc.db.incr("rpc_consecutive_errors")
                    if status in ("HTTP_429", "RPC_429", "RPC_-32429"):
                        ticket["ctx"].n429 += 1
                    if failures >= int(rpc.CFG["rpc"]["max_consecutive_errors"]):
                        rpc.guards.pause("collector consecutive RPC errors", "RPC_ERRORS")
                    if ticket["ctx"].n429 >= int(rpc.CFG["rpc"]["max_429_per_mission"]):
                        ticket["error"] = rpc.RpcFatal("too many 429 responses")
            return {"ok": True, "sar_attempt": attempt}
        return {"ok": False, "error": "unknown admission"}


def request(ctx, method, params, digest):
    from sar import rpc
    # Fast rejection preserves SAR's caller-facing errors; admission rechecks atomically.
    if ctx.deadline and time.time() >= ctx.deadline:
        raise rpc.BudgetExceeded("time budget of the step exhausted")
    if ctx.lane and rpc.lane_day_used(ctx.lane) >= rpc.lane_cap() and rpc._other_lanes_active(ctx.lane):
        raise rpc.BudgetExceeded("lane fair share of shared daily RPC cap reached")
    config = json.loads(C.CONFIG.read_bytes())
    if config.get("network_enabled") is not True:
        raise rpc.BudgetExceeded("shared collector network disabled")
    original_params = params
    params = json.loads(json.dumps(params))
    if not params or not isinstance(params[-1], dict):
        params.append({})
    opts = params[-1]
    opts.setdefault("commitment", "finalized")
    if method in {"getBlock", "getTransaction", "getTransactionsForAddress"}:
        opts.setdefault("encoding", "json")
        opts.setdefault("maxSupportedTransactionVersion", 1)
    if method in {"getTransactionsForAddress", "getSignaturesForAddress"}:
        opts.setdefault("limit", 100)
    if method == "getTransactionsForAddress":
        opts.setdefault("sortOrder", "desc")
        opts.setdefault("transactionDetails", "signatures")
    expires = min(ctx.deadline or time.time() + 90, time.time() + 90)
    token = uuid.uuid4().hex
    collector = LiveCollector(config)
    with _LOCK:
        _TICKETS[token] = {"ctx": ctx, "expires_at": expires, "method": method, "digest": digest, "attempts": {}}
    try:
        # SAR already checked its legacy cache. This ticket owns only this caller's admission.
        identity = collector.submit({"method": method, "params": params}, "sar",
                                    {"sar_ticket": token, "expires_at": expires}, scope=token)
        while time.time() < expires:
            if "error" in _TICKETS[token]:
                raise _TICKETS[token]["error"]
            row = collector.db.execute("SELECT status,error FROM requests WHERE id=?", (identity,)).fetchone()
            if row["status"] == "DONE":
                source_row = collector.db.execute("SELECT record FROM sources WHERE request_id=?", (identity,)).fetchone()
                source = json.loads(source_row[0])
                raw = (collector.root / source["raw_object"]).read_bytes()
                if C.sha(raw) != source["sha256"]:
                    raise rpc.RpcFatal("collector receipt hash mismatch")
                value = json.loads(gzip.decompress(raw))["result"]
                rpc._write_cache(method, original_params, value)
                if not _TICKETS[token]["attempts"]:
                    ctx.cached += 1
                return value
            if row["status"] == "ERROR":
                raise rpc.RpcFatal("collector request failed: " + str(row["error"]))
            time.sleep(min(0.1, max(0, expires - time.time())))
        raise rpc.BudgetExceeded("shared collector deadline expired; queue evidence retained")
    finally:
        with _LOCK:
            _TICKETS.pop(token, None)
        collector.close()
