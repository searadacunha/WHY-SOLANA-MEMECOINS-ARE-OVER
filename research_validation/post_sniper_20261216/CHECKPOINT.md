# Restart and review checkpoint

Run `post-sniper-20261216T135959Z`, schema `wsmo-post-sniper-handoff/1`.
Branch `research/post-sniper-prospective-20261216`, based on PR #27 at
`4686709751db666562bf4e20186219b668761ecf`. Analysis code commit:
`00bd578b967661a3367a556302de4ca33625dac3`. Delivery commit before the final
report: `d43b6f015a52b9b65e4eaf343702c9040b01fba9`. Subsequent commits contain
review, accounting and reproduction evidence; consult `git log` for final HEAD.

Start with `results.md`, `analysis_plan.md`, `PROTOCOL.lock`, `handoff.json`,
`audit/FINAL_REVIEW.md` and `audit/REGRESSION_REPLAYS.md`. Historical studies,
their README files and input bytes are unchanged. The supplementary amendments
are at repository root `amendements/`, referenced by this study's lock.

## Checks from the repository root

These commands are read-only or run synthetic fixtures. They do not collect:

```sh
python3 -B -m unittest discover -s research_validation/post_sniper_20261216 -p 'test_*.py'
python3 -B research_validation/post_sniper_20261216/code/verify_witness.py
python3 ~/.claude/skills/etude-gelee/scripts/gel.py verifier research_validation/post_sniper_20261216
python3 ~/.claude/skills/etude-gelee/scripts/registre.py compter research_validation/post_sniper_20261216
```

The strict witness check uses the original Mac's external registry witness; it
will correctly fail in an unrelated clone without that witness. Do not repair,
invent or transplant a witness to obtain a PASS. The lock and committed ledger
remain independently inspectable. A full `pytest research_validation` also
recalculates historical outcomes; log those additional explorations or use the
isolated reproduction tool. Do not present an unlogged rerun as a new test.

The historical output refuses overwrites. Reproduce in two fresh copies, with
isolated HOME and no registry appends, using the existing local skill:

```sh
python3 ~/.local/lib/disk-guard/diskguard.py check --need 4G
python3 ~/.local/lib/disk-guard/diskguard.py run --need 4G -- \
  python3 ~/.claude/skills/etude-gelee/scripts/repro.py \
  research_validation/post_sniper_20261216 \
  --commande 'python3 -B code/ana_history.py' \
  --sorties derived/history.json --fois 2
```

Commit the study first. Do not write reports, logs or other files inside the
original study while this check runs: it watches the entire original tree.
The command has no RPC dependency. The tool removes only its own disposable
copies after completion. No external installer is needed.

## Prospective state and next action

Status: `NO_EDGE_VALIDATED`, `BLOCKED_DATA_AND_ADAPTER`. Zero observed prospective
trades, zero RPC attempts/credits, no signing, no new paid service. No persistent
process was started. `collector_request.json` is the full coverage specification.
Final review found PR #30's delivered collector at `~/.local/state/solana-collector`,
distinct from the unfinished observatory path inspected earlier. Seventeen
bounded history requests were accepted in its shared queue and each returned
`WAITING_CACHE` after one cache-only attempt. See `collector_receipt.json` for
the verified snapshot, exact period, code SHA and hashes. No new observations
were obtained. The launch census and quote requirements remain unsupported.

Use the sole collector delivered in PR #30; never create a second quota or
collector. Its live-budget migration is still blocked. Have it supply the requested future launch census, receipt times,
coverage and exact-amount entry/exit quotes. Complete the raw adapter, matching,
causal nominee selector and terminal inference in a new version, with synthetic
null/medium/strong power tests and independent audits. Only then seal a separate
prospective activation before its test observations. A reserves the next
operations of its nominated group; B also excludes development funding networks.
Do not treat this historical panel as independent again.

The frozen A nomination pins session 3's `out` snapshot available at 14:10:56 UTC.
Session 3 subsequently published its `results` snapshot available at 14:13:00 UTC,
with different artifact hashes and the same 17 members. The original source
version remains the nomination's provenance; it was selected at 14:16:41 UTC.
No frozen nomination has been rewritten to pretend it used a later file.
Membership is an observation set, not verified common ownership.

Use `code/paper_followup_v2.py` for future synthetic late-buyer fixtures. The
frozen v1 has a known narrower sale window. Both entry points intentionally
reject real manifests, including manifests that merely claim complete coverage.
The separate audit mentioned in the task was not found; its conclusions are
not inferred from other documents.
