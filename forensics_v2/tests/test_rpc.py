"""The client against scripted replies: every failure must stay a failure, never an empty history."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import io
import json
import threading
import urllib.error

import pytest

from forensics_v2 import keys as K
from forensics_v2 import rpc as R

KEY = "-".join(("1" * 8, "2" * 4, "3" * 4, "4" * 4, "5" * 12))  # synthetic, assembled so no key shape is in the file
KEY2 = "-".join(("a" * 8, "2" * 4, "3" * 4, "4" * 4, "5" * 12))
W = "W" * 44


class Reply:
    def __init__(self, obj):
        self.buf = io.BytesIO(json.dumps(obj).encode())

    def __enter__(self):
        return self.buf

    def __exit__(self, *a):
        return False


def opener(script):
    calls = []

    def _open(req, timeout=None):
        calls.append(json.loads(req.data))
        x = script.pop(0)
        if isinstance(x, Exception):
            raise x
        return Reply(x)

    _open.calls = calls
    return _open


def http(code, body=b""):
    return urllib.error.HTTPError("https://x/?api-key=" + KEY, code, "e", {}, io.BytesIO(body))


def ok(result):
    return {"jsonrpc": "2.0", "id": 1, "result": result}


def sigs(*names):
    return [{"signature": n, "blockTime": 1000 - i, "slot": 1} for i, n in enumerate(names)]


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(R.time, "sleep", lambda s: None)
    monkeypatch.setattr(K.time, "sleep", lambda s: None)


def client(tmp_path, script, ceiling=1000, keys=(KEY,)):
    pool = K.KeyPool(list(keys), rps_per_key=1e6, rps_total=1e6)
    return R.RpcClient(pool, tmp_path, R.Budget(tmp_path / "credits", ceiling), opener=opener(script))


def test_short_page_is_not_genesis_until_confirmed(tmp_path):
    c = client(tmp_path, [ok(sigs("a", "b")), ok([]), ok([]), ok([])])
    w = c.walk(W)
    assert [s["signature"] for s in w.signatures] == ["a", "b"] and w.complete and w.stop == "genesis"
    assert c.net_calls == 4


def test_empty_answer_in_mid_history_does_not_end_the_walk(tmp_path):
    c = client(tmp_path, [ok(sigs("a")), ok([]), ok(sigs("b")), ok([]), ok([]), ok([])])
    w = c.walk(W)
    assert [s["signature"] for s in w.signatures] == ["a", "b"] and w.stop == "genesis"


def test_page_cap_is_incomplete_and_resumes_without_refetching(tmp_path):
    c = client(tmp_path, [ok(sigs("a")), ok(sigs("b"))])
    w = c.walk(W, max_pages=2)
    assert not w.complete and w.stop == "max_pages" and len(w.signatures) == 2
    c2 = client(tmp_path, [ok(sigs("c")), ok([]), ok([]), ok([])])
    w2 = c2.walk(W, max_pages=5)
    assert [s["signature"] for s in w2.signatures] == ["a", "b", "c"] and w2.complete
    assert c2._open.calls[0]["params"][1]["before"] == "b"
    c3 = client(tmp_path, [])
    assert c3.walk(W).complete and c3.net_calls == 0  # finished walks replay from disk


def test_outage_raises_instead_of_returning_nothing(tmp_path):
    c = client(tmp_path, [urllib.error.URLError("down")] * 8)
    with pytest.raises(R.RpcError):
        c.walk(W)


def test_rpc_error_object_raises(tmp_path):
    c = client(tmp_path, [{"error": {"code": -32602, "message": "bad"}}])
    with pytest.raises(R.RpcError):
        c.page(W)


def test_non_list_page_raises(tmp_path):
    c = client(tmp_path, [ok({"oops": 1})])
    with pytest.raises(R.RpcError):
        c.page(W)


def test_429_cools_and_retries(tmp_path):
    c = client(tmp_path, [http(429, b"slow down"), ok([])])
    assert c.page(W) == [] and c.net_calls == 2


def test_spent_key_is_retired_and_the_next_one_serves(tmp_path):
    c = client(tmp_path, [http(429, b'{"message":"max usage reached"}'), ok([])], keys=(KEY, KEY2))
    assert c.page(W) == []
    assert sum(1 for s in c.pool.status() if s["exhausted"]) == 1


def test_all_keys_spent_stops(tmp_path):
    c = client(tmp_path, [http(429, b"max usage reached")])
    with pytest.raises(RuntimeError):
        c.page(W)


def test_budget_stops_before_spending(tmp_path):
    c = client(tmp_path, [ok([]), ok([])], ceiling=1)
    c.page(W)
    with pytest.raises(R.BudgetExhausted):
        c.page(W)
    assert c.net_calls == 1 and c.budget.used() == 1


def test_run_limit_ignores_what_other_processes_spend(tmp_path):
    other = R.Budget(tmp_path / "credits", 100, run_limit=50)
    mine = R.Budget(tmp_path / "credits", 100, run_limit=2)
    other.charge(40)
    mine.charge(2)
    with pytest.raises(R.BudgetExhausted):
        mine.charge(1)
    assert other.used() == 42
    with pytest.raises(R.BudgetExhausted):
        R.Budget(tmp_path / "credits", 42).charge(1)  # the shared ceiling still binds everyone


def test_parallel_charges_cannot_exceed_the_run_limit(tmp_path, monkeypatch):
    budget = R.Budget(tmp_path / "credits", ceiling=100, run_limit=1)
    ready = threading.Barrier(2)
    real_flock = R.fcntl.flock

    def contend(stream, operation):
        # Both workers reach the real file lock before either one can acquire it.
        ready.wait(timeout=5)
        return real_flock(stream, operation)

    monkeypatch.setattr(R.fcntl, "flock", contend)

    def charge_one(_):
        try:
            budget.charge()
            return True
        except R.BudgetExhausted:
            return False

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(charge_one, range(2)))
    assert sorted(outcomes) == [False, True]
    assert budget.run_spent == budget.used() == 1


@pytest.mark.parametrize("failed_operation", ["write", "flush"])
def test_failed_counter_update_does_not_charge_the_run(tmp_path, monkeypatch, failed_operation):
    budget = R.Budget(tmp_path / "credits", ceiling=100, run_limit=1)
    previous = R.Budget(budget.path, ceiling=100)
    previous.charge(99)
    real_open = open

    def fail(*args, **kwargs):
        raise OSError("counter unavailable")

    @contextmanager
    def faulty_open(*args, **kwargs):
        with real_open(*args, **kwargs) as stream:
            class Counter:
                def __getattr__(self, name):
                    return fail if name == failed_operation else getattr(stream, name)

            yield Counter()

    monkeypatch.setattr(R, "open", faulty_open, raising=False)
    with pytest.raises(OSError, match="counter unavailable"):
        budget.charge()
    assert budget.run_spent == 0
    assert previous.used() == 99


def test_null_transaction_is_not_found_and_never_cached(tmp_path):
    c = client(tmp_path, [ok(None), ok(None), ok(None)])
    with pytest.raises(R.TxNotFound):
        c.tx("sig")
    assert c._tx_cached("sig") is None


def test_transaction_cached_once(tmp_path):
    tx = {"slot": 1, "meta": {}, "transaction": {"signatures": ["sig"]}}
    c = client(tmp_path, [ok(tx)])
    assert c.tx("sig") == tx and c.tx("sig") == tx and c.net_calls == 1
    assert client(tmp_path, []).tx("sig") == tx


def test_read_cache_is_used_and_not_written(tmp_path):
    ro = tmp_path / "ro"
    ro.mkdir()
    tx = {"slot": 7, "transaction": {"signatures": ["sig"]}}
    (ro / "sig.json").write_text(json.dumps({"result": tx}))
    c = R.RpcClient(K.KeyPool([KEY]), tmp_path, R.Budget(tmp_path / "c", 0), [ro], opener=opener([]))
    assert c.tx("sig") == tx and c.net_calls == 0
    assert [p.name for p in ro.iterdir()] == ["sig.json"]


def test_cache_over_quota_moves_to_the_external_volume_without_stopping(tmp_path):
    hot, cold = tmp_path / "hot", tmp_path / "cold"
    hot.mkdir()
    cold.mkdir()
    (cold / R.storage.MARKER).write_text("")
    first, second = _gtfa_item("a"), _gtfa_item("b")
    pool = K.KeyPool([KEY], rps_per_key=1e6, rps_total=1e6)
    c = R.RpcClient(pool, hot, R.Budget(hot / "credits", 100), opener=opener([ok(first), ok(second)]),
                    legacy_root=cold, max_db_bytes=1)
    c.tx("a")  # first row creates the hot file, already over a 1-byte quota
    c.tx("b")
    assert (cold / "rpc_raw" / "tx.sqlite").exists()
    assert c._tx_cached("a") == first and c._tx_cached("b") == second


def test_cache_over_quota_with_the_volume_gone_refuses_rather_than_filling_the_disk(tmp_path):
    hot, cold = tmp_path / "hot", tmp_path / "unmounted"
    hot.mkdir()
    tx = _gtfa_item("a")
    pool = K.KeyPool([KEY], rps_per_key=1e6, rps_total=1e6)
    c = R.RpcClient(pool, hot, R.Budget(hot / "credits", 100), opener=opener([ok(tx)]), legacy_root=cold, max_db_bytes=1)
    with pytest.raises(R.BudgetExhausted):
        c.tx("a")  # an empty database file already exceeds a 1-byte quota
    assert not cold.exists()


def test_older_cache_file_moves_into_the_database_on_first_read(tmp_path):
    tx = {"slot": 9, "transaction": {"signatures": ["old"]}}
    c = client(tmp_path, [])
    p = c._tx_path("old")
    p.parent.mkdir(parents=True)
    with R.gzip.open(p, "wt") as f:
        json.dump(tx, f)
    assert c.tx("old") == tx
    p.unlink()
    assert c.tx("old") == tx and c.net_calls == 0


def test_key_never_reaches_an_error_or_the_log(tmp_path):
    c = client(tmp_path, [http(403, ("invalid key " + KEY).encode())])
    with pytest.raises(R.RpcError) as e:
        c.page(W)
    assert KEY not in str(e.value)
    assert KEY not in (tmp_path / "rpc_raw" / "provenance.jsonl").read_text()
    assert KEY not in repr(c.pool) and KEY not in repr(c.pool._keys[0])


def _gtfa_item(sig):
    return {"slot": 5, "blockTime": 9, "transactionIndex": 3, "meta": {}, "transaction": {"signatures": [sig]}}


def test_history_pages_resume_from_token_and_charge_ten(tmp_path):
    c = client(tmp_path, [ok({"data": [_gtfa_item("a")], "paginationToken": "5:3"})])
    raw, w = c.history_txs(W, max_pages=1)
    assert not w.complete and len(raw) == 1 and c.budget.used() == 10
    c2 = client(tmp_path, [ok({"data": [dict(_gtfa_item("b"), transactionIndex=4)], "paginationToken": None})])
    raw2, w2 = c2.history_txs(W, max_pages=5)
    assert [t["transaction"]["signatures"][0] for t in raw2] == ["a", "b"] and w2.complete and w2.stop == "genesis"
    assert c2._open.calls[0]["params"][1]["paginationToken"] == "5:3"
    assert client(tmp_path, []).history_txs(W)[1].complete


def test_history_with_a_time_window_does_not_claim_genesis(tmp_path):
    empty = ok({"data": [], "paginationToken": None})
    c = client(tmp_path, [empty, empty, empty])
    _, w = c.history_txs(W, t_from=100)
    assert w.complete and w.stop == "window" and c.net_calls == 3


def test_history_without_stored_bodies_still_returns_them(tmp_path):
    c = client(tmp_path, [ok({"data": [_gtfa_item("a")], "paginationToken": None})])
    c.store_bodies = False
    raw, w = c.history_txs(W)
    assert [t["transaction"]["signatures"][0] for t in raw] == ["a"] and w.complete
    assert c._tx_cached("a") is None


def test_empty_history_answer_is_asked_again_before_being_believed(tmp_path):
    empty = ok({"data": [], "paginationToken": None})
    c = client(tmp_path, [empty, ok({"data": [_gtfa_item("a")], "paginationToken": None})])
    raw, w = c.history_txs(W)
    assert len(raw) == 1 and w.complete and c.net_calls == 2


def test_history_malformed_reply_raises(tmp_path):
    c = client(tmp_path, [ok({"nope": []})])
    with pytest.raises(R.RpcError):
        c.history_txs(W)


def test_keys_are_read_only_from_helius_lines(tmp_path):
    f = tmp_path / "e"
    f.write_text("OTHER_KEY=%s\nHELIUS_API_KEYS=%s,%s\n# HELIUS_KEY=%s\n" % (KEY2, KEY, KEY, KEY2))
    assert K.keys_in_file(str(f), bare=False) == [KEY, KEY]
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"sources": [{"path": str(f)}], "pool_fingerprints": [K.fingerprint(KEY)]}))
    assert [s["fp"] for s in K.KeyPool.from_config(cfg).status()] == [K.fingerprint(KEY)]


def _full(*items, token=None):
    return ok({"data": list(items), "paginationToken": token})


@pytest.mark.parametrize("full", [True, False])
@pytest.mark.parametrize("resume", [True, False])
def test_overlapping_pages_fail_before_checkpoint_and_can_resume(tmp_path, full, resume):
    first = _full(_gtfa_item("a"), token="5:3") if full else ok(sigs("a"))
    again = _full(_gtfa_item("a")) if full else ok(sigs("a"))

    def read(c, cap):
        return c.history_txs(W, max_pages=cap)[1] if full else c.walk(W, max_pages=cap)

    if resume:
        assert not read(client(tmp_path, [first]), 1).complete
    c = client(tmp_path, [again] if resume else [first, again])
    with pytest.raises(R.RpcError, match="duplicate signature"):
        read(c, 2)
    assert c.net_calls == (1 if resume else 2)
    valid = [_full(dict(_gtfa_item("b"), transactionIndex=4))] if full else [ok(sigs("b"))]
    walk = read(client(tmp_path, valid), 2)
    assert sorted(s["signature"] for s in walk.signatures) == ["a", "b"]


@pytest.mark.parametrize("full", [True, False])
def test_duplicate_in_existing_checkpoint_rejected_offline(tmp_path, full):
    c = client(tmp_path, [_full(_gtfa_item("a"), token="5:3") if full else ok(sigs("a"))])
    read = c.history_txs if full else c.walk
    read(W, max_pages=1)
    ck = next((tmp_path / "checkpoints").rglob("*.jsonl"))
    invalid = ck.read_text() * 2
    ck.write_text(invalid)
    c = client(tmp_path, [])
    with pytest.raises(R.RpcError, match="duplicate signature"):
        (c.history_txs if full else c.walk)(W, max_pages=2)
    assert c.net_calls == 0 and ck.read_text() == invalid


@pytest.mark.parametrize("last", [
    {"transactionIndex": 2}, {"transactionIndex": 3}, {"slot": 4}, {"slot": True}, {"transactionIndex": None}
])
def test_history_rejects_bad_chain_order_before_storing_any_body(tmp_path, last):
    c = client(tmp_path, [_full(_gtfa_item("a"), dict(_gtfa_item("b"), **last))])
    with pytest.raises(R.RpcError):
        c.history_txs(W)
    assert c._tx_cached("a") is None
    assert not list((tmp_path / "checkpoints").rglob("*.jsonl"))


def test_history_repeated_cursor_rejected_even_when_rows_advance(tmp_path):
    c = client(tmp_path, [_full(_gtfa_item("a"), token="one"),
                          _full(dict(_gtfa_item("b"), slot=6), token="two")])
    c.history_txs(W, max_pages=2)
    c = client(tmp_path, [_full(dict(_gtfa_item("c"), slot=7), token="one")])
    with pytest.raises(R.RpcError, match="pagination token"):
        c.history_txs(W, max_pages=3)
    assert c.net_calls == 1 and c._tx_cached("c") is None


def test_walk_forbids_newer_slots_and_the_exclusive_before_cursor(tmp_path):
    c = client(tmp_path, [ok([sigs("a")[0], dict(sigs("b")[0], slot=2)]), ok(sigs("a"))])
    with pytest.raises(R.RpcError, match="slot"):
        c.walk(W, max_pages=1)
    with pytest.raises(R.RpcError, match="duplicate signature"):
        c.walk(W, before="a", max_pages=1)


def test_epoch_boundary_does_not_reuse_unbounded_checkpoint(tmp_path):
    c = client(tmp_path, [_full(_gtfa_item("a")), _full(_gtfa_item("b"))])
    assert c.history_txs(W)[1].stop == "genesis"
    raw, walk = c.history_txs(W, t_from=0)
    assert walk.stop == "window" and raw[0]["transaction"]["signatures"] == ["b"]
    assert c.net_calls == 2


@pytest.mark.parametrize("parsed", [False, True])
def test_mismatched_response_signature_never_cached(tmp_path, parsed):
    c = client(tmp_path, [ok(_gtfa_item("wrong")), ok(_gtfa_item("right"))])
    read = c.tx_parsed if parsed else c.tx
    with pytest.raises(R.RpcError, match="signature"):
        read("right")
    assert read("right") == _gtfa_item("right") and c.net_calls == 2


def test_cached_body_must_match_history_slot(tmp_path):
    c = client(tmp_path, [_full(_gtfa_item("a"))])
    c.history_txs(W)
    ck = next((tmp_path / "checkpoints").rglob("*.jsonl"))
    row = json.loads(ck.read_text())
    row["sigs"][0]["slot"] += 1
    ck.write_text(json.dumps(row) + "\n")
    with pytest.raises(R.RpcError, match="slot"):
        client(tmp_path, []).history_txs(W)


@pytest.mark.parametrize("full", [True, False])
def test_history_rejects_records_after_completion(tmp_path, full):
    c = client(tmp_path, [_full(_gtfa_item("a"))] if full else [ok(sigs("a")), ok([]), ok([]), ok([])])
    (c.history_txs if full else c.walk)(W)
    ck = next((tmp_path / "checkpoints").rglob("*.jsonl"))
    ck.write_text(ck.read_text() * 2)
    with pytest.raises(R.RpcError, match="completion"):
        (c.history_txs if full else c.walk)(W)


@pytest.mark.parametrize("bad", [0, -1, 0.1, True])
def test_bad_charges_cannot_reduce_or_corrupt_the_shared_counter(tmp_path, bad):
    c = client(tmp_path, [ok([])])
    c.budget.charge(10)
    with pytest.raises(ValueError):
        c.call("getSignaturesForAddress", [W], credits=bad)
    assert c.budget.run_spent == c.budget.used() == 10 and c.net_calls == 0


@pytest.mark.parametrize("bad", ["", "-1", "3.5", "junk"])
def test_corrupt_existing_counter_never_resets_the_allowance(tmp_path, bad):
    c = client(tmp_path, [ok([])])
    c.budget.path.write_text(bad)
    with pytest.raises(R.BudgetExhausted, match="counter"):
        c.page(W)
    assert c.net_calls == 0 and c.budget.run_spent == 0
    assert c.budget.path.read_text() == bad


@pytest.mark.parametrize("full", [True, False])
def test_concurrent_writer_cannot_append_the_same_page_twice(tmp_path, full):
    response = _full(_gtfa_item("a")) if full else ok(sigs("a"))
    first, second = client(tmp_path, [response]), client(tmp_path, [response])

    def read(c):
        return c.history_txs(W, max_pages=1)[1] if full else c.walk(W, max_pages=1)

    original = first._open

    def during_request(*args, **kwargs):
        read(second)
        return original(*args, **kwargs)

    first._open = during_request
    with pytest.raises(R.RpcError, match="checkpoint changed"):
        read(first)
    assert len(read(client(tmp_path, [])).signatures) == 1
