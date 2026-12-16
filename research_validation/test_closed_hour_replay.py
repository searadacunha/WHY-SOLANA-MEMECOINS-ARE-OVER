"""Small deterministic controls plus one end-to-end replay of the public panel."""

from itertools import permutations, product

import pytest

from research_validation import closed_hour_replay as audit


def test_last_completed_quote_including_exact_boundary():
    prices = {0: 40, 3600: 123, 7200: 900}
    assert audit.closed_quote(7199.999, prices) == 40
    assert audit.closed_quote(7200, prices) == 123
    assert audit.closed_quote(7200.001, prices) == 123


def test_missing_or_invalid_quote_never_falls_forward():
    with pytest.raises(KeyError):
        audit.closed_quote(7201, {0: 1, 7200: 100})
    for invalid in [0, -1, float("nan"), float("inf")]:
        with pytest.raises(ValueError):
            audit.closed_quote(7201, {3600: invalid, 7200: 100})


def test_future_price_cannot_change_corrected_features_or_mutate_source():
    row = {"t": 7201, "p0": 1e-8, "f": {"mc_usd": 1234, "log10_mc_usd": 3.09, "actor": "single"}}
    left = audit.reprice(row, {3600: 10, 7200: 1})
    right = audit.reprice(row, {3600: 10, 7200: 9999})
    assert left == right
    assert left["f"] == {"mc_usd": 100, "log10_mc_usd": 2.0, "actor": "single"}
    assert row["f"]["mc_usd"] == 1234


def test_blocked_exact_tail_matches_brute_force_with_unequal_blocks():
    labels = [[1, 0, 0], [1, 0, 1, 0], [1, 1]]
    flags = [[1, 0, 0], [1, 1, 0, 0], [0, 1]]
    observations = [(i, s, y) for i, block in enumerate(labels) for s, y in zip(flags[i], block)]
    res = audit.blocked_tail(observations)
    counts = [sum(s * y for sf, ys in zip(flags, perm) for s, y in zip(sf, ys))
              for perm in product(*(permutations(block) for block in labels))]
    actual = sum(s * y for _, s, y in observations)
    assert res["p"] == sum(x >= actual for x in counts) / len(counts)
    assert res["informative_blocks"] == 2
    assert res["rows"] == 7


def test_blocked_result_without_contrasts_is_uninformative():
    res = audit.blocked_tail([("a", True, 1), ("b", False, 0)])
    assert res["p"] == 1
    assert res["rows"] == 0


def test_wallet_overlap_across_roles_and_missing_keys():
    dev = [{"creator": "C", "snipers": ["A", "B"]}]
    new = {"creator": "D", "snipers": ["E"]}
    rows = [new, {"creator": "B", "snipers": ["E"]}, {"creator": "D", "snipers": ["C"]},
            {"creator": "D", "snipers": []}, {"creator": None, "snipers": ["E"]}]
    assert audit.without_dev_wallets(dev, rows) == [new]


def test_frozen_panel_replay():
    result = audit.run()
    assert result["changed_cap"] == 1646
    assert result["changed_test_membership"]["R_2x@1h"] == 102
    updated = result["closed_hour"]
    assert [name for name, row in updated.items() if row["survives"]] == [audit.FOCUS]
    assert not any(row["edge"] for row in updated.values())
    ridge = updated[audit.FOCUS]
    assert [ridge[k] for k in ("tp", "fp", "fn", "tn")] == [76, 89, 112, 329]
    assert ridge["trades"] == 164
    assert ridge["net"] == pytest.approx(-0.2373883671)
    assert ridge["blocked"]["informative_blocks"] == 33
    assert ridge["blocked"]["rows"] == 246
    assert ridge["blocked"]["p"] == pytest.approx(0.6400553740)
    assert ridge["blocked"]["holm_p"] == 1
    novel = result["no_observed_dev_wallet_overlap_15m_ridge"]
    assert (novel["hits"], novel["n"], novel["rest_hits"], novel["rest_n"]) == (75, 164, 95, 407)
    grid = result["execution_15m_ridge"]
    assert (grid["selected"], grid["common"]) == (179, 164)
    cells = grid["grid"]
    assert len(cells) == 90
    assert {(c["mode"], c["latency_s"], c["size_usd"], c["k_scale"]) for c in cells} == set(
        product(("touch", "next"), (0, 5, 10, 15, 20), (100, 500, 1000), (0.5, 1, 2)))
    assert all(c["net_mean"] < 0 and c["n_ok"] + c["n_no_entry"] + c["n_censored"] == 179 for c in cells)
    assert all(("all_alerts_upper" in c) == (c["mode"] == "touch") for c in cells)
    assert max(c["all_alerts_upper"] for c in cells if c["mode"] == "touch") < 0
    primary = next(c for c in cells if c["mode"] == "touch" and c["latency_s"] == 10
                   and c["size_usd"] == 500 and c["k_scale"] == 1)
    assert primary["net_mean"] == pytest.approx(ridge["net"])
    assert primary["all_alerts_upper"] == pytest.approx(-0.1336966, abs=1e-5)
    assert [r["latency_s"] for r in grid["paired"]] == [0, 5, 10, 15, 20]
    assert grid["paired"][0]["change_from_zero"] == 0
    assert grid["paired"][-1]["change_from_zero"] == pytest.approx(-0.0609808, abs=1e-6)


def test_capped_upper_assigns_only_missing_rows_the_full_profit():
    assert audit.capped_best_case(4, 3, -0.5, 2) == -0.125
    assert audit.capped_best_case(4, 4, -0.5, 2) == -0.5
    assert audit.capped_best_case(4, 2, 0, 1.5) == 0.25


@pytest.mark.parametrize("bad", [(4, 0, 0, 2), (4, 5, 0, 2), (4, 3, float("nan"), 2),
                                  (4, 2, 1.1, 2), (4, 2, 0, 1), (4, 2, 0, float("inf"))])
def test_capped_upper_rejects_bad_inputs(bad):
    with pytest.raises(ValueError):
        audit.capped_best_case(*bad)
