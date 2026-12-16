"""launchd-owned collector, bounded runs and durable recurrence; no trading or mail."""
import argparse
import base64
from datetime import datetime
import json
from pathlib import Path
import signal
import time

from . import collector as C, rpc
from .live import LiveCollector, Blocked, RetryLater, atomic


def state(collector, key, default=None):
    row = collector.db.execute("SELECT value FROM service_state WHERE key=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def save_state(collector, key, value):
    with collector.db:
        collector.db.execute("INSERT OR REPLACE INTO service_state VALUES(?,?)", (key, C.encoded(value).decode()))


def refresh_usage(collector):
    cfg = json.loads(collector.budget_path.read_bytes())
    if not all(cfg.get(k) is True for k in ("enabled", "legacy_workers_drained", "runtime_migrated")):
        raise Blocked("migration is not enabled")
    if cfg.get("schema_version") != 2 or cfg.get("plan") != "free":
        raise Blocked("unverified live authorization")
    key = collector.key(cfg)
    status, raw = collector.transport("https://admin-api.helius.xyz/v0/admin/projects/" + cfg["project_id"] + "/usage", None,
                                      {"X-Api-Key": key, "Accept": "application/json"}, time.monotonic() + 10)
    now = C.utc()
    evidence = {"received_at": now, "http_status": status, "wire_sha256": C.sha(raw),
                "wire_base64": base64.b64encode(raw).decode()}
    if status != 200:
        save_state(collector, "provider_refresh_error", evidence)
        raise Blocked("provider usage refresh failed")
    usage = json.loads(raw)
    cycle = usage.get("creditCycle") or (usage.get("subscriptionDetails") or {}).get("billingCycle")
    if (usage["subscriptionDetails"]["plan"] != "free" or cycle != {"start": cfg["period_start"], "end": cfg["period_end"]}
            or type(usage.get("creditsRemaining")) is not int or usage["creditsRemaining"] < 0):
        save_state(collector, "provider_refresh_error", {**evidence, "reason": "plan or billing period changed"})
        raise Blocked("billing period or plan changed; reconcile before renewing authorization")
    # A provider report may lag. Never enlarge this period's allowance on a refresh.
    counter = Path(cfg["counter_path"])
    import fcntl
    with open(counter.with_name(counter.name + ".lock"), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if json.loads(collector.budget_path.read_bytes()) != cfg:
            raise Blocked("authorization changed during refresh")
        used = int(counter.read_bytes())
        if used < cfg["baseline_counter"]:
            raise Blocked("canonical counter rolled back")
        allowance = min(cfg["remaining_at_baseline"] - (used - cfg["baseline_counter"]), usage["creditsRemaining"])
        cfg.update({"baseline_counter": used, "remaining_at_baseline": max(0, allowance), "verified_at_epoch": time.time(),
                    "provider_used_observed": usage["creditsUsed"], "provider_evidence_sha256": evidence["wire_sha256"]})
        atomic(collector.budget_path, C.encoded(cfg))
    evidence["usage"] = usage
    save_state(collector, "provider_usage", evidence)
    save_state(collector, "usage-" + now, evidence)
    return evidence


def trigger(collector, schedule, now=None):
    now = time.time() if now is None else now
    interval = schedule["interval_seconds"]
    if type(interval) is not int or not 300 <= interval <= 86400:
        raise ValueError("recurrence interval must be 300..86400 seconds")
    wallets = schedule["wallets"]
    if not isinstance(wallets, list) or not 1 <= len(wallets) <= 2:
        raise ValueError("one or two existing wallets required")
    previous = state(collector, "schedule", {})
    if now < previous.get("next_at", 0):
        return False
    end = int(now) - 60
    start = max(previous.get("window_end", end - 900), end - 900)
    if start >= end:
        return False
    identity = "scheduled-" + str(int(now))
    jobs = []
    # Queue and schedule checkpoint commit together: a crash cannot lose a trigger.
    with collector.db:
        for wallet in wallets:
            if not isinstance(wallet.get("source"), str) or not wallet.get("available_at"):
                raise ValueError("wallet provenance and availability required")
            body = {"method": "getSignaturesForAddress", "params": [wallet["address"], {"limit": 5, "commitment": "finalized"}]}
            job = collector._enqueue(body, "recurrence", identity)
            options = {"fresh": True, "window": [start, end], "follow_pages": False, "fetch_transactions": True}
            collector.db.execute("INSERT OR IGNORE INTO job_options VALUES(?,?)", (job, C.encoded(options).decode()))
            jobs.append(job)
        doc = {"trigger_id": identity, "triggered_at": C.utc(), "epoch": now, "window": [start, end],
               "window_end": end, "next_at": now + interval, "jobs": jobs,
               "coverage": "one finalized page, at most five signatures; window may be incomplete",
               "uncovered_gap": [previous["window_end"], start] if previous.get("window_end", start) < start else None}
        collector.db.execute("INSERT OR REPLACE INTO service_state VALUES('schedule',?)", (C.encoded(doc).decode(),))
        collector.db.execute("INSERT OR IGNORE INTO service_state VALUES(?,?)", (identity, C.encoded(doc).decode()))
    return True


def serve(config_path=C.CONFIG):
    config = json.loads(config_path.read_bytes())
    collector = LiveCollector(config)
    running = True

    def stop(signum, frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    code = C.code_identity()
    atomic(collector.root / "service-code.json", C.encoded(code))
    try:
        with collector.writer():
            while running:
                now = time.time()
                live_config = json.loads(config_path.read_bytes())
                if not live_config.get("network_enabled") or (collector.root / "STOP").exists():
                    break
                status, error = "IDLE", None
                try:
                    collector.capacity(131072)
                    usage = state(collector, "provider_usage")
                    if usage is None or now - datetime.fromisoformat(usage["received_at"]).timestamp() >= 3600:
                        if now < state(collector, "usage_retry_at", 0):
                            raise RetryLater("provider usage refresh backing off")
                        save_state(collector, "usage_retry_at", now + 300)
                        refresh_usage(collector)
                    grant = collector.authorization()
                    day = C.utc()[:10]
                    attempts, credits = collector.db.execute("SELECT count(*),coalesce(sum(reserved_credits),0) "
                                                            "FROM attempts WHERE day=?", (day,)).fetchone()
                    attempts += grant.get("legacy_attempts_by_day", {}).get(day, 0)
                    if attempts >= grant["daily_attempt_cap"] or credits >= grant["daily_credit_cap"]:
                        raise RetryLater("UTC daily allowance exhausted; next UTC day is checked automatically")
                    if live_config.get("schedule"):
                        trigger(collector, live_config["schedule"], now)
                    due = collector.db.execute("SELECT 1 FROM requests WHERE status IN "
                                               "('QUEUED','RUNNING','WAITING_NETWORK','WAITING_CACHE') "
                                               "AND next_at<=? LIMIT 1", (now,)).fetchone()
                    if due:
                        snapshot = collector.run(12, 30, code, max_attempts=6)
                        manifest = C.verify_snapshot(snapshot, collector.root)
                        save_state(collector, "last_run", {"snapshot": str(snapshot),
                                   "manifest_sha256": C.sha((snapshot / "manifest.json").read_bytes()),
                                   "run_id": manifest["run_id"], "finished_at": C.utc()})
                except (Blocked, RetryLater, OSError, ValueError, C.storage.StorageError) as exc:
                    status, error = "BLOCKED", type(exc).__name__ + ": " + rpc.redact(str(exc))[:250]
                doc = {"schema_version": 2, **code, "pid": __import__("os").getpid(), "status": status, "error": error,
                       "heartbeat_at": C.utc(), "last_run": state(collector, "last_run"),
                       "schedule": state(collector, "schedule"), "provider_usage": state(collector, "provider_usage")}
                budget = json.loads(collector.budget_path.read_bytes())
                doc["budget"] = {"canonical_reservations": int(Path(budget["counter_path"]).read_bytes()),
                                 "counter_units": "historical total plus conservative reserved credits",
                                 "period_start": budget["period_start"], "period_end": budget["period_end"],
                                 "daily_attempt_cap": budget["daily_attempt_cap"], "daily_credit_cap": budget["daily_credit_cap"]}
                atomic(collector.root / "service.json", C.encoded(doc))
                if status == "BLOCKED":
                    time.sleep(10)
                else:
                    time.sleep(1)
            atomic(collector.root / "service.json",
                   C.encoded({"schema_version": 2, "status": "STOPPED", "heartbeat_at": C.utc(), **code}))
    finally:
        collector.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=C.CONFIG)
    args = parser.parse_args()
    serve(args.config)


if __name__ == "__main__":
    main()
