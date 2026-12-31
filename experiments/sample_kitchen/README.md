<!-- FILE: experiments/sample_kitchen/README.md -->
# Sample Kitchen · offline one-cell proof

Use CPython 3.10+ on a local POSIX filesystem with hard links. From the repo root:

```sh
tool="$PWD/experiments/sample_kitchen/proof.py"
python3 -B -m unittest experiments.sample_kitchen.test_proof
job=$(mktemp -d)
cd "$job"
python3 -B "$tool" generate --allow-fixture
python3 -B "$tool" import --allow-fixture
python3 -B "$tool" import --allow-fixture
python3 -B "$tool" grid
```

Keep the private directory for retries. To check the supplied WAV, place
the unmodified file named SK-C4.wav in the empty job before generate.
Generation creates or verifies that file and the exact canonical manifest.
Only the pinned original test tone is permitted. Velocity 80 is a plan
label. This mathematical sine has no performance or routing provenance.
The pitch check uses positive zero crossings in the 0.3–1.1 s hold and
is specific to this signal. No gain adjustment, playback or device access.

Import writes a byte-identical read-only original before the separate
receipt. Retry rechecks source, plan and existing outputs. A stopped job
with only a complete original resumes without replacing it. Any mismatch
requires investigation. Grid prints nine planned cells only.

Use one trusted writer in an owner-only, unsynced directory. Read-only
files plus hash checks protect against accidental edits. The owner can
still remove files. Hard-link publication prevents replacement but does
not guarantee power-loss recovery. A crash during linking may leave an
extra temporary link and cause safe refusal. Start a fresh private job
if the directory is suspect. No automatic cleanup or recovery of damaged
files. Differences in platform math that change any byte fail the pin.
