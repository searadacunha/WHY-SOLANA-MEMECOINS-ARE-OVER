"""Correct the post-buy sale window without editing the frozen v1 simulator."""

import paper

base_replay = paper.replay


def replay(events, quotes, nomination, manifest, config, rule):
    result = base_replay(events, quotes, nomination, manifest, config, rule)
    by_id = {event["id"]: event for event in events}
    for trade in result["trades"]:
        if rule != "late_buyer" or trade["status"] != "closed":
            continue
        event = by_id[trade["event_id"]]
        followup = event.get("buyer_followup")
        bought = event["features"]["buyer_buy_at"]["value"]
        observed = [] if followup is None else [sale for sale in followup["sales"]
                                               if bought < sale["event_at"] <= trade["exit_at"]]
        complete = (followup is not None and followup["complete"] is True
                    and followup.get("observed_from") is not None
                    and paper.finite(followup["observed_from"]) <= bought
                    and followup["observed_through"] >= trade["exit_at"])
        before = any(sale["event_at"] < trade["entry_at"] for sale in observed)
        during = any(sale["event_at"] >= trade["entry_at"] for sale in observed)
        trade["buyer_sold_before_entry"] = before if before or complete else None
        trade["buyer_sold_during_position"] = during if during or complete else None
        trade["buyer_sold_before_exit"] = bool(observed) if observed or complete else None
        trade["observed_buyer_sales_before_exit"] = observed
    result["followup_version"] = 2
    return result


if __name__ == "__main__":
    paper.replay = replay
    paper.main()
