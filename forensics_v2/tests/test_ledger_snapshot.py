"""Invented transactions; no private data and no network."""

import copy
import json
import sqlite3
import zlib

import pytest

from forensics_v2 import decode as D
from forensics_v2.investigations import ledger_snapshot as S
from forensics_v2.tests.test_decode import A, B, MINT, TOK, WS, ix, mk, spl_transfer, sys_transfer, tb


def cache(tmp_path, txs):
    p = tmp_path / "tx.sqlite"
    with sqlite3.connect(p) as c:
        c.execute("CREATE TABLE tx(sig TEXT PRIMARY KEY, body BLOB NOT NULL)")
        for t in txs:
            c.execute("INSERT INTO tx VALUES (?, ?)", (t["transaction"]["signatures"][0], zlib.compress(json.dumps(t).encode())))
    return p


def reg(*wallets):
    return {w: {"wallet": w, "role": "declared_wallet", "source": "synthetic", "available_at": None} for w in wallets}


def tx(keys, pre, post, instructions, **kw):
    t = mk(keys, pre, post, instructions, **kw)
    t["transactionIndex"] = 0
    return t


def test_internal_transfer_counted_once_and_integer_exactness(tmp_path):
    k = [A, B, D.SYSTEM]
    n = 2**53 + 11
    t = tx(k, [n + 5000, 0, 1], [0, n, 1], [sys_transfer(k, A, B, n)])
    p = cache(tmp_path, [t])
    before = S.sha(p)
    r = S.scan(p, reg(A, B), 0, 1800000000)
    assert S.sha(p) == before
    assert len(r["transfers"]) == 1 and r["transfers"][0]["lamports"] == n
    assert r["transfers"][0]["internal_personal"]
    assert sum(x["economic_sol_delta"] for x in r["rows"]) == -5000
    assert sum(x["network_fee_paid"] for x in r["rows"]) == 5000


def test_failed_transaction_retains_cost_and_no_transfer(tmp_path):
    k = [A, B, D.SYSTEM]
    t = tx(k, [10000, 0, 1], [5000, 0, 1], [sys_transfer(k, A, B, 100)], err={"InstructionError": [0, "x"]})
    r = S.scan(cache(tmp_path, [t]), reg(A), 0, 1800000000)
    assert r["transfers"] == [] and r["rows"][0]["network_fee_paid"] == 5000
    assert r["rows"][0]["economic_sol_delta"] == -5000 and not r["rows"][0]["ok"]


def test_failed_transaction_with_other_balance_changes_is_invalid(tmp_path):
    k = [A, B, D.SYSTEM]
    t = tx(k, [10000, 0, 1], [4900, 100, 1], [], err={"InstructionError": [0, "x"]})
    r = S.scan(cache(tmp_path, [t]), reg(A), 0, 1800000000)
    assert r["counts"]["invalid"] == 1 and not r["rows"]


def test_rent_refund_is_not_profit(tmp_path):
    account = "T" * 32
    k = [A, account, TOK]
    t = tx(k, [100000, 2000, 1], [97000, 0, 1], [ix(k, TOK, [account, A, A], bytes([9]))],
           pre_tok=[tb(k, account, MINT, A, 0)])
    r = S.scan(cache(tmp_path, [t]), reg(A), 0, 1800000000)["rows"][0]
    assert (r["native"], r["rent"], r["economic_sol_delta"]) == (-3000, -2000, -5000)


def test_wsol_sale_does_not_depend_on_positive_native_sol(tmp_path):
    token, wrapped, pool_token, pool_wrapped = (c * 32 for c in "TUVW")
    k = [A, token, wrapped, B, pool_token, pool_wrapped, TOK]
    pre = [10000, 2000, 2000, 0, 2000, 2100, 1]
    post = [5000, 2000, 2100, 0, 2000, 2000, 1]
    t = tx(k, pre, post, [spl_transfer(k, token, pool_token, A, 10), spl_transfer(k, pool_wrapped, wrapped, B, 100)],
           pre_tok=[tb(k, token, MINT, A, 10), tb(k, wrapped, WS, A, 0),
                    tb(k, pool_token, MINT, B, 0), tb(k, pool_wrapped, WS, B, 100)],
           post_tok=[tb(k, token, MINT, A, 0), tb(k, wrapped, WS, A, 100),
                     tb(k, pool_token, MINT, B, 10), tb(k, pool_wrapped, WS, B, 0)])
    r = S.scan(cache(tmp_path, [t]), reg(A), 0, 1800000000)
    assert (r["rows"][0]["native"], r["rows"][0]["wsol"], r["rows"][0]["rent"]) == (-5000, 100, 0)
    assert len(r["rows"]) == 1 and r["rows"][0]["tok"] == {MINT: -10}


def test_tips_are_not_shared_or_lost(tmp_path):
    tip = sorted(D.JITO_TIP)[0]
    k = [A, B, tip, D.SYSTEM]
    t = tx(k, [10000, 0, 0, 1], [4889, 100, 11, 1], [sys_transfer(k, A, B, 100), sys_transfer(k, A, tip, 11)])
    r = S.scan(cache(tmp_path, [t]), reg(A, B), 0, 1800000000)
    assert sum(x["tips_paid"] for x in r["rows"]) == 11
    assert len(r["transfers"]) == 1


def test_exchange_senders_are_not_attributed(tmp_path):
    k = [A, B, D.SYSTEM]
    t = tx(k, [10000, 0, 1], [4900, 100, 1], [sys_transfer(k, A, B, 100)])
    wallets = reg(B)
    wallets[B]["role"] = "exchange_deposit"
    r = S.scan(cache(tmp_path, [t]), wallets, 0, 1800000000)
    assert {x["w"] for x in r["rows"]} == {B}
    assert r["transfers"][0]["to_exchange_deposit"] and not r["transfers"][0]["internal_personal"]


def obs(pre, post, slot=1, index=0, sig="s"):
    return {"wallet": A, "account": A, "asset": "SOL_NATIVE", "decimals": 9,
            "pre": pre, "post": post, "slot": slot, "transaction_index": index, "sig": sig}


def test_reconciliation_checks_actual_balance_and_non_cancelling_gaps():
    balances, anomalies = S.reconcile([obs(100, 90), obs(70, 60, slot=2), obs(80, 75, slot=3)])
    assert balances[0]["last_post_raw"] == 75
    assert balances[0]["residual_raw"] == 0 and balances[0]["gap_count"] == 2
    assert balances[0]["status"] == "GAPS" and [a["gap_raw"] for a in anomalies] == [-20, 20]


def test_same_slot_order_from_index_and_no_invention_if_missing():
    a, b = obs(100, 110, index=0, sig="a"), obs(110, 120, index=1, sig="b")
    balances, anomalies = S.reconcile([b, a])
    assert not anomalies and balances[0]["first_pre_raw"] == 100 and balances[0]["last_post_raw"] == 120
    assert not balances[0]["history_complete"] and not balances[0]["period_opening_known"]
    a["transaction_index"] = None
    balances, _ = S.reconcile([a, b])
    assert balances[0]["status"] == "UNKNOWN" and balances[0]["first_pre_raw"] is None


@pytest.mark.parametrize("corrupt", ["identity", "balance_shape", "float", "token_array", "token_amount"])
def test_bad_cache_is_anomaly_never_empty_success(tmp_path, corrupt):
    k = [A, B, TOK]
    t = tx(k, [10000, 0, 1], [5000, 0, 1], [])
    p = cache(tmp_path, [t])
    if corrupt == "identity":
        t["transaction"]["signatures"] = ["WRONG"]
    elif corrupt == "balance_shape":
        t["meta"]["postBalances"].pop()
    elif corrupt == "float":
        t["meta"]["fee"] = 5000.0
    elif corrupt == "token_array":
        del t["meta"]["preTokenBalances"]
    else:
        t["meta"]["preTokenBalances"] = [tb(k, B, MINT, A, 0)]
        t["meta"]["preTokenBalances"][0]["uiTokenAmount"]["amount"] = "1.5"
    with sqlite3.connect(p) as c:
        c.execute("UPDATE tx SET body=?", (zlib.compress(json.dumps(t).encode()),))
    r = S.scan(p, reg(A), 0, 1800000000)
    assert r["counts"]["invalid"] == 1 and not r["rows"]
    assert any(a["kind"] == "invalid_transaction" for a in r["anomalies"])


def test_atomic_transaction_and_missing_time(tmp_path):
    k = [A, B, TOK]
    t = tx(k, [10000, 2000, 1], [5000, 2000, 1], [],
           pre_tok=[tb(k, B, MINT, A, 1)], post_tok=[tb(k, B, MINT, B, 1)])
    r = S.scan(cache(tmp_path, [t]), reg(A, B), 0, 1800000000)
    assert r["rows"] == [] and r["counts"]["invalid"] == 1
    t = copy.deepcopy(t)
    t["blockTime"] = None
    p = tmp_path / "other"
    p.mkdir()
    r = S.scan(cache(p, [t]), reg(A), 0, 1800000000)
    assert r["counts"]["missing_time"] == 1 and not r["rows"]


@pytest.mark.parametrize("missing", ["owner", "endpoint"])
def test_incomplete_token_metadata_is_quarantined(tmp_path, missing):
    k = [A, B, TOK]
    t = tx(k, [10000, 2000, 1], [5000, 2000, 1], [],
           pre_tok=[tb(k, B, MINT, A, 0)], post_tok=[tb(k, B, MINT, A, 10)])
    if missing == "owner":
        for side in ("preTokenBalances", "postTokenBalances"):
            del t["meta"][side][0]["owner"]
    else:
        t["meta"]["preTokenBalances"] = []
    r = S.scan(cache(tmp_path, [t]), reg(A), 0, 1800000000)
    assert r["counts"]["invalid"] == 1 and not r["rows"] and not r["observations"]


def test_token_instruction_residual_is_visible(tmp_path):
    s, d = "S" * 32, "T" * 32
    k = [A, s, d, TOK]
    t = tx(k, [10000, 2000, 2000, 1], [5000, 2000, 2000, 1], [spl_transfer(k, s, d, A, 10)],
           pre_tok=[tb(k, s, MINT, A, 100), tb(k, d, MINT, B, 0)],
           post_tok=[tb(k, s, MINT, A, 91), tb(k, d, MINT, B, 9)])
    r = S.scan(cache(tmp_path, [t]), reg(A), 0, 1800000000)
    assert r["rows"][0]["tok"] == {MINT: -9}
    assert r["rows"][0]["token_residual"] == {s: 1, d: -1}
    assert any(a["kind"] == "decoder_residual" for a in r["anomalies"])


def test_multi_mint_has_one_economic_amount(tmp_path):
    s, d, mint2 = "S" * 32, "T" * 32, "N" * 32
    k = [A, s, d, TOK]
    t = tx(k, [10000, 2000, 2000, 1], [5000, 2000, 2000, 1], [],
           pre_tok=[tb(k, s, MINT, A, 100), tb(k, d, mint2, A, 0)],
           post_tok=[tb(k, s, MINT, A, 50), tb(k, d, mint2, A, 10)])
    r = S.scan(cache(tmp_path, [t]), reg(A), 0, 1800000000)
    assert len(r["rows"]) == 1 and r["rows"][0]["economic_sol_delta"] == -5000
    assert r["rows"][0]["tok"] == {MINT: -50, mint2: 10}


def test_truncated_instruction_is_counted(tmp_path):
    k = [A, B, TOK]
    t = tx(k, [10000, 0, 1], [5000, 0, 1], [ix(k, TOK, [A, B, A], bytes([3]))])
    r = S.scan(cache(tmp_path, [t]), reg(A), 0, 1800000000)
    assert r["counts"]["invalid"] == 1 and not r["rows"]


def test_registry_rejects_duplicate_and_unproved_role(tmp_path):
    # Real base58-shaped, entirely synthetic keys; addresses are never case-folded.
    a, b = D.b58encode(bytes(range(32))), D.b58encode(bytes(range(1, 33)))
    p = tmp_path / "wallets.json"
    entries = list(reg(a, b).values())
    p.write_text(json.dumps(entries))
    assert set(S.registry(p)) == {a, b}
    p.write_text(json.dumps(entries + entries[:1]))
    with pytest.raises(ValueError):
        S.registry(p)
    entries[0]["source"] = ""
    p.write_text(json.dumps(entries))
    with pytest.raises(ValueError):
        S.registry(p)


def test_export_manifest_permissions_replay_and_parquet(tmp_path):
    pytest.importorskip("duckdb")
    a, b = D.b58encode(bytes(range(32))), D.b58encode(bytes(range(1, 33)))
    k = [a, b, D.SYSTEM]
    n = 2**53 + 11
    t = tx(k, [n + 5000, 0, 1], [0, n, 1], [sys_transfer(k, a, b, n)])
    p = cache(tmp_path, [t])
    w = tmp_path / "wallets.json"
    w.write_text(json.dumps(list(reg(a, b).values())))
    one = S.run(p, w, tmp_path / "one", 0, 1800000000, parquet=True)
    two = S.run(p, w, tmp_path / "two", 0, 1800000000, parquet=True)
    assert one["outputs"] == two["outputs"]
    assert one["collection"]["rpc_attempts"] == 0 and one["realized_sol"] is None
    assert not (tmp_path / "one/INCOMPLETE").exists()
    assert all(f.stat().st_mode & 0o777 == 0o600 for f in (tmp_path / "one").iterdir())
    import duckdb
    with duckdb.connect() as db:
        assert db.read_parquet(str(tmp_path / "one/rows.parquet")).filter("native > 0").project("native").fetchall() == [(n,)]
    with pytest.raises(FileExistsError):
        S.run(p, w, tmp_path / "one", 0, 1800000000)
