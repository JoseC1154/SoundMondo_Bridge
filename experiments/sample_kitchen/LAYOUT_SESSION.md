<!-- FILE: experiments/sample_kitchen/LAYOUT_SESSION.md -->
# Variable-duration Auto Sampler rehearsal

Offline Python 3.11+ on Linux. This adapter uses [Sample Kitchen layout](SAMPLE_LAYOUT.md)
inputs, [resource estimates](RESOURCES.md) and the [3×3 rehearsal](AUTO_SAMPLER.md)
transition rules. It never opens WAVs or starts a recorder. All progress is
simulated. A completed rehearsal grants no audio validation or export rights.

## Plan

From the repository root, set an absolute path to the script. These commands
use standard input and output. The plan is a report, never checkpoint input.

```sh
tool="$PWD/experiments/sample_kitchen/layout_session.py"
python3 -B "$tool" profile 88x6 | python3 -B "$tool" plan
python3 -B -m unittest experiments.sample_kitchen.test_layout_session
node --test test_sample_layout.cjs
```

For custom plans use the exact JSON input to `sample_layout.plan` with
`count:null`. A declared count cannot establish which takes were completed.
The adapter starts with one uniform recording band and 500 ms setup per take.
Edit the resulting configuration before running `plan` or `init`.

```sh
echo '{"low":21,"high":108,"roots":[24,48,72,96],"strikes":[30,80,120],"rate":44100,"channels":2,"bits":24,"batch":9,"ms":2000,"count":null}' | python3 -B "$tool" adapt
```

Profiles use four illustrative inclusive timing bands, independent of key
mapping boundaries. The sampled root selects its duration. For example, a
root at 44 retains its full nearest-root zone even if that extends past 44.
MIDI 21–44 records 24 s, 45–68 records 14 s, 69–92 records 7 s and 93–108
records 3 s. Every take includes an additional 2 s unrecorded release gap
(including the last), zero extra setup and a single stereo PCM24 44.1 kHz
master. Recording duration includes any tail to retain. No separate key-off
sample is assumed. These times are planning choices, not measured decays.

| Guide | Takes | Raw PCM bytes | Plain WAV bytes | One pass |
|---|---:|---:|---:|---:|
| 15x3 | 45 | 150,028,200 | 150,030,180 | 10m 57s |
| 30x6 | 180 | 600,112,800 | 600,120,720 | 43m 48s |
| 88x6 | 528 | 1,790,812,800 | 1,790,836,032 | 2h 10m 24s |
| 88x12 | 1,056 | 3,581,625,600 | 3,581,672,064 | 4h 20m 48s |

Disk estimates use packed PCM plus 44 bytes and odd-byte padding per WAV.
They exclude filesystem allocation, checkpoints, processing copies and
library overhead. Hardware memory, device limits and actual capture time
remain unknown. There is no downconversion or velocity normalization.

The exact schema is emitted by `profile`. Use MIDI 1–127, at most 88 roots
and 12 strikes, each strictly increasing. Nearest-center ties go lower.
Batch size is 1–1,056, planning only. Bands must partition the selected
range in order with at least one root each. Use integer record_ms 200–30000,
release_gap_ms and setup_ms 0–30000 each. Offsets are nominal milliseconds
before retries. Round recorded frames up independently per take, excluding
gaps. Accept only 44100/48000 Hz, PCM16/24 and mono/stereo. Input ≤16 KiB.
The deterministic plan ID covers all configuration fields. A take is
identified by that plan ID and its stable nNNN-vVVV slot.

## Start or resume a simulation

Use a fresh local directory on a trusted filesystem with locking and hard
links. Keep any configuration and saved reports outside that directory.

```sh
session=$(mktemp -d)
cd "$session" || exit 1
python3 -B "$tool" profile 88x6 | python3 -B "$tool" init
python3 -B "$tool" status
```

Use the latest printed revision and token as arguments, replacing the shell
variables below. The revision changes on every append. The token changes
when a retry or new slot starts. Status includes the active slot and attempt.

```sh
python3 -B "$tool" start "$REVISION" "$TOKEN"
# After an interruption, use the revision from start or status.
python3 -B "$tool" resume "$REVISION"
# After failure or cancellation, use the updated revision and current token.
python3 -B "$tool" retry "$REVISION" "$TOKEN"
```

Only the first unfinished slot can advance. Use start then mock-pass or fail.
Cancel is allowed pending or active. Resume marks an active simulation
interrupted and otherwise leaves the journal untouched. Retry returns that
same slot to pending with a fresh attempt. Three attempts maximum. An
exhausted session stays blocked. Remaining estimates include the full active
or failed slot as hypothetical work. Started-attempt budget counts every
start at full duration. Neither is elapsed wall time.

Each session gets a fresh nonce. Each mutation locks the private 0700
directory, checks every 0400 single-link record in order and requires the
current head digest. Records are create-only and linked after file sync,
then the directory is synced. Up to 8,448 events plus the initial config.
A history gap, invalid transition, leftover crash file or unrelated entry
stops replay. Do not remove records to force recovery. Preserve the directory
and start a new rehearsal if integrity is uncertain. A cleanly saved start
can be recovered with resume. A lost response requires checking status first.
Keep a trusted copy of the latest revision outside the directory to detect
rollback. Hashes cannot authenticate provenance or prevent a same-user
rewrite or replacement of an entire valid journal. No web or device adapter.
