<!-- FILE: experiments/sample_kitchen/NAMED_LOOP.md -->
# Named continuous-loop diagnostic

This isolated Linux experiment qualifies **one synthetic fixture**. The
Performance and Waveform use SK_GQL1, distinct from SK_Nine and the GC
controls. Every rerun intentionally uses the same name. Installation stays
on hold pending independent review, a destination inventory and separate
approval. No playback, release behavior or click quality has been verified.

Use the pinned extracted Linux x86-64 ConvertWithMoss 22.2.0 kit from
[GN](LOOP_QUALIFICATION.md) in a new owned 0700 directory with no other
writers. Set SK_DIAGNOSTIC_HOME to its absolute path. Existing bubblewrap
and GNU timeout are required. Each call uses the GC filesystem layout with
read-only inputs, private output, temporary home, 60 s timeout plus 2 s
kill grace, 32 MiB per-file limit and 64 KiB accepted log. This assumes a
trusted offline host and runtime. The filesystem mounts do not enforce
network isolation. No input file, custom arguments or user maps are needed.

```sh
python3 -B -m experiments.sample_kitchen.named_loop --synthetic-mode loop_continuous
SK_NAMED_LOOP="$SK_DIAGNOSTIC_HOME/SK_GQL1.X7L" \
SK_LOOP_PROBE="$GN_HOME/GN_Continuous_751012C3.X7L" \
  python3 -B -m unittest -v experiments.sample_kitchen.test_named_loop
```

The two artifact tests require their respective environment variables.
The CLI admits only explicit continuous mode. It always compares an
unlooped control and discards that library. It rejects sustain, automatic
mode and release overrides. See GN for the observed loss of those release
distinctions. The existing ordinary conversion and assignment paths remain
unchanged. Output is linked create-only after all checks. An interruption
can leave scratch or a file without a successful receipt. Use a fresh kit.

## Evidence

The [GC naming approach](../zone_evidence/README.md) uses SK_GQL1.sfz and
the supported converter arguments `-s sfz -d ysfc -t preset -l SK_GQL1
-pYsfcOutputFormatPreset=X7L -pYsfcCreateOnlyWaveforms=0`. Only the
converter writes Yamaha data. Two fresh readers receive only Unrelated.X7L
with `-s ysfc -d sfz -pYsfcSourceType=0` (Waveform) or type 1 (Performance).
Both reproduce SK_GQL1 in SFZ labels and paths. The Performance log also
identifies SK_GQL1. Both readers share converter code. Independent Python
checks verify one Performance and one Waveform record, nine ranges, 18
ordered channel blocks and all loop fields. A streaming digest compares
every byte outside six seven-byte name fields against the corresponding
GN pin. No library bytes are patched.

The center stereo PCM16 tone at 44100 Hz retains all 88200 frames of GN's
explicit 20 ms radius crossfade derivative, including the data after the
loop. The original WAV remains unchanged. GN verifies original release PCM
from frame 57928 onward. The loop [14400,44121) is 29721 frames on each
side, returned as inclusive 14400 through 44120. Eight decay controls stay
unlooped. No normalization. Both reads report default 0.7 s release, which
does not prove audible envelope timing. The unlooped library differs at
12 bytes in the two center keybanks. Both libraries are 1576991 bytes.

| Output | SHA-256 |
|---|---|
| SK_GQL1.X7L | `a67710cef32eb78c939e4a3e13afcbfbe9f8d9075b245cfa0ffa95a49c1442f2` |
| Unlooped control | `b19e6b567fb3a284520d457aead32925b50e91695375a3c311206d8ab9cac851` |

Only experimental code, tests and documentation belong in Git.
