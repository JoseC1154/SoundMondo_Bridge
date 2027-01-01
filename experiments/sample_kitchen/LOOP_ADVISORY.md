<!-- FILE: experiments/sample_kitchen/LOOP_ADVISORY.md -->
# Sustain loop review and derived PCM copy

Run from the repository root in a trusted private Linux workspace using the
existing Python and NumPy environment. Only use an isolated signal you are
authorized to process. Choose a stable sustain **after the attack and before
release**. All ranges below are zero-based frames, end excluded. At 48 kHz
the example selects 0.2–1.2 s. The first command reads only.

```sh
tool=experiments.sample_kitchen.loop_advisory
python3 -B -m "$tool" "$SOURCE_WAV" 9600 57600 --authorized
```

If the report says `withheld`, leave the sample unlooped. If it says
`review_only`, inspect the candidate channels and the declared sustain.
To request a separate derived WAV, use the original source_sha256 and one
offered start/end_exclusive pair. Replace the shell variables with your
reviewed values. Paths must be absolute and symlink-free. Use a new lowercase
.wav filename in an owned 0700 directory. Never work in a shared/synced folder.

```sh
python3 -B -m "$tool" "$SOURCE_WAV" 9600 57600 --authorized \
  --sha256 "$ORIGINAL_SHA" --loop "$A" "$B" --crossfade-ms 20 --render "$NEW_WAV"
python3 -B -m unittest experiments.sample_kitchen.test_loop_advisory
```

The crossfade is optional via this second operation only. Choose a radius of
5–40 ms on each side of both points. Optionally add `--fade-in-ms 5` (1–10 ms)
to attenuate the very start, which can soften a desired attack. There is no
fade-out or tail cut. No resampling, loudness matching, dithering, loop tags,
automatic assignment, playback, library generation or instrument I/O.
The copy is still a linear recording. Audition the proposed wrap and the
release separately before using it elsewhere. For a piano with no stationary
sustain, preserve the original natural decay.

## Guardrails and diagnostics

- Strict 44-byte header PCM16/24, 44.1 or 48 kHz, mono/stereo, canonical zero
  RIFF pad if odd, ≤30 s and ≤8,640,044 bytes. No extended metadata. The
  source SHA covers the complete WAV. The PCM SHA excludes the header and pad.
  Trusted local files only, no other same-user writers. Input is checked again
  before an atomic create-only link. An interruption can leave a complete
  output without a success report. Never retry against an existing filename.
- Each channel must stay below 0.999 full scale across the file. The selected
  0.6–4 s must have RMS ≥0.001, DC ≤5% of RMS, peak ≤4 times RMS, adjacent
  step ≤0.6 times RMS and 150 ms window RMS min/max ≥0.90. These conservative
  screens can refuse bright or modulated sounds. They cannot prove no prior
  clipping, identify an instrument or decide whether a release was selected.
- Estimate a recurrence interval per side from overlap-corrected autocorrelation
  of the first half second. Take the first local peak ≥0.98 within roughly
  25–1200 Hz, using quadratic interpolation. Check the full selection at one
  and five periods with fractional linear interpolation. Maximum absolute
  residual ≤22% of sustain RMS and each 20 ms RMS residual ≤4.5%. Stereo
  requires period ratio ≤1.0005 and every overlapping 100 ms cosine similarity
  ≥0.5. Anti-phase, wide or unrelated channels may fail. Related tones and
  harmonic multiples can look periodic. This does not verify root pitch.
- Try three lengths near 45%, 62% and 79% of the selection, rounded to whole
  cycles then frames, starting 100 ms into the sustain. Keep 40 ms of context
  on each side. Each channel needs cosine similarity ≥0.995, RMS difference
  signal ≤10% of the second window RMS and level mismatch ≤0.5 dB. Sort by
  worst-channel relative error. No exhaustive search or perceptual guarantee.
- For points A and B, value error is x[A] − x[B], slope error compares their
  forward first differences. The actual step x[A] − x[B−1] need not be zero.
  The render blends corresponding neighborhoods toward their common average
  with a raised cosine, identical for both channels. Weights sum to one.
  Five central samples coincide so the wrap follows a natural local step.
  The outer edges ease back to the original waveform on both linear paths.
  Rounding is nearest-even in the original integer format. Check the quantized
  value and slope errors are zero, relative error increases by at most 0.002,
  level mismatch stays ≤0.5 dB, each edited seam neighborhood stays within
  3% RMS and its largest step within 110% of the original plus two LSB.
  A perfectly periodic source may already need no change.
- JSON on stdout records per-side before/after metrics, edited ranges, hashes,
  tail boundary and frame counts. Exit 0 means the requested analysis or copy
  completed. Exit 2 means withheld or invalid. Retain the report separately.
  No automatic capture, provenance authentication or click-free guarantee.

## Synthetic measurement

Test fixture `test_formats_and_seams`, 48 kHz stereo PCM24 261.63 Hz plus
second harmonic, frames [14400,44121), 20 ms radius. Left/right absolute
value errors 0.002986/0.001946 FS and slope errors 0.00001168/0.00000894
FS per frame became zero after quantization. Wider 80 ms relative differences
fell from 1.286%/1.288% to 1.065%/1.067%. All frames from 57600 onward stayed
byte-identical. These are measurements of a synthetic signal, not listening
results. A separate 30 s stereo PCM24 probe with a 4 s selection at 32.703 Hz
took about 0.50 s for the CLI render and approximately 122 MiB peak child RSS
on one Linux runner. Input and search caps bound work, not wall time or RSS.

## Local browser review

In **Designer → Sample Kitchen**, confirm rights, choose a WAV and use
**Analyze note**. Under **Trim a copy**, set the rose range to a steady
0.6–4 seconds within the original. At 48 kHz, try start 9600 and end
57600 if that interval is steady. The ordinary trim button still makes a
hard cut of the entire rose range. It never applies a proposed loop.

1. Press **Check possible joins**. Tab from the cancel button to the join
   list. If the check withholds suggestions, try another steady range or
   keep the original decay. The worker stops after 15 seconds.
2. Select a join explicitly. Mint lines mark the proposed start and
   exclusive end. Read both channel measurements. The jump compares the
   last included sample with the first. Even an ordinary waveform has
   sample-to-sample steps. The continuation error compares the proposed
   first sample with the next original sample instead. The UI flags values
   above 0.1% of full scale for listening. This is a display cue only.
3. **Download review JSON** saves untrusted metadata with zero-based
   selected_index, candidates, hashes of the analyzed original and PCM,
   and no audio or filename. Keep this private. The browser does not load
   such reports. Recheck the source and any proposed join independently.

The browser uses a separate sk-loop-review/1 schema. It mirrors the
screening and candidate measurements above using direct correlation
instead of FFT, without copying the whole-file level report. Near thresholds
and tied joins, floating-point order can differ. Checks use the original
snapshot, with no derived audio, playback, network transfer, loop insertion
or authorization to assign. The check cannot certify a click-free result.
Changing the range or source invalidates the review. Clearing just the
review leaves the trim selection and session map intact.

Run `node --test test_loop_review.cjs` with Node 24 and the existing Python
dependencies. Synthetic mono/stereo PCM16/24 fixtures at both rates compare
the worker to the Python analyzer. Simulated controls cover the editor
lifecycle and metadata download. Real browser rendering and listening
require separate checks.
