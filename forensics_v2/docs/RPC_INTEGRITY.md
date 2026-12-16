# RPC history and credit integrity

The two history readers check both saved and incoming pages before treating a
walk as complete. A duplicate signature raises `RpcError`. Dropping duplicates
would hide the possibility of a missing page. Two instructions in one
transaction may still describe distinct movements.

* [Helius full history](https://www.helius.dev/docs/rpc/gettransactionsforaddress)
  uses ascending `(slot, transactionIndex)`. Each pair must increase strictly.
  The RPC client rejects missing indices, repeated pagination tokens, and
  transaction bodies that disagree with the requested signature or saved slot.
* [Solana signature history](https://solana.com/docs/rpc/http/getsignaturesforaddress)
  uses descending slots. Distinct signatures in one slot are valid here.
  A block timestamp alone cannot resolve their order.
* Appends check the previously read byte count under a lock. If another reader
  appended first, resume from the saved checkpoint. A rejected incoming page
  leaves previous pages in place. If an existing checkpoint fails validation,
  preserve it for review and use a separate working copy for reconstruction.

These are consistency checks. They do not authenticate the RPC provider, verify
cryptographic signatures, establish common control or prove exhaustive coverage.

## Credit counter

The counter remains a decimal integer. Each process locks the sibling
`credits.lock`, writes a temporary file beside the counter, flushes it, then
replaces the counter atomically. An empty or malformed existing file stops new
requests until usage is reconciled. A missing file starts a new counter.

Roll out all workers sharing a counter together after the previous workers
finish. Older versions lock the counter itself and therefore cannot serialize
updates with the sibling lock. Leave the lock file in place. The budget counts
reservations before requests and can exceed actual provider billing.

## Offline regression tests

Run `python -m pytest -q forensics_v2/tests/test_rpc.py` from the repository root.
The tests use scripted replies and temporary storage. They cover overlap within
a walk and across restarts, concurrent writers, one-slot ordering, mismatched
responses, and write failures after 99 of 100 credits have been reserved.
They do not estimate the frequency of these conditions in historical data.
