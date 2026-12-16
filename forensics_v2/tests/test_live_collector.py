"""Temporary state and local/simulated HTTP only. No provider keys or live orders."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import gzip
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import multiprocessing
import os
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from forensics_v2 import collector as C, live as L, collector_service as S, sar_bridge as B
from forensics_v2.keys import fingerprint
from forensics_v2.tests.test_collector import request, transaction, CODE, ADDRESS

KEY = "-".join(["a" * 8, "b" * 4, "c" * 4, "d" * 4, "e" * 12])


def make(tmp_path, transport=None):
    root = tmp_path / "state"
    counter = tmp_path / "credits"
    counter.write_text("41")
    key_file = tmp_path / "fixture.env"
    key_file.write_text("HELIUS_KEY=" + KEY)
    now = datetime.now(timezone.utc)
    grant = {"schema_version": 2, "lock_protocol": "sibling-v1", "enabled": True,
             "legacy_workers_drained": True, "runtime_migrated": True, "counter_path": str(counter),
             "baseline_counter": 41, "remaining_at_baseline": 1000, "daily_attempt_cap": 20, "daily_credit_cap": 100,
             "period_start": (now - timedelta(days=1)).date().isoformat(),
             "period_end": (now + timedelta(days=3)).date().isoformat(),
             "verified_at_epoch": time.time(), "plan": "free", "pricing_version": "helius-2026-12-16",
             "key_file": str(key_file), "key_fingerprint": fingerprint(KEY), "project_id": "fixture-project"}
    budget = tmp_path / "budget.json"
    budget.write_bytes(C.encoded(grant))
    config = {"state_root": str(root), "read_caches": [], "network_enabled": True}
    kwargs = {} if transport is None else {"transport": transport}
    return L.LiveCollector(config, budget, **kwargs)


def ok(body=None):
    return 200, C.encoded({"result": transaction() if body is None else body})


def change(obj, **values):
    data = json.loads(obj.budget_path.read_bytes())
    data.update(values)
    obj.budget_path.write_bytes(C.encoded(data))


def rows(obj):
    return [dict(row) for row in obj.db.execute("SELECT * FROM attempts ORDER BY rowid")]


def test_network_chain_and_restart_receipt_reuses_reservation(tmp_path, monkeypatch):
    calls = []
    obj = make(tmp_path, lambda *args: calls.append(args) or ok())
    identity = obj.submit(request(), "test")
    monkeypatch.setattr(obj, "after_page", lambda *a: (_ for _ in ()).throw(RuntimeError("interrupted page")))
    with pytest.raises(RuntimeError):
        obj.run(1, 5, CODE)
    assert obj.db.execute("SELECT status FROM requests WHERE id=?", (identity,)).fetchone()[0] == "RUNNING"
    obj.close()
    obj = L.LiveCollector({"state_root": str(tmp_path / "state"), "read_caches": []}, tmp_path / "budget.json",
                          transport=lambda *a: pytest.fail("receipt must survive restart"))
    snapshot = obj.run(1, 5, CODE)
    manifest = C.verify_snapshot(snapshot, obj.root)
    assert manifest["network_attempts"] == 1 and manifest["reservation_credits"] == 1
    assert len(calls) == 1 and (tmp_path / "credits").read_text() == "42"
    observation = json.loads(gzip.decompress((snapshot / "observations.jsonl.gz").read_bytes()))
    assert observation["observation_mode"] == "network" and observation["available_at"] == rows(obj)[0]["received_at"]
    assert not manifest["coverage"]["history_complete"]
    obj.close()


def test_retries_charge_each_attempt_without_refunding(tmp_path):
    replies = iter([(429, b'{"error":{"code":429}}'), ok()])
    obj = make(tmp_path, lambda *a: next(replies))
    obj.submit(request(), "test")
    obj.run(1, 5, CODE)
    assert [r["status"] for r in rows(obj)] == ["HTTP_429", "OK"]
    assert [r["billed_estimate"] for r in rows(obj)] == [None, 1]
    assert (tmp_path / "credits").read_text() == "43"
    obj.close()


@pytest.mark.parametrize("config", [{"enabled": False}, {"runtime_migrated": False}, {"schema_version": 1},
                                   {"verified_at_epoch": 0}, {"period_end": "2000-01-01"},
                                   {"daily_credit_cap": -1}, {"plan": "unknown"}])
def test_invalid_or_expired_authorization_never_issues_rpc(tmp_path, config):
    obj = make(tmp_path, lambda *a: pytest.fail("unauthorized network"))
    change(obj, **config)
    obj.submit(request(), "test")
    obj.run(1, 1, CODE)
    assert not rows(obj) and (tmp_path / "credits").read_text() == "41"
    obj.close()


def test_quota_and_utc_rollover_do_not_reset_canonical_total(tmp_path, monkeypatch):
    obj = make(tmp_path, lambda *a: ok())
    change(obj, daily_attempt_cap=1)
    obj.submit(request(), "test", scope="one")
    obj.submit(request(), "test", scope="two")
    obj.run(2, 5, CODE)
    assert len(rows(obj)) == 1 and (tmp_path / "credits").read_text() == "42"
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    monkeypatch.setattr(C, "utc", lambda: tomorrow)
    with obj.db:
        obj.db.execute("UPDATE requests SET next_at=0 WHERE status='WAITING_NETWORK'")
    obj.run(1, 5, CODE)
    assert len(rows(obj)) == 2 and (tmp_path / "credits").read_text() == "43"
    assert len({x["day"] for x in rows(obj)}) == 2
    obj.close()


def test_provider_credit_ceiling_not_recreated_by_new_instance(tmp_path):
    obj = make(tmp_path, lambda *a: ok())
    change(obj, remaining_at_baseline=1)
    obj.submit(request(), "test", scope="one")
    obj.submit(request(), "test", scope="two")
    obj.run(2, 5, CODE)
    obj.close()
    obj = L.LiveCollector({"state_root": str(tmp_path / "state"), "read_caches": []}, tmp_path / "budget.json",
                          lambda *a: pytest.fail("quota must persist"))
    with obj.db:
        obj.db.execute("UPDATE requests SET next_at=0")
    obj.run(2, 5, CODE)
    assert len(rows(obj)) == 1 and (tmp_path / "credits").read_text() == "42"
    obj.close()


def test_interrupted_counter_write_retains_intent_and_consumes_allowance(tmp_path, monkeypatch):
    obj = make(tmp_path, lambda *a: ok())
    obj.submit(request(), "test")
    write = L.atomic

    def fail_counter(path, data):
        if Path(path).name == "credits":
            raise OSError("simulated disk failure")
        return write(path, data)

    monkeypatch.setattr(L, "atomic", fail_counter)
    obj.run(1, 5, CODE)
    assert rows(obj)[0]["status"] == "RESERVED" and (tmp_path / "credits").read_text() == "41"
    monkeypatch.setattr(L, "atomic", write)
    with obj.db:
        obj.db.execute("UPDATE requests SET status='QUEUED',next_at=0")
    obj.run(1, 5, CODE)
    assert [r["status"] for r in rows(obj)] == ["INTERRUPTED_NOT_SENT", "OK"]
    assert (tmp_path / "credits").read_text() == "43"
    obj.close()


def test_second_worker_and_unowned_transport_are_refused(tmp_path):
    obj = make(tmp_path)
    other = L.LiveCollector(obj.config, obj.budget_path)
    with obj.writer():
        with pytest.raises(RuntimeError, match="another collector"):
            with other.writer():
                pass
    with pytest.raises(L.Blocked, match="ownership"):
        obj.reserve({"id": "x"}, request())
    obj.close()
    other.close()


def test_queue_concurrent_submissions_have_one_identity(tmp_path):
    obj = make(tmp_path)
    config, budget = obj.config, obj.budget_path
    obj.close()

    def submit(i):
        client = L.LiveCollector(config, budget)
        try:
            return client.submit(request(), "consumer" + str(i))
        finally:
            client.close()

    with ThreadPoolExecutor(max_workers=4) as pool:
        ids = list(pool.map(submit, range(16)))
    assert len(set(ids)) == 1


def test_low_disk_refuses_reservation(tmp_path, monkeypatch):
    obj = make(tmp_path, lambda *a: pytest.fail("no network on low disk"))
    obj.submit(request(), "test")
    monkeypatch.setattr(C.shutil, "disk_usage", lambda p: SimpleNamespace(free=0))
    with pytest.raises(C.storage.StorageError):
        obj.run(1, 5, CODE)
    assert not rows(obj)
    obj.close()


def test_effective_deadline_kills_a_stalled_http_child():
    class Slow(BaseHTTPRequestHandler):
        def do_GET(self):
            time.sleep(2)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Slow)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    start = time.monotonic()
    try:
        with pytest.raises((TimeoutError, OSError)):
            L.bounded_http("http://127.0.0.1:" + str(server.server_port), None, {}, start + 0.3)
        assert time.monotonic() - start < 1.5
    finally:
        server.shutdown()
        server.server_close()


def http_worker(config, url):
    obj = L.LiveCollector(config)
    with obj.writer():
        obj.transport(url, None, {}, time.monotonic() + 1)


def test_parent_death_keeps_worker_lock_until_http_child_exits(tmp_path):
    entered = threading.Event()

    class Slow(BaseHTTPRequestHandler):
        def do_GET(self):
            entered.set()
            time.sleep(2)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Slow)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    obj = make(tmp_path)
    child = multiprocessing.get_context("spawn").Process(
        target=http_worker, args=(obj.config, "http://127.0.0.1:" + str(server.server_port)))
    try:
        child.start()
        assert entered.wait(5)
        child.kill()
        child.join(3)
        with pytest.raises(RuntimeError, match="another collector"):
            with obj.writer():
                pass
        time.sleep(1.1)
        with obj.writer():
            pass
    finally:
        if child.is_alive():
            child.kill()
            child.join()
        obj.close()
        server.shutdown()
        server.server_close()


def test_page_and_child_queue_are_one_transaction(tmp_path, monkeypatch):
    signature = request()["params"][0]
    reply = [{"signature": signature, "slot": 10, "blockTime": 100, "err": None}]
    obj = make(tmp_path, lambda *a: ok(reply))
    body = {"method": "getSignaturesForAddress", "params": [ADDRESS, {"limit": 5, "commitment": "finalized"}]}
    obj.submit(body, "test", {"fresh": True, "window": [1, 200], "fetch_transactions": True})
    original = obj._enqueue

    def fail(*a, **k):
        raise RuntimeError("crash before children")

    monkeypatch.setattr(obj, "_enqueue", fail)
    with pytest.raises(RuntimeError):
        obj.run(1, 5, CODE)
    assert obj.db.execute("SELECT count(*) FROM sources").fetchone()[0] == 0
    monkeypatch.setattr(obj, "_enqueue", original)
    obj.run(1, 5, CODE)
    assert obj.db.execute("SELECT count(*) FROM requests").fetchone()[0] == 2
    assert len(rows(obj)) == 1
    obj.close()


def test_schedule_restart_and_two_distinct_triggers(tmp_path):
    obj = make(tmp_path)
    schedule = {"interval_seconds": 300, "wallets": [{"address": ADDRESS, "source": "fixture", "available_at": C.utc()}]}
    assert S.trigger(obj, schedule, 10000)
    assert not S.trigger(obj, schedule, 10001)
    obj.close()
    obj = L.LiveCollector({"state_root": str(tmp_path / "state"), "read_caches": []}, tmp_path / "budget.json")
    assert S.trigger(obj, schedule, 10300)
    assert S.state(obj, "schedule")["next_at"] == 10600
    assert obj.db.execute("SELECT count(*) FROM requests").fetchone()[0] == 2
    obj.close()


def test_sar_admission_idempotency_expiry_and_budget_error(monkeypatch):
    calls = []
    rpc = SimpleNamespace(reserve=lambda *a: calls.append(a) or "sar1", _complete=lambda *a: calls.append(a),
                          BudgetExceeded=RuntimeError, RpcFatal=ValueError,
                          db=SimpleNamespace(set_counter=lambda *a: None))
    monkeypatch.setitem(sys.modules, "sar", SimpleNamespace(rpc=rpc))
    ticket = {"ctx": object(), "expires_at": time.time() + 10, "method": "getTransaction", "digest": "x", "attempts": {}}
    monkeypatch.setitem(B._TICKETS, "ticket", ticket)
    payload = {"ticket": "ticket", "attempt_id": "a" * 32, "action": "admit"}
    assert B.handle(payload)["ok"] and B.handle(payload)["ok"] and len(calls) == 1
    assert B.handle({**payload, "action": "complete", "status": "OK"})["ok"]
    ticket["expires_at"] = 0
    assert not B.handle(payload)["ok"]


def test_pricing_reserves_upper_bound_and_tracks_actual_rows():
    body = request("getTransactionsForAddress")
    body["params"][-1]["limit"] = 1000
    assert L.reserved_cost(body) == 100
    assert L.billed_estimate(body, {"data": [1] * 250}) == 30
    assert L.billed_estimate(body, {"data": []}) == 10


def test_ascending_signature_window_and_callback_boundary(tmp_path):
    obj = make(tmp_path)
    body = request("getTransactionsForAddress")
    body["params"][-1].update({"transactionDetails": "signatures", "sortOrder": "asc"})
    identity = obj.submit(body, "test", {"window": [100, 200], "follow_pages": True})
    job = obj.db.execute("SELECT * FROM requests WHERE id=?", (identity,)).fetchone()
    result = {"data": [{"signature": "a", "slot": 1, "blockTime": 50},
                       {"signature": "b", "slot": 2, "blockTime": 150}], "paginationToken": "next"}
    assert obj._read_page(job, body, result)[2] is not None
    result["data"][-1]["blockTime"] = 200
    assert obj._read_page(job, body, result)[2] is None
    obj.config["sar_url"] = "https://example.test"
    with pytest.raises(L.Blocked, match="loopback"):
        obj.sar_callback("admit", {"sar_ticket": "x"}, "a" * 32, time.monotonic() + 1)
    obj.close()


def test_sar_unavailable_transaction_preserves_raw_none(tmp_path):
    obj = make(tmp_path)
    identity = obj.submit(request(), "sar", {"sar_ticket": "fixture"})
    job = obj.db.execute("SELECT * FROM requests WHERE id=?", (identity,)).fetchone()
    assert obj._read_page(job, request(), None) == ([], [], None)
    obj.close()


def test_fresh_priority_and_background_share_preserve_global_counter(tmp_path):
    obj = make(tmp_path)
    change(obj, daily_credit_cap=2500)
    legacy = obj.submit(request(), "old-queue")
    fresh = obj.submit(request(), "recurrence", {"fresh": True}, scope="fresh")
    assert obj.next_job()["id"] == fresh
    body = request("getTransactionsForAddress")
    body["params"][-1]["limit"] = 1000
    obj.deadline, obj.attempt_limit = time.monotonic() + 5, 10
    with obj.writer():
        for _ in range(5):
            obj.reserve({"id": legacy}, body)
        with pytest.raises(L.RetryLater, match="background"):
            obj.reserve({"id": legacy}, body)
        obj.reserve({"id": fresh}, request())
    assert (tmp_path / "credits").read_text() == "542"
    obj.close()


def crash_transport(*args):
    os._exit(7)


def killed_worker(config, budget):
    obj = L.LiveCollector(config, budget, crash_transport)
    obj.run(1, 5, CODE)


def test_actual_worker_death_keeps_unknown_attempt_and_reclaims_job(tmp_path):
    obj = make(tmp_path)
    obj.submit(request(), "test")
    config, budget = obj.config, obj.budget_path
    obj.close()
    process = multiprocessing.get_context("spawn").Process(target=killed_worker, args=(config, budget))
    process.start()
    process.join(10)
    if process.is_alive():
        process.kill()
        process.join()
        pytest.fail("crash fixture did not terminate")
    assert process.exitcode == 7
    obj = L.LiveCollector(config, budget, lambda *a: ok())
    snapshot = obj.run(1, 5, CODE)
    manifest = C.verify_snapshot(snapshot, obj.root)
    assert [r["status"] for r in rows(obj)] == ["ATTEMPTED", "OK"]
    assert manifest["reservation_credits"] == 2 and manifest["billing_unknown_attempts"] == 1
    assert (tmp_path / "credits").read_text() == "43"
    obj.close()


def test_sar_call_queue_admission_receipt_and_original_cache_interface(tmp_path, monkeypatch):
    ctx = SimpleNamespace(deadline=time.time() + 8, budget=3, net=0, cached=0, lane=None)
    cached = []

    def reserve(ctx, method, digest):
        ctx.net += 1
        return "sar-attempt"

    rpc = SimpleNamespace(reserve=reserve, _complete=lambda *a: None, BudgetExceeded=RuntimeError,
                          RpcFatal=ValueError, _write_cache=lambda *a: cached.append(a),
                          db=SimpleNamespace(set_counter=lambda *a: None))
    monkeypatch.setitem(sys.modules, "sar", SimpleNamespace(rpc=rpc))

    def transport(url, data, headers, deadline):
        if url.endswith("/collector"):
            return 200, C.encoded(B.handle(json.loads(data)))
        return ok({"value": {"lamports": 5}})

    obj = make(tmp_path, transport)
    token_file = tmp_path / "token"
    token_file.write_text("local-fixture")
    obj.config.update({"sar_url": "http://127.0.0.1:8797", "sar_token_file": str(token_file)})
    config_path = tmp_path / "collector.json"
    config_path.write_bytes(C.encoded(obj.config))
    monkeypatch.setattr(C, "CONFIG", config_path)
    original = [ADDRESS, {"encoding": "base64"}]
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(B.request, ctx, "getAccountInfo", original, "digest")
        timeout = time.monotonic() + 3
        while obj.db.execute("SELECT count(*) FROM requests").fetchone()[0] == 0 and time.monotonic() < timeout:
            time.sleep(0.01)
        snapshot = obj.run(1, 5, CODE)
        assert future.result(timeout=3) == {"value": {"lamports": 5}}
    assert ctx.net == 1 and cached[0][1] == original
    assert rows(obj)[0]["sar_attempt"] == "sar-attempt"
    assert C.verify_snapshot(snapshot, obj.root)["network_attempts"] == 1
    obj.close()


def test_refresh_never_increases_period_allowance_and_rejects_new_period(tmp_path):
    obj = make(tmp_path)
    grant = json.loads(obj.budget_path.read_bytes())
    usage = {"creditCycle": {"start": grant["period_start"], "end": grant["period_end"]},
             "subscriptionDetails": {"plan": "free"}, "creditsRemaining": 999999, "creditsUsed": 1}
    obj.transport = lambda *a: (200, C.encoded(usage))
    S.refresh_usage(obj)
    assert json.loads(obj.budget_path.read_bytes())["remaining_at_baseline"] == 1000
    usage["creditCycle"]["end"] = "2099-01-01"
    with pytest.raises(L.Blocked, match="period"):
        S.refresh_usage(obj)
    assert json.loads(obj.budget_path.read_bytes())["remaining_at_baseline"] == 1000
    obj.close()
