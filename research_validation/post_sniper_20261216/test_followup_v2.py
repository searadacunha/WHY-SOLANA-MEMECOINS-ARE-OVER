"""Regression: sales after the buyer's purchase can precede our delayed entry."""

import unittest

from test_paper import HASH, fixture
from paper_followup_v2 import replay


class FollowupTests(unittest.TestCase):
    def test_pre_entry_sale_is_not_hidden(self):
        events, quotes, nominee, manifest, config = fixture()
        events[0]["buyer_followup"] = {
            "complete": True, "observed_from": 99, "observed_through": 1100,
            "sales": [{"event_at": 101, "available_at": 102, "wallet": "AbCd", "source_sha256": HASH}]}
        out = replay(events, quotes, nominee, manifest, config, "late_buyer")
        self.assertIs(out["trades"][0]["buyer_sold_before_exit"], True)
        self.assertIs(out["trades"][0]["buyer_sold_before_entry"], True)
        self.assertIs(out["trades"][0]["buyer_sold_during_position"], False)

    def test_incomplete_empty_history_is_unknown(self):
        events, quotes, nominee, manifest, config = fixture()
        events[0]["buyer_followup"] = {"complete": True, "observed_through": 1100, "sales": []}
        out = replay(events, quotes, nominee, manifest, config, "late_buyer")
        self.assertIsNone(out["trades"][0]["buyer_sold_before_exit"])


if __name__ == "__main__":
    unittest.main()
