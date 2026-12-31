<!-- FILE: docs/PITCH_ADVISORY.md -->
# Why a Sound Match take was refused

Use the local Bridge → Sound Match → Inspect a reference WAV → Analyze selection
→ Which of two takes is closer? → Compare tone and response. On a strict pitch
failure the status identifies the first pitch refusal. Timing and pitch are
checked independently after validating all three takes. The worker returns
an error only on refusal. There is no score,
suggestion, relabeling, pitch correction or alternate path to comparison.

**Try another take.** Check tuning, octave and transposition. Record one dry note
with a steady one-second hold, clear attack and release, quiet margins and
consistent velocity. Check left and right separately if mono cancels. When
testing a simpler diagnostic sound, keep the original intact. If layers or
modulation are essential to the sound, the steady comparison may be unsuitable.
Do not change the entered note just to get a result.

## Three stereo takes

The old strict spectrum combined L/R power before checking the strongest
peak. A single weak fundamental window could veto a take. Pooling could
also hide channel disagreement. The earlier channel disagreement message
came from a second diagnostic run after rejection. Without the recordings
we cannot establish which window caused any particular rejection.

Stereo now requires full active-window consensus. The same 4096-sample
overlapping windows at ≥1% of maximum combined power must be contiguous
and span ≥450 ms between first and last starts. Check left, right and their
mono average separately in every such window. Each must have at least
4% of the strongest channel power. Period estimates must agree with the
left within 0.2%. Each strongest spectral peak must agree with its own
time-domain period within 0.3%. Require ≥98% harmonic power, ≤0.5% below
the fundamental band and ≥52% in that band. Below 60%, also require ≥5%
in the third harmonic band so a simple octave pair cannot qualify through
the new rule. No higher peak is converted into an assumed fundamental.

Across all windows, the largest estimate must be within 0.4% of the
smallest. Check any pooled estimate against the median within 0.3%.
Use the median only if the pooled estimate was absent. All readings
must fit the entered note within ±0.5% and the three ranges together
must span at most 0.5% relative to the lowest estimate. The displayed
range covers measured estimates, rounded to 0.1 Hz. It has no statistical
confidence interpretation. The thresholds are conservative experimental
choices. Coincident layers, weak octaves or unresolved close frequencies
can still mimic one tone. Wide chorus and evolving pads may be refused.

### When more than one check fails

The three-take form labels refusals **Unranked**. Format, level, duplicate
and envelope checks take priority. On failure the exercise stops without
running spectral analysis or reporting comparisons. The separate reference
inspection remains available.

For otherwise usable inputs the worker compares the earliest and latest
audible starts and ends across all three takes. This is the same pairwise
20 ms limit. Times are 10 ms level blocks relative to each selected start,
not timestamps of key presses. The first tied take represents a tied edge.
A timing failure shows which edges are late and any first independent
pitch refusal, without a pitch estimate or per-axis comparison. Match
the hold, pedal and release before trying again. Different sound tails
may still cross the level threshold at different times.

Only an aligned, otherwise valid stereo triplet refused on pitch retains
descriptive centroid, rise, fade and RMS differences. Later pitch checks
may be skipped after the first refusal. No closer labels or Designer
actions are available on refusal. Two-file and microphone rules are unchanged.

### Duplicate takes

Each pair is checked in both stereo orders, including independent polarity
and gain changes. At one shared alignment within ±30 ms, a full-overlap
absolute correlation of at least 0.99999999 in every channel rejects the
pair. The pooled veto remains in force too. A subset residual can rule out
an alignment early. More than 12 plausible extra alignments per order
stops the comparison as uncertain. No ranking or descriptive comparison
is offered for duplicates. This check cannot authenticate independent
performances. It may reject identical deterministic renders, and separately
delayed channels, heavier processing or noise may escape detection.

## Reading the rejection diagnostic

A peak around 522 Hz could be the second harmonic of a sound near 261 Hz.
The diagnostic never automatically halves a peak. A higher peak during the
attack can coexist with a clear sustain. A dominant higher peak during the
sustain, an absent fundamental, or incompatible channels can prevent an
estimate. A weak octave layer and a second harmonic can be indistinguishable.
An approximate frequency cannot establish the key played or number of voices.

- Only rejection invokes this additional sustain diagnostic. The declaration
  does not seed the estimator. An observed repetition frequency outside the
  declared tolerance can be displayed while the take stays rejected.
- The sanitized fixed C4 study used known timing. This experimental version
  uses the existing continuous 10% level bounds and requires at least 500 ms
  active. Check every window centered in the inner 20–70%, extending
  this region for longer holds so at most 200 ms at the start and 300 ms
  at the end are excluded. The interval is fixed before estimating frequency.
  Slow attacks and tails can defeat this approximation of sustain.
- Sample at most 192 windows of 4096 samples. Independently inspect each
  available channel and the stereo mean. Compare Hann spectral peaks with
  a time-domain YIN-style cumulative normalized difference, using 3072
  paired samples and the first local trough below 0.1 at lags 30–600.
  Require 80–1400 Hz in the interior. Channel loss, cancellation,
  inconsistent detection between channels or period disagreement over
  0.5% veto the observation anywhere. Reject low-energy windows.
- Each interior window must have ≥98% harmonic power, ≥60% fundamental
  and ≤0.5% below the fundamental band, with two FFT bins of tolerance.
  Each spectral peak must agree with its period estimate within 0.5%.
  All interior peaks and period estimates must agree with the median
  time-domain frequency within 0.5%. Display this median to one decimal
  place as observed periodicity in the sustain only.
- In the excluded edges, flag conflicting evidence when all channels lack
  usable period estimates, period estimates differ from the interior median
  by over 1%, peaks fall outside 1% of harmonics 1–20, harmonic energy
  falls below 95% or energy below the fundamental band exceeds 2%.
  These conflicts trigger an explicit warning and leave the full take
  unresolved. A mixed attack may precede an otherwise stable interval.
  No whole-note identity or ranking follows from this observation.
  These thresholds are experimental. Short events can fall between samples,
  and correlated errors or closely tuned layers can fool both estimators.

## Verification

Run `node test_refusal_worker.cjs` (optionally pass a trusted local copy of
the fa13b09 worker as the first argument for decision parity),
`node test_stereo_worker.cjs`, `node test_pitch_worker.cjs` and, with CHROMIUM_PATH set to the existing
Chromium binary, `python -m unittest test_refusal_web test_stereo_web test_pitch_web test_reference_web
test_movement_web test_demonstrate`. Tests use synthetic signals only.
For a supervised local follow-up, verify the candidate worker hash and
compare the same permitted triplets under identical selections and declarations.
Keep the recordings local. Check the role, reason, presence of an estimate,
and each change in eligibility. Check disagreements independently before relying on a comparison. Record aggregate counts only. No real recording
or hardware result has been established for this implementation.
