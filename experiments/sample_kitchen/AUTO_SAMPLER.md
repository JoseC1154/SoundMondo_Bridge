<!-- FILE: experiments/sample_kitchen/AUTO_SAMPLER.md -->
# Auto Sampler offline rehearsal

This CLI plans nine takes and exercises checkpoint recovery without audio
devices, MIDI, file import, playback or a converter. Every status is scoped to
the rehearsal. Even nine validated rows leave audio_validated, normalization,
capture_authorized and export_authorized false.

## Try an interruption

From the repository root, use a new private working directory on a trusted
local POSIX filesystem with hard links, directory flock and fsync. Keep the
directory owner-only (0700), dedicated to this rehearsal and otherwise empty. Python 3.10+ needs no packages.

```sh
tool="$PWD/experiments/sample_kitchen/auto_sampler.py"
scratch=$(mktemp -d)
cd "$scratch" || exit
python3 -B "$tool" init --save </dev/null
token() { python3 -c 'import json,sys; print(json.load(sys.stdin)["takes"][4]["token"])' < "$1"; }
python3 -B "$tool" start "$(token auto-00.json)" --save <auto-00.json
# Simulate a stopped process. Resume from the latest saved checkpoint.
python3 -B "$tool" resume --save <auto-01.json
python3 -B "$tool" retry "$(token auto-02.json)" --save <auto-02.json
python3 -B "$tool" start "$(token auto-03.json)" --save <auto-03.json
python3 -B "$tool" fixture "$(token auto-04.json)" --save <auto-04.json
python3 -B "$tool" status <auto-05.json
```

Each invocation reads at most 32 KiB plus one overflow byte and returns JSON.
Use stdout only by omitting --save. With --save, init creates auto-00.json.
Every saved action, including idle resume, takes a nonblocking exclusive
directory lock. It requires exactly the contiguous checkpoints from zero
through the supplied latest snapshot. Each must be a single-link regular
file owned by the caller with mode 0400. The CLI replays the events and
checks the exact saved bytes at every step. Stale input, a gap, conflicting
history, unrelated files or a busy lock stops the operation. Each new
checkpoint is linked atomically without replacement. Idle resume appends
nothing. Status checks stdin only and rejects --save. Spell --save in full.

After a crash, resume from the highest numbered checkpoint. Stop on any
error and inspect before retrying, since publication may have finished
before a crash or output failure. Preserve an inconsistent directory for
review. There is no automatic repair. Locks cover cooperating instances
only. External edits during a run, deletion of an entire suffix, deliberate
rollback and power-loss recovery are outside this prototype's guarantees.

The checkpoint replays the history and compares all derived fields including
its revision digest. Plan and attempt IDs are deterministic across identical
runs. They cannot authenticate evidence, detect deliberate history replacement
or prevent replay of an old standalone snapshot. Use the current token after
every retry. One pending take can start while idle. Cancel pending or recording
takes, fail recording takes, retry failed/cancelled takes explicitly up to
three total attempts per slot. Resume turns recording into failed/interrupted
and preserves all other rows. Validated attempts are closed. Up to 72 events.

## Configuration and evidence

Pass a complete JSON object to init to override the empty-input default.

```json
{"notes":[48,60,72],"velocities":[40,80,120],"rate":44100,"bits":16,"channels":1,
 "timing_ms":{"pre":100,"hold":1100,"release":700,"post":100,"overhead":500}}
```

Three increasing integer centers per axis (1–127 per resources.py).
Midpoint splits cover first to last key and velocities 1–127. The default
matches designer_lab.js. Other centers are hypothetical and cannot change
the published project map. Mono/stereo integer PCM16/24 at 44100 or 48000.
Each interval is 0–60000 integer ms. Hold is at least 200 ms. Pre + hold +
estimated release tail + post is at most 30000 ms. Round up total frames
once per take. Add overhead only to scheduling. Default plan totals 22.5 s
including overhead and 1,587,996 bytes with 44-byte WAV headers and RIFF
padding. Worst estimates allow three full attempts each (at most 233,281,188
WAV bytes and 2430 s across all settings). Excludes metadata, monitoring,
operator pauses, disk allocation and checkpoints. Unknown hardware budgets
stay visible. Tail length and silence are not measured.

- mock-pass simulates a successful adapter response without PCM or filename
  input. It records mock-only and cannot qualify real audio.
- fixture regenerates the existing pinned two-second synthetic C4 signal
  in memory on each replay for the default 60/80 slot only. proof.inspect
  checks PCM, pitch, levels and lead/tail. Velocity is a declaration.
- Future real acquisition requires separate authorization, immutable unique
  session and attempt storage, provenance and rights, matching timed format,
  raw PCM hash, clipping, silence, stable pitch, duplicate and tail checks,
  and fresh revalidation on restore. Never normalize individual layers.
  Round robin, pedal and aftertouch are deferred dimensions. No map handoff.

Run from the root with
`python3 -B -m unittest experiments.sample_kitchen.test_auto_sampler`.
