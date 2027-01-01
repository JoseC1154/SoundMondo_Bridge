<!-- FILE: experiments/sample_kitchen/CAPTURE_VALIDATION.md -->
# Offline diagnostic take check

Run from the repository root with Python 3.10+ and the existing NumPy dependency.
Use only an authorized original, isolated, steady sine probe with a decaying
release. To exercise the command without a recording, pipe the existing proof
fixture through the same stdin entry point.

```sh
python3 -B -c 'from experiments.sample_kitchen import proof; import sys; sys.stdout.buffer.write(proof.signal())' |
  python3 -B experiments/sample_kitchen/capture_validation.py --authorized \
    --root 60 --velocity 80 --rate 44100 --bits 16 --channels 1
```

For another authorized diagnostic, replace the pipe with input redirection
from that WAV and specify its declarations. No path argument, output file,
device, playback, acquisition permission, or checkpoint mutation is involved.
Use `python3 -B -m unittest experiments.sample_kitchen.test_capture_validation`
for the synthetic tests.

## Contract

- One complete plain RIFF PCM16/24 WAV, 44-byte header, 44100 or 48000 Hz,
  one or two channels, exactly two seconds (maximum 576044 bytes). The CLI
  checks one extra byte. No metadata chunks, host rounding, float, resampling,
  gain changes or trimming. Check the rate declaration against the header.
- Reuse the [rehearsal](AUTO_SAMPLER.md) default slots (48/60/72 × 40/80/120)
  and frame estimator. Only format varies here. The 500 ms scheduling overhead
  lies outside the recording. Time intervals are half-open in each channel.
- `validate(bytes, root=..., velocity=..., rate=..., bits=..., channels=...,
  authorized=True, cancelled=...)` accepts an optional cooperative cancellation
  callback checked before analysis, between channels and before finalization.
  Invalid declarations or bytes raise ValueError. The CLI requires explicit
  authorization and emits JSON for analyzed inputs. Exit 0 means pcm_pass only.
  Exit 2 covers rejected, uncertain, invalid_input or cancelled results.
  Argument errors print usage. A blocked stdin needs EOF or interruption.
- Complete analyses include SHA-256 of the original WAV and interleaved data,
  whole-file and per-channel sample peak and RMS in dBFS (digital zero is null),
  rail counts and regional levels. Pitch/cents are null without a reliable fit.
  The CLI never labels a file as an authenticated capture. The same samples
  declared at three different permitted velocities can pass all three times.

## Conservative diagnostic thresholds

These engineering screens target the simple synthetic probe only. They are
independent of the existing browser assignment guard. The paired Sound Match
decoder requires a different eight-second stereo protocol. This fixed parser
uses its PCM24 sign extension and adapts proof.inspect rising crossings.

- Reject any digital rail or peak above −1 dBFS. Reject a peak above −60 dBFS
  in pre-roll (0–100 ms) or post-roll (1900–2000 ms). Stored PCM cannot
  establish upstream headroom or exclude earlier limiting.
- Hold is 100–1200 ms. Reserve 50 ms for attack, then inspect every 50 ms.
  Reject a block below −60 dBFS RMS. Withhold below −40 dBFS, over 1.42×
  block RMS variation or first 50 ms below 25% of body RMS.
- Release is 1200–1900 ms. Withhold if initial 50 ms falls below 5% of body
  RMS, last 100 ms exceeds 10%, peak exceeds 1.25× body peak, or successive
  50 ms blocks rise by more than 5% of body RMS. Attack and release blocks
  above 5% require sine projection at least 0.80 to allow envelope motion.
- The release also gets independent frequency and spectrum checks. Use 50 ms
  windows every 25 ms, ending the last window at the last absolute sample
  above 0.5% of body RMS (minimum one full window). This avoids fitting a
  slope across appended silence. Check windows above 5% of body RMS (about
  −26 dB relative), requiring at least one. This is an analysis floor,
  not a psychoacoustic threshold. Measure frequency from at least four rising
  crossings per window, ignoring slopes below 0.5% of body RMS times
  2π × measured hold Hz / sample rate to reduce quantization artifacts.
  Withhold for insufficient cycles or over 15 cents from the measured hold.
  Independently fit sine and cosine at the hold frequency with linear trends
  on both coefficients to allow decay. Withhold if residual RMS exceeds 10%
  of window RMS (over 1% unexplained energy). A linear fit may absorb some
  frequency error, hence the independent period check. Per-channel
  release_check reports window counts and worst absolute deviation and
  residual ratio when the hold qualifies. A mixed signal can upset crossings,
  so deviations are screening diagnostics, not transcriptions.
- Estimate before comparing to the declared root. Require at least 64 rising
  crossings, 110–600 Hz, each period within 1.2% of the measured mean,
  accumulated phase error within 0.05 cycles, and sine projection ≥0.995
  (magnitude of the complex mean times √2 divided by RMS). This favors clean
  stable tones. Within 10 cents of A440 equal temperament passes pitch,
  over 10 through 25 is uncertain, beyond 25 rejects a reliable estimate.
  Withhold stereo disagreements above 3 cents or mono-fold RMS below half
  the stereo RMS. Rejection takes precedence over uncertainty.

Weak secondary components, very short disturbances, quiet tails and some
timing errors can escape these checks. Complex or dry abruptly gated sounds
may be withheld. No measured velocity, routing, independence, source identity
or instrument compatibility follows. Live audio and routing tests remain
pending. Future acquisition must bind immutable originals to an authenticated
attempt, verify independent takes and rights, and recheck the bytes on resume.
Mock checkpoints remain rehearsal-only regardless of this result.
