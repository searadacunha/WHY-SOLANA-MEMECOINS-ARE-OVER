# Additive implementation correction: buyer sale follow-up

Date: 16 December 2026. `resultats_vus: non` for this new study at writing.
The historical calculation was running; no historical output had been opened.

The independent silent-failure review found that frozen paper v1 labelled sales
"before exit" but counted only sales after our own entry. The registered question
also concerns the buyer's intervening sales after its purchase, during our delay.
This is a measurement bug, not a change of hypothesis, threshold, cohort or exit.

Preserve v1 and every historical file. Add `paper_followup_v2.py`, importing v1
and correcting only the post-buy outcome window, with explicit before-entry and
during-position fields. No observed sale with incomplete coverage is reported as
absence; negative findings require coverage beginning by the buyer purchase.
It inherits the strict refusal of real paper data. No nominee, rule, budget or
entry/exit decision changes. Use this new entry point for synthetic follow-up.

Two regression tests cover an intervening sale and missing lookback coverage.
The existing full controls remain applicable to the inherited calculations;
the additive controls report records the full synthetic test suite again before
the new files are added to the freeze. This mechanical correction implements the
owner's already specified question; it does not amend the research method.
