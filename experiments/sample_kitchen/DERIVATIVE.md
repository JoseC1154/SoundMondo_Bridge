<!-- FILE: experiments/sample_kitchen/DERIVATIVE.md -->
# Sample Kitchen · C4 derivative proof

Use the [M1](README.md) trusted single-writer local POSIX scratch setup.
From the repository root with CPython 3.10+ run the following commands.

```sh
python3 -B -m unittest experiments.sample_kitchen.test_derivative experiments.sample_kitchen.test_proof
kit="$PWD/experiments/sample_kitchen"
job=$(mktemp -d)
cd "$job"
python3 -B "$kit/proof.py" generate --allow-fixture
python3 -B "$kit/proof.py" import --allow-fixture
python3 -B "$kit/derivative.py" --allow-fixture
python3 -B "$kit/derivative.py" --allow-fixture
```

Use only the pinned M1 sine diagnostic. The derivative command takes no
paths. It checks the job directory (0700), source, canonical plan,
owner-only read-only original and acceptance receipt. It publishes a
distinct 0400 WAV then a 0400 canonical JSON manifest with source, receipt,
recipe and output identities. A complete exact WAV alone can resume.
A manifest without its matching WAV, changed files, unexpected permissions
on protected entries or links stop the job. Never trust the manifest alone.
Retry the command to revalidate. Use a fresh directory after damage.
As in M1, this assumes a trusted owner, no concurrent writers and local
hard-link support. It cannot ensure crash durability or prevent owner edits.

The recipe keeps source frames [3528, 84672) at 44100 Hz mono PCM16.
Both original 4410-frame silent margins must be zero. Each retained margin
contains 882 zero frames. A 220-frame linear edge guard runs entirely in
these zeros, so it has no audible effect. Any nonzero sample change fails
the exact zero-padding reconstruction check. No threshold trimming,
normalization, resampling or independent layer gain is applied.

Expected trim-C4-v1.wav has 81144 frames (1.84 s), 162332 bytes and SHA-256
`91a7af4a0681729fee7b28bae9c73cd79b0446f82cc77de07714f399750dbf9e`.
The trim-C4-v1.json pitch and held RMS use the identical M1 hold samples,
shifted to [9702, 44982). Peak also survives unchanged. DC sum is the
signed integer sum of retained samples. Divide by frames and 32768 for
normalized mean. These measurements apply only to this fixture. There
is no claim of handling real recordings, looping, mapping, playback,
hardware import or Yamaha file creation.
