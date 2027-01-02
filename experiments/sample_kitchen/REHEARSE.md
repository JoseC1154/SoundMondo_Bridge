<!-- FILE: experiments/sample_kitchen/REHEARSE.md -->
# Supervised recovery rehearsal

This offline exercise generates one original mathematical test tone at a
time. It never accepts a recording, imported receipt or live session. A
diagnostic match alone leaves the take awaiting a simulation decision.
Only an explicit simulated acceptance advances the mock cursor. There is
no playback, MIDI, assignment, device or export operation.

Use Linux, Python 3.11+, the existing NumPy environment, a trusted local
filesystem supporting directory flock, O_TMPFILE, /proc/self/fd links and
fsync. Use a new empty private directory per exercise. Keep TMPDIR and
saved command output outside that directory. Run one command per process.
From the repository root:

```sh
export PYTHONPATH="$PWD" OPENBLAS_NUM_THREADS=1
tool=experiments.sample_kitchen.rehearse
work=$(mktemp -d)
cd "$work" || exit 1
python3 -B -P -m "$tool" init --profile nine
python3 -B -P -m "$tool" status
```

Use **nine** for MIDI roots 48/60/72 × declared strikes 40/80/120,
1.2 seconds each, 44.1 kHz stereo PCM16. Use **pair** in a different new
directory for low C (MIDI 24, 24 s) then MIDI 96 (3 s), both at strike 80,
44.1 kHz stereo PCM24. The simulated layout includes a 2 s unrecorded gap.
There is no real-time wait. The amplitude varies by strike and attempt,
which cannot prove freshness, actual velocity or source identity.

## Review and retry

Replace HEAD with the latest independently retained head and RECEIPT with
review.receipt_sha256 from the staged result. Update both after each stage
and HEAD after every decision. A stale value is refused.

```sh
python3 -B -P -m "$tool" stage --head "$HEAD" --signal reversed
# Inspect the rejection before explicitly closing the failed attempt.
python3 -B -P -m "$tool" simulate-reject --head "$HEAD" --receipt-sha256 "$RECEIPT"
python3 -B -P -m "$tool" stage --head "$HEAD" --signal decay
# Inspect the new diagnostic_match and use its own receipt and head.
python3 -B -P -m "$tool" simulate-accept --head "$HEAD" --receipt-sha256 "$RECEIPT"
```

The other fault controls are wrong-note and silence. After rejection the
next stage spends a new attempt on the same slot. Three unsuccessful
attempts stop the exercise. Rejecting a match is allowed. An old decision,
stale token or altered receipt never spends an attempt. A substituted
stored WAV or damaged history stops replay. Preserve the directory and
restart separately rather than editing records or skipping evidence.

## Recovery and limits

Each operation holds a nonblocking directory lock and reconstructs a
disposable [layout session](LAYOUT_SESSION.md) in private temporary storage.
It regenerates every prior WAV and reruns the unmodified [PCM check](LAYOUT_RECEIPT.md)
against that attempt, comparing every byte before continuing. Keep the
same numerical environment. A different math library may change exact
measurements and halt replay. The CLI changes directory temporarily and
is unsuitable for threaded in-process callers.

The durable directory contains only contiguous owner-only 0400 records.
Record zero identifies the profile and random simulation. Each stage
contains one canonical JSON line followed by the original WAV bytes. The
embedded receipt hash covers the full canonical receipt including its
newline. A separate decision record binds the preceding record digest,
attempt token, WAV and receipt hashes. Each new head hashes the complete
record. Files are linked create-only after flushing. A crash before linking
leaves no visible partial record. After losing a reply, run status first.
Check the head against your retained history and review any pending take.
A completed decision needs no second submission. A full rollback or a
rewritten chain cannot be authenticated by local hashes alone. Trust the
private directory and exclude unrelated writers.

Maximum 55 records, at most 27 WAVs in nine or six in pair. The largest
single WAV is 6,350,444 bytes. The pair stores at most 21,432,864 WAV bytes.
No outputs are interpreted as validated real captures. From the repository
root run `OPENBLAS_NUM_THREADS=1 python3 -B -m unittest -v experiments.sample_kitchen.test_rehearse`.
