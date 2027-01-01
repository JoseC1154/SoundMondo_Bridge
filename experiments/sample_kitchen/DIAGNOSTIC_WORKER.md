<!-- FILE: experiments/sample_kitchen/DIAGNOSTIC_WORKER.md -->
# Two-fixture Linux conversion proof

This standalone CLI actually runs ConvertWithMoss. It accepts **only** the
synthetic [FC mono and FR stereo ZIPs](MOSS.md) pinned in moss.py.
There is no web hook, remote placement, recorder, playback, installer or
Yamaha transfer. The browser and [FT model](CONVERSION_PLAN.md) still
rehearse only. A browser approval cannot start this CLI.

## Controlled test

Use a dedicated, offline Linux x86-64 account, Python 3.11+, trusted checkout
and a new private absolute directory on a local filesystem supporting exclusive
creation, hard links and directory fsync. Keep the directory and all
ancestors stable. Use no symlinks in the path. Keep the working directory
and Python imports under operator control. Do not run as root.

Use previously approved fixtures and an independently trusted official
ConvertWithMoss 22.2.0 Linux amd64 package. Follow [the pilot's license
and environment precautions](MOSS.md). From the checkout root, with
DEB, FC_ZIP and FR_ZIP set by the operator, run in a fresh shell:

```sh
set -eu
export SK_DIAGNOSTIC_HOME="$(mktemp -d)"
test "$(sha256sum < "$DEB" | cut -d' ' -f1)" = b68906afb017d009f5606b1838f1d9686db50f1722292afa4a52df8a2bd43efe
dpkg-deb -x "$DEB" "$SK_DIAGNOSTIC_HOME/pkg"
cp "$FC_ZIP" "$SK_DIAGNOSTIC_HOME/mono.zip"
cp "$FR_ZIP" "$SK_DIAGNOSTIC_HOME/stereo.zip"
python3 -B -m experiments.sample_kitchen.diagnostic_worker mono
python3 -B -m experiments.sample_kitchen.diagnostic_worker stereo
```

Read the printed review, including SHA-256, output directory, profile and
expected result. Enter the exact displayed APPROVE line once for that job
or interrupt. No path, command, additional converter flag, digest override
or alternate format can be selected through the job. SK_DIAGNOSTIC_HOME
is trusted deployment configuration. Each approval includes the FT
local-linux-preview binding, a distinct ticket directory and its filesystem
identity, exact destination, launcher and runtime pins, and two deadlines.
Here the FT label describes the internal review. The outer CLI digest
approves actual execution on this Linux host. The clock budget is 120 seconds
through the final receipt decision. Both the monotonic clock and Linux
CLOCK_BOOTTIME (including suspend) must still be strictly before their
deadlines immediately before linking and again after the final link and
directory fsync. A slow operation may return later. If either deadline
has been reached at that final check, the worker withholds success.
The existing per-process limits still apply.

The package tree pin covers sorted relative names, file content digests,
directory entries and literal links without following them. Check it before
review and again before launch. The operating system, dynamic loader and
third-party process remain trusted. This proof provides no network sandbox,
caller authentication, same-user tamper protection or hostile filesystem
protection. Keep network isolation external to the worker.

## Evidence and failure handling

Each proof directory contains a read-only review.json. Before invoking the
converter, exclusive creation and fsync of spent claims that ticket. Even a
partial marker blocks retry. No receipt can be reloaded as an executable job.
Cancellation, wrong consent, failure or a crash require a fresh review.
Never delete a marker to recover a failed run. Keep the directory for audit.
A hard kill can leave private scratch or a running child. Inspect it separately.
An interruption or expiry during the final link or directory sync can
leave the complete create-only output without a success receipt. The ticket
remains spent. The worker never automatically removes or overwrites that
output. File presence alone is insufficient evidence of timely completion.

FD/FR check the original WAVs, canonical map, nine mono or eighteen ordered
stereo blocks and both reverse SFZ profiles. The worker verifies the pinned
result again through FT and rechecks the original ZIP before releasing a new
SK_Nine.X7L. Only a successful return prints the JSON result. Matching hashes
prove byte agreement for these diagnostics. Both reverse reads use the same
converter. No inference about actual playback, installation, native Y2L,
audio provenance or other samples is justified.

Run the negative tests with
`python3 -B -m unittest experiments.sample_kitchen.test_diagnostic_worker.Boundary`.
They use placeholders and simulated failures. In the isolated kit only,
`SK_RUN_PINNED=yes python3 -B -m unittest experiments.sample_kitchen.test_diagnostic_worker`
also issues **four genuine CLI jobs**. The test harness checks each printed
review and supplies its own per-job approval for these synthetic fixtures.
This leaves four separate outputs. No converter is bundled.
