<!-- FILE: experiments/sample_kitchen/CAPTURE_RECEIPTS.md -->
# Offline diagnostic import receipts

One-way handoff from a private [FH rehearsal](AUTO_SAMPLER.md) to read-only
[FJ PCM screening](CAPTURE_VALIDATION.md). No acquisition, export, hardware
operation or permission is granted. Use only authorized original diagnostic
tones. Existing FH snapshots must have no validated rows. FM reads their
entire chain and appends separate import records. Once the first import
record exists, FH deliberately refuses further saves here. Continue with FM.
Never delete records to switch modes.

## Reproducible CLI smoke test

Run in Bash from the repo root with Python 3.10+, NumPy and a trusted local
POSIX filesystem supporting flock, directory fsync and hard links. This
example creates a fresh 0700 session directory and pipes the pinned synthetic
probe directly to stdin. Keep command output and any WAVs outside the session.

```bash
set -euo pipefail
dir="$PWD/experiments/sample_kitchen"
tool="$dir/capture_receipts.py"
cd "$(mktemp -d)"
get() { python3 -c 'import json,sys; print(json.load(sys.stdin)[sys.argv[1]])' "$1"; }
token() { python3 -c 'import json,sys; print(json.load(sys.stdin)["takes"][4]["token"])'; }
initial=$(python3 -B "$dir/auto_sampler.py" init --save </dev/null)
slot=$(token <<<"$initial")
started=$(python3 -B "$dir/auto_sampler.py" start "$slot" --save <<<"$initial")
head=$(get revision <<<"$started")
probe() { python3 -B -c 'import sys; sys.path.insert(0,sys.argv[1]); import proof; sys.stdout.buffer.write(proof.signal())' "$dir"; }
opts=(--token "$slot" --root 60 --velocity 80 --authorized --expected-sha256 2aa3294fe15ad4dd58a4d24ca28ad8a180da15fa69bad82901caa91ef45e5793)
result=$(probe | python3 -B "$tool" submit --head "$head" "${opts[@]}")
head=$(get head <<<"$result")
probe | python3 -B "$tool" verify --head "$head" "${opts[@]}"
```

For another take choose its token in the latest returned rehearsal.takes.
Use the same declaration and independently pinned original WAV SHA-256 for
submission and later verification. Use stdin redirection from the original
instead of the probe function. No filenames are taken from receipts.

## Contract

- The initial trusted head is the latest saved FH revision. Supply that value
  independently. After every write retain the returned head (SHA-256 of the
  complete canonical record) outside the session in trusted caller state.
  Never derive the trusted head from files under review. A stale head or a
  token from a different plan or attempt fails. Identically configured runs
  have deterministic tokens, so keep their state and directories separate.
- FM accepts only the default nine centers and exact default FH timings,
  including overhead, with the declared FH rate, channels and bits. FJ
  validates the two-second WAV header and actual samples. The recording
  state represents a mock reservation. No real audio is recorded.
- Use start, cancel or retry with --head and --token only. Start reserves a
  pending take. Submit requires that exact active attempt. A pcm_pass closes
  it via FH mock-pass, leaving audio_validated false. Rejected or uncertain
  PCM produces an immutable failed-attempt receipt and exit 1. Save its
  returned head even on exit 1. Retry the failed or cancelled token, then
  start its newly returned token. FH allows three attempts per take.
  A truncated, malformed or mismatched input produces no analysis receipt.
  Cancel and retry if abandoning that reservation.
- Verify re-runs FJ against supplied bytes for a previous submission under
  the current head and compares the complete report. Exit 0 means successful
  transition or passing diagnostic. Exit 1 on verify means a reproduced
  nonpassing result. Neither permits acquisition or export. Do not infer
  that an absent or stale result passed.
- Exit 2 means invalid request, busy directory or uncertain I/O. If a write
  may have completed, repeat that exact request with its previous head and
  --recover. This only reads and compares the last record, including fresh
  analysis on submit. No match means stop and inspect. Unexpected entries,
  interrupted temporary links, permissions other than 0400 on records,
  gaps and malformed history block continuation. Preserve everything.
- At most 72 combined events. Each import consumes one FH transition.
  Canonical receipts bind the preceding head, profile, attempt, before/after
  revisions and measurements. Exact PCM repeats within this chain are refused
  even after a failed screen. This does not detect edits, gain changes or
  cross-session reuse. The journal stores no WAV. Ordinary replay checks
  integrity against the caller pin and does not remeasure earlier originals.
  Use verify with each original for that evidence. Keep the analyzer version
  and runtime fixed for exact numeric replay.

The service trusts the operator, private directory and prior head. Read-only
mode and create-only publication prevent normal overwrites, not deliberate
tampering by the owner. Hashes are not signatures. No authenticated identity,
freshness, strike velocity, routing or live playback is established. Future
capture needs independent session identity, source authorization, device
attestation and protected state. No normalization or waveform edits.

Run `python3 -B -m unittest experiments.sample_kitchen.test_capture_receipts`
from the repository root for the synthetic regression suite.
