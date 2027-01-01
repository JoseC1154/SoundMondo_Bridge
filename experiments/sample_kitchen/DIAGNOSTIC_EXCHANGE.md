<!-- FILE: experiments/sample_kitchen/DIAGNOSTIC_EXCHANGE.md -->
# Manual Sample Kitchen diagnostic exchange

Only the pinned synthetic FC mono and FR stereo maps qualify. No general
recordings, file paths, shell arguments or approval tokens travel from
the browser to an execution service. The operator moves a small JSON file
and approves a specific real conversion locally in Linux. The browser has
no converter endpoint. **Rehearse once** remains a simulation.

## Procedure

1. Prepare the trusted [Linux proof kit](DIAGNOSTIC_WORKER.md) including
   the two original ZIPs, verified converter and SK_DIAGNOSTIC_HOME. Use
   one private home throughout. Keep browser and Linux clocks accurate.
2. In local Designer → Sample Kitchen assign all nine original fixture WAVs
   extracted from the chosen [pinned archive](MOSS.md) to their matching
   roots and strikes. Select mono or explicitly select stereo, choose Local
   Linux and check originals locally. An exact ZIP hash match reveals
   **Save local diagnostic request**. Other maps retain ordinary portable
   export and rehearsal. No request is offered for remote placement.
3. Save the metadata JSON once. Leave this map and panel unchanged. Place
   the file under its exact UUID.json basename in the private kit root
   without replacing any file. It must be owned by the operator, regular,
   single-link and protected against writes by others. From the trusted
   checkout use the displayed command. Compare the printed request SHA-256
   with the browser and review the full worker destination, input/output
   hashes and profile. A mismatch means stop. Type the exact APPROVE line
   only to run this one real conversion. Cancellation requires a new request.
4. After successful completion select receipt.json and SK_Nine.X7L from
   that new proof directory. Copy the **comparison ticket** from the final
   terminal line, separate from the approval challenge. Click **Check
   returned files locally**. The browser compares the receipt bytes with
   that ticket, checks the exact request digest and profile, and measures
   the selected X7L size and SHA-256 against its own pins. It reports only
   byte agreement. No playback, loading, installation or user bank update
   happens.

## Contract and trust limits

The wire format is canonical two-space indented ASCII JSON with LF and a
final newline. Request and receipt are bounded to 4096 bytes. Extra keys,
alternate representations, paths, duplicate keys and mismatched identities
fail closed. The sk-diagnostic-request/1 document fixes the local placement,
capability, ZIP hash, expected result hash, create-only destination policy
and basename. execution_authorized must be false. Its v4 UUID is consumed
via exclusive creation and fsync before preparing the worker. The request
is reread after the operator responds. The browser's ten-minute start
window is checked against Linux wall time at intake and approval. The
worker independently applies its 120-second dual-clock deadlines through
output release. An already completed result can be checked after expiry.

The operator approves the digest of sk-local-approval/1 containing both
request SHA-256 and the worker review digest. The worker uses its existing
spent marker, pinned inputs and runtime, and performs its full reverse
checks. Only after worker success and a separate output reread is a
path-free sk-diagnostic-receipt/1 created exclusively. It records the
approval digest, request digest, profile, policy, output name, size,
SHA-256 and playback_verified=false. The comparison ticket is the SHA-256
of those exact receipt bytes. A failed or interrupted exchange can leave
a spent marker, scratch, library or receipt. Inspect the directory first.
Never overwrite the result or reuse the request.

Changing the map or review clears the browser's pending check. This cannot
revoke an exported file. A copy in a different home cannot reuse a worker
approval but can ask for a fresh one. No persisted browser state, global
replay ledger or cryptographic signer exists. The operator must compare
against the trusted terminal. Anyone with the pinned results can assemble
matching data. Byte agreement cannot prove freshness or who ran the job.

## Recheck

Run `python3 -B -m unittest experiments.sample_kitchen.test_diagnostic_exchange`
for non-executing negative checks. With the isolated kit prepared, run
`SK_RUN_EXCHANGE=yes node --test --test-name-pattern='manual handoff' test_conversion_plan.cjs`.
Only this opt-in harness supplies test approvals for both pinned fixtures.
It uses the actual analyzer and browser handlers under a simulated DOM,
calls the real Linux CLI, verifies both returned outputs and checks adverse
cases. Each run leaves its own request, claim and proof files.
