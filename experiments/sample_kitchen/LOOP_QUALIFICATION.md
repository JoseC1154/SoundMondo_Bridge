<!-- FILE: experiments/sample_kitchen/LOOP_QUALIFICATION.md -->
# Legacy X7L loop metadata qualification

**Continuous only, for this synthetic fixture.** The isolated 22.2.0 conversion
preserved the numeric interior loop and PCM. It lost the sustain-until-release
distinction and a region-specific release setting. Keep sustain loops, exact
release envelopes and general library export disabled. No playback test, no
production controls and no permission to load an instrument.

## Reproduce

Use a fresh trusted 0700 Linux x86-64 scratch kit as in
[the diagnostic worker](DIAGNOSTIC_WORKER.md), with only the verified
extracted package under `$SK_DIAGNOSTIC_HOME/pkg`. No input archive is
needed. The [official Linux 22.2.0 package](https://www.mossgrabers.de/Software/ConvertWithMoss/ConvertWithMoss.html)
used here had SHA-256
`b68906afb017d009f5606b1838f1d9686db50f1722292afa4a52df8a2bd43efe`.
The harness checks the whole runtime and launcher pins. Use an isolated
offline account without other writers. This is not a security sandbox.

```sh
python3 -B -m experiments.sample_kitchen.loop_qualification --run-synthetic
SK_LOOP_PROBE="$SK_DIAGNOSTIC_HOME/GN_Continuous_751012C3.X7L" \
  python3 -B -m unittest -v experiments.sample_kitchen.test_loop_qualification
```

Five synthetic forward jobs and ten independent reverse jobs, each bounded
by moss.run (90 s, 64 KiB log, 32 MiB file limit). Only the clean continuous
result is linked create-only after all checks pass. A crash can leave scratch
or an output without a report. Use a new kit for a rerun. JSON stdout includes
all input WAV hashes, SFZ and library hashes and observations. A successful
exit means the expected losses also reproduced. No executable, sample asset
or binary is committed. The external filename is unique but the internal
Performance remains **SK_Nine**, which can collide with earlier diagnostics.

## Test design and results

Reuse the [variable map](MAP_QUALIFICATION.md) stereo recipe 7. Eight
exponentially decaying tones are withheld by [GH](LOOP_ADVISORY.md) and
kept unlooped. Center slot 60 × 80 (keys 55–66, velocities 61–100) uses
a separate stereo 44.1 kHz PCM16 88,200-frame harmonic probe at about
261.146 Hz. The original is unchanged. GH accepts [14400,44121) inside
[9990,57928). Its 20 ms radius crossfade produces a derived WAV. From
frame 57928 through the release the original and derived PCM match exactly.

SFZ uses inclusive [loop_end](https://sfzformat.com/opcodes/loop_end/).
Subtract one **once** to express 29,721 frames as `loop_start=14400 loop_end=44120`.
Use frame coordinates for both sides. Never double indices for stereo.
The reverse SFZ also prints a separate `offset=0 end=88200`, the frame
count. Do not use that field as an inclusive last index or assume that
reverse SFZ is ready for playback. The numeric loop_end is distinct.
Terminal loops are outside this test.

| Center input | Waveform read | Performance read | X7L SHA prefix |
|---|---|---|---|
| Continuous, no release override | continuous, 0.7 s | continuous, 0.7 s | 751012c3 |
| Sustain, no override | continuous, 0.7 s | continuous, 0.7 s | 751012c3 |
| Continuous, region ampeg_release=0.35 | continuous, 0.7 s | continuous, 0.7 s | 751012c3 |
| Continuous, global ampeg_release=0.35 | continuous, 0.7 s | continuous, 0.349 s | ade33de7 |
| No loop, no override | no loop, 0.7 s | no loop, 0.7 s | 32e4fb74 |

The first three libraries were byte-identical. The global override differed
from clean at one byte in DPFM. No interpretation of that byte is required.
The unlooped control differed only at 12 bytes across the two center DWFM
records. The clean continuous result is 1,576,991 bytes, SHA-256
`751012c380f9ce1a8078c6a1780207f26efc8796e5e38fbd385c0edf331fd421`.

## Independent checks and limits

The forward stage verifies unchanged input files and is discarded before
each fresh read receives only a copy of the library. Both reads compare all
nine SFZ ranges, exact output text and WAV PCM, including post-loop data.
The separate Python container check compares all 18 ordered PCM blocks,
rate, frame counts, ranges, root, sample number and loop fields. Both center
records show mode 0, start quotient 900 and remainder 0, end 44120. All
other records show mode 1. The check reads only the pinned converter's
observed layout, never writes Yamaha fields. Both reverse paths share
converter code. This does not establish Yamaha playback conventions,
a release transition, acoustic quality or absence of clicks.

Source evidence from the [upstream 22.2.0 release](https://github.com/git-moss/ConvertWithMoss/releases/tag/22.2.0):

- [SFZ parser](https://github.com/git-moss/ConvertWithMoss/blob/9d4a4e7af8d623a1ffd9c24070975e6d65b236b7/src/main/java/de/mossgrabers/convertwithmoss/format/sfz/SfzDetector.java#L755-L789) distinguishes sustain and passes loop points directly.
- [Legacy writer](https://github.com/git-moss/ConvertWithMoss/blob/9d4a4e7af8d623a1ffd9c24070975e6d65b236b7/src/main/java/de/mossgrabers/convertwithmoss/format/yamaha/ysfc/YamahaYsfcCreator.java#L1150-L1162) selects one-shot, reverse or forward and only sets an end below zone stop. It does not branch on sustain here.
- [Keybank serialization](https://github.com/git-moss/ConvertWithMoss/blob/9d4a4e7af8d623a1ffd9c24070975e6d65b236b7/src/main/java/de/mossgrabers/convertwithmoss/format/yamaha/ysfc/file/YamahaYsfcKeybank.java#L182-L242) supplies the read-only field layout. [Legacy reader](https://github.com/git-moss/ConvertWithMoss/blob/9d4a4e7af8d623a1ffd9c24070975e6d65b236b7/src/main/java/de/mossgrabers/convertwithmoss/format/yamaha/ysfc/YamahaYsfcDetector.java#L617-L625) restores start and end. This is evidence for this route, not a universal format restriction.
