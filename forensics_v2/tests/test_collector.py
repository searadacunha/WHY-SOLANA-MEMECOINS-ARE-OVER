"""Synthetic cache replay, interruption and trust-boundary checks; never use live RPC."""
import copy
import gzip
import json
import multiprocessing
import os
from pathlib import Path
import shutil
import time

import pytest

from forensics_v2 import collector as C, rpc as R

SIGNATURE = "2" * 88
ADDRESS = "3" * 44
CODE = {"code_sha": "0" * 40, "code_dirty": False}


def transaction(sig=SIGNATURE, slot=10):
    return {"slot": slot, "blockTime": 100, "transactionIndex": 0, "version": "legacy",
            "transaction": {"signatures": [sig], "message": {"accountKeys": [ADDRESS],
              "header": {"numRequiredSignatures": 1}, "instructions": []}},
            "meta": {"err": None, "fee": 5, "preBalances": [100], "postBalances": [95],
                     "preTokenBalances": [], "postTokenBalances": [], "innerInstructions": []}}


def request(method="getTransaction", subject=SIGNATURE):
    opts = {"encoding": "json", "commitment": "finalized", "maxSupportedTransactionVersion": 1}
    if method == "getTransactionsForAddress":
        opts.update({"sortOrder": "asc", "transactionDetails": "full", "limit": 100,
                     "filters": {"blockTime": {"gte": 1, "lt": 200}}})
        subject = ADDRESS
    return {"method": method, "params": [subject, opts]}


def cache(path, body, result):
    path.mkdir(exist_ok=True)
    target = path / (C.cache_key(body["method"], body["params"]) + ".json.gz")
    target.write_bytes(gzip.compress(C.encoded({**body, "result": result}), mtime=0))
    return target


@pytest.fixture
def collector(tmp_path):
    state, caches = tmp_path / "state", tmp_path / "cache"
    obj = C.Collector({"state_root": str(state), "read_caches": [str(caches)]})
    yield obj
    obj.close()


def read_snapshot(path, name):
    with gzip.open(path / name, "rt") as stream:
        return [json.loads(line) for line in stream]


def test_cache_replay_deduplicates_consumers_and_preserves_availability(collector):
    body = request()
    source = cache(collector.caches[0], body, transaction())
    before = source.read_bytes()
    first = collector.enqueue(body, "trades")
    assert collector.enqueue(body, "groups") == first
    snapshot = collector.run(1, 10, CODE)
    manifest = C.verify_snapshot(snapshot, collector.root)
    assert manifest["coverage"]["transactions"] == 1
    assert not manifest["coverage"]["history_complete"] and manifest["network_attempts"] == 0
    records = read_snapshot(snapshot, "observations.jsonl.gz")
    assert records[0]["normalized"]["fee_lamports"] == 5
    assert len(read_snapshot(snapshot, "consumers.jsonl.gz")) == 2
    replay = collector.run(1, 10, CODE)
    assert read_snapshot(replay, "observations.jsonl.gz") == records
    assert source.read_bytes() == before


def test_missing_cache_is_pending_not_zero_history(collector):
    collector.enqueue(request(), "signals")
    snapshot = collector.run(1, 10, CODE)
    manifest = C.verify_snapshot(snapshot, collector.root)
    assert manifest["status"] == "PARTIAL"
    assert read_snapshot(snapshot, "requests.jsonl.gz")[0]["status"] == "WAITING_CACHE"
    assert not manifest["coverage"]["history_complete"]


def test_page_checkpoint_and_cross_page_overlap_survive_restart(collector):
    body = request("getTransactionsForAddress")
    cache(collector.caches[0], body, {"data": [transaction()], "paginationToken": "10:0"})
    collector.enqueue(body, "funding")
    first = collector.run(1, 10, CODE)
    assert len(read_snapshot(first, "requests.jsonl.gz")) == 2
    child = copy.deepcopy(body)
    child["params"][1]["paginationToken"] = "10:0"
    cache(collector.caches[0], child, {"data": [transaction()], "paginationToken": None})
    collector.close()
    collector.db = C.Collector(collector.config).db
    snapshot = collector.run(1, 10, CODE)
    rows = read_snapshot(snapshot, "requests.jsonl.gz")
    assert sorted(row["status"] for row in rows) == ["DONE", "ERROR"]
    assert len(read_snapshot(snapshot, "observations.jsonl.gz")) == 1


def test_interrupted_job_restarts_without_duplicate_transaction(collector, monkeypatch):
    body = request()
    cache(collector.caches[0], body, transaction())
    collector.enqueue(body, "groups")
    original = collector.process

    def interrupt(job):
        raise KeyboardInterrupt

    monkeypatch.setattr(collector, "process", interrupt)
    with pytest.raises(KeyboardInterrupt):
        collector.run(1, 10, CODE)
    assert collector.db.execute("SELECT status FROM requests").fetchone()[0] == "RUNNING"
    monkeypatch.setattr(collector, "process", original)
    snapshot = collector.run(1, 10, CODE)
    assert len(read_snapshot(snapshot, "observations.jsonl.gz")) == 1
    assert collector.db.execute("SELECT attempts FROM requests").fetchone()[0] == 2


def test_commit_failure_rolls_back_page_and_can_resume(collector, monkeypatch):
    body = request("getTransactionsForAddress")
    cache(collector.caches[0], body, {"data": [transaction()], "paginationToken": "10:0"})
    collector.enqueue(body, "trades")
    original = collector._enqueue

    def fail(*args, **kwargs):
        raise RuntimeError("crash before checkpoint")

    monkeypatch.setattr(collector, "_enqueue", fail)
    with pytest.raises(RuntimeError, match="crash"):
        collector.run(1, 10, CODE)
    assert collector.db.execute("SELECT count(*) FROM observations").fetchone()[0] == 0
    monkeypatch.setattr(collector, "_enqueue", original)
    collector.run(1, 10, CODE)
    assert collector.db.execute("SELECT count(*) FROM observations").fetchone()[0] == 1


def test_corrupt_identity_is_error_without_changing_original(collector):
    body = request()
    source = cache(collector.caches[0], body, transaction("4" * 88))
    before = source.read_bytes()
    collector.enqueue(body, "trades")
    snapshot = collector.run(1, 10, CODE)
    assert read_snapshot(snapshot, "requests.jsonl.gz")[0]["status"] == "ERROR"
    assert not read_snapshot(snapshot, "observations.jsonl.gz")
    assert source.read_bytes() == before


def test_conflicting_body_is_preserved_and_flagged(collector):
    body = request()
    cache(collector.caches[0], body, transaction())
    collector.enqueue(body, "trades")
    collector.run(1, 10, CODE)
    other = request("getTransactionsForAddress")
    cache(collector.caches[0], other, {"data": [transaction(slot=11)], "paginationToken": None})
    collector.enqueue(other, "groups")
    snapshot = collector.run(1, 10, CODE)
    records = read_snapshot(snapshot, "observations.jsonl.gz")
    assert len(records) == 2 and all(r["status"] == "CONTRADICTORY_BODIES" for r in records)
    assert C.verify_snapshot(snapshot, collector.root)["coverage"]["contradictory_signatures"] == 1


@pytest.mark.parametrize("mutation", ["unknown_version", "missing_meta", "failed_tx"])
def test_schema_and_failed_execution_stay_visible(collector, mutation):
    raw = transaction()
    if mutation == "unknown_version":
        raw["version"] = 99
    elif mutation == "missing_meta":
        raw["meta"] = None
    else:
        raw["meta"]["err"] = {"InstructionError": [0, "Custom"]}
    body = request()
    cache(collector.caches[0], body, raw)
    collector.enqueue(body, "trades")
    snapshot = collector.run(1, 10, CODE)
    row = read_snapshot(snapshot, "observations.jsonl.gz")[0]
    if mutation == "failed_tx":
        assert row["normalized"]["execution_error"] == raw["meta"]["err"]
    else:
        assert row["status"] == "RAW_ONLY_SCHEMA_UNSUPPORTED"
    assert C.verify_snapshot(snapshot, collector.root)["coverage"]["transactions"] == 1


def test_disk_floor_and_quota_stop_without_consuming_request(collector, monkeypatch):
    collector.enqueue(request(), "trades")
    monkeypatch.setattr(C.shutil, "disk_usage", lambda p: shutil._ntuple_diskusage(20, 19, 1))
    with pytest.raises(C.storage.StorageError, match="floor"):
        collector.run(1, 10, CODE)
    assert collector.db.execute("SELECT attempts FROM requests").fetchone()[0] == 0
    monkeypatch.undo()
    collector.quota = 1
    with pytest.raises(C.storage.StorageError, match="quota"):
        collector.run(1, 10, CODE)


def _lock_probe(config, queue):
    obj = C.Collector(config)
    try:
        with obj.writer():
            queue.put("acquired")
    except RuntimeError:
        queue.put("blocked")
    finally:
        obj.close()


def test_only_one_collector_process(collector):
    ctx = multiprocessing.get_context("spawn")
    queue = ctx.Queue()
    with collector.writer():
        process = ctx.Process(target=_lock_probe, args=(collector.config, queue))
        process.start()
        assert queue.get(timeout=10) == "blocked"
        process.join(timeout=10)
        assert process.exitcode == 0


def test_snapshot_detects_tampering(collector):
    body = request()
    cache(collector.caches[0], body, transaction())
    collector.enqueue(body, "trades")
    snapshot = collector.run(1, 10, CODE)
    path = snapshot / "observations.jsonl.gz"
    path.chmod(0o600)
    path.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="hash"):
        C.verify_snapshot(snapshot, collector.root)


@pytest.mark.parametrize("change", ["write_method", "confirmed", "address_case"])
def test_request_boundary(collector, change):
    body = request()
    if change == "write_method":
        body["method"] = "sendTransaction"
    elif change == "confirmed":
        body["params"][1]["commitment"] = "confirmed"
    else:
        body["params"][0] = "O" * 88
    with pytest.raises(ValueError):
        collector.enqueue(body, "trades")


def gate(tmp_path, monkeypatch):
    counter = tmp_path / "credits"
    counter.write_text("99")
    config = tmp_path / "rpc-budget.json"
    data = {"schema_version": 1, "lock_protocol": "sibling-v1", "enabled": True,
            "legacy_workers_drained": True, "runtime_migrated": True,
            "utc_day": time.strftime("%Y-%m-%d", time.gmtime()), "counter_path": str(counter),
            "ceiling": 100, "reconciled_total": 99}
    config.write_text(json.dumps(data))
    monkeypatch.setattr(R, "SHARED_BUDGET_CONFIG", config)
    return config, counter, data


@pytest.mark.parametrize("field,value", [("enabled", False), ("legacy_workers_drained", False),
                                        ("runtime_migrated", False), ("lock_protocol", "counter-inode-v0"),
                                        ("utc_day", "2000-01-01")])
def test_incomplete_budget_rollout_is_closed(tmp_path, monkeypatch, field, value):
    path, counter, data = gate(tmp_path, monkeypatch)
    data[field] = value
    path.write_text(json.dumps(data))
    with pytest.raises(R.BudgetExhausted):
        R.Budget.shared(10)
    assert counter.read_text() == "99"


def test_shared_budget_no_missing_counter_reset_or_worktree_quota(tmp_path, monkeypatch):
    path, counter, data = gate(tmp_path, monkeypatch)
    first, second = R.Budget.shared(2), R.Budget.shared(2)
    first.charge()
    with pytest.raises(R.BudgetExhausted, match="ceiling"):
        second.charge()
    assert first.used() == second.used() == 100
    counter.unlink()
    with pytest.raises(R.BudgetExhausted, match="disappeared"):
        first.charge()
    assert not counter.exists()


def test_shared_budget_revocation_and_rollback(tmp_path, monkeypatch):
    path, counter, data = gate(tmp_path, monkeypatch)
    budget = R.Budget.shared(5)
    counter.write_text("98")
    with pytest.raises(R.BudgetExhausted, match="rolled back"):
        budget.charge()
    counter.write_text("99")
    data["enabled"] = False
    path.write_text(json.dumps(data))
    with pytest.raises(R.BudgetExhausted, match="changed"):
        budget.charge()
    assert counter.read_text() == "99"


def test_local_counter_cannot_issue_real_rpc(tmp_path):
    client = R.RpcClient(None, tmp_path, R.Budget(tmp_path / "local", 999))
    with pytest.raises(R.BudgetExhausted, match="shared budget"):
        client.call("getTransaction", [])
    assert not (tmp_path / "local").exists() and client.net_calls == 0


def _reserve_shared(config, queue):
    R.SHARED_BUDGET_CONFIG = Path(config)
    budget = R.Budget.shared(100)
    accepted = 0
    for _ in range(25):
        try:
            budget.charge()
            accepted += 1
        except R.BudgetExhausted:
            break
    queue.put(accepted)


def test_eight_processes_share_one_100_credit_ceiling(tmp_path, monkeypatch):
    path, counter, data = gate(tmp_path, monkeypatch)
    counter.write_text("0")
    data["reconciled_total"] = 0
    path.write_text(json.dumps(data))
    ctx = multiprocessing.get_context("spawn")
    queue = ctx.Queue()
    processes = [ctx.Process(target=_reserve_shared, args=(str(path), queue)) for _ in range(8)]
    for process in processes:
        process.start()
    assert sum(queue.get(timeout=15) for _ in processes) == 100
    for process in processes:
        process.join(timeout=15)
        assert process.exitcode == 0
    assert counter.read_text() == "100"


def _crash_worker(config):
    obj = C.Collector(config)
    obj.process = lambda job: os._exit(7)
    obj.run(1, 10, CODE)


def test_dead_process_releases_lock_and_request_is_recovered(collector):
    body = request()
    cache(collector.caches[0], body, transaction())
    collector.enqueue(body, "trades")
    process = multiprocessing.get_context("spawn").Process(target=_crash_worker, args=(collector.config,))
    process.start()
    process.join(timeout=10)
    assert process.exitcode == 7
    assert collector.db.execute("SELECT status FROM requests").fetchone()[0] == "RUNNING"
    snapshot = collector.run(1, 10, CODE)
    assert C.verify_snapshot(snapshot, collector.root)["coverage"]["transactions"] == 1


def test_valid_full_pages_resume_and_empty_cached_page_does_not_prove_absence(collector):
    body = request("getTransactionsForAddress")
    cache(collector.caches[0], body, {"data": [transaction()], "paginationToken": "10:0"})
    collector.enqueue(body, "funding")
    collector.run(1, 10, CODE)
    child = copy.deepcopy(body)
    child["params"][1]["paginationToken"] = "10:0"
    cache(collector.caches[0], child, {"data": [], "paginationToken": None})
    snapshot = collector.run(1, 10, CODE)
    manifest = C.verify_snapshot(snapshot, collector.root)
    assert manifest["coverage"]["completed_requests"] == 2
    assert manifest["coverage"]["transactions"] == 1
    assert not manifest["coverage"]["history_complete"]


def test_v0_loaded_accounts_are_preserved(collector):
    raw = transaction()
    raw["version"] = 0
    raw["meta"]["loadedAddresses"] = {"writable": ["4" * 44], "readonly": []}
    raw["meta"]["preBalances"].append(20)
    raw["meta"]["postBalances"].append(20)
    body = request()
    cache(collector.caches[0], body, raw)
    collector.enqueue(body, "trades")
    snapshot = collector.run(1, 10, CODE)
    row = read_snapshot(snapshot, "observations.jsonl.gz")[0]
    assert row["status"] == "NORMALIZED" and row["normalized"]["version"] == 0
    assert "4" * 44 in row["normalized"]["account_keys"]


def test_signature_history_preserves_same_slot_and_missing_body(collector):
    body = {"method": "getSignaturesForAddress", "params": [ADDRESS, {"commitment": "finalized", "limit": 2}]}
    rows = [{"signature": SIGNATURE, "slot": 10, "blockTime": None},
            {"signature": "4" * 88, "slot": 10, "blockTime": None}]
    cache(collector.caches[0], body, rows)
    collector.enqueue(body, "funding")
    snapshot = collector.run(1, 10, CODE)
    manifest = C.verify_snapshot(snapshot, collector.root)
    assert manifest["status"] == "PARTIAL" and manifest["coverage"]["transactions"] == 0
    completed = [row for row in read_snapshot(snapshot, "requests.jsonl.gz") if row["status"] == "DONE"]
    assert json.loads(completed[0]["page"])["rows"] == rows
