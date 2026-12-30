<!-- FILE: docs/PITCH_ADVISORY.md -->
# Why a Sound Match take was refused

Use the local Bridge → Sound Match → Inspect a reference WAV → Analyze selection
→ Which of two takes is closer? → Compare tone and response. On a strict pitch
failure the existing status identifies the first rejected take. Later takes may
never have been checked. The worker returns an error only. There is no score,
suggestion, relabeling, pitch correction or alternate path to comparison.

**Try another take.** Check tuning, octave and transposition. Record one dry note
with a steady one-second hold, clear attack and release, quiet margins and
consistent velocity. Check left and right separately if mono cancels. When
testing a simpler diagnostic sound, keep the original intact. If layers or
modulation are essential to the sound, the steady comparison may be unsuitable.
Do not change the entered note just to get a result.

## Reading the evidence

A peak around 522 Hz could be the second harmonic of a sound near 261 Hz.
The diagnostic never automatically halves a peak. A higher peak during the
attack can coexist with a clear sustain. A dominant higher peak during the
sustain, an absent fundamental, or incompatible channels can prevent an
estimate. A weak octave layer and a second harmonic can be indistinguishable.
An approximate frequency cannot establish the key played or number of voices.

- The original strict spectrum and ±0.5% comparison against the declared MIDI
  note are unchanged. Only a rejection invokes the extra work. The declaration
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

Run `node test_pitch_worker.cjs` and, with CHROMIUM_PATH set to the existing
Chromium binary, `python -m unittest test_pitch_web test_reference_web
test_movement_web test_demonstrate`. Tests use synthetic signals only.
For a supervised local follow-up, verify the candidate worker hash and
compare the same permitted triplets under identical selections and declarations.
Keep the recordings local. Check the role, reason, presence of an estimate,
and continued rejection. Record aggregate counts only. No real recording
or hardware result has been established for this implementation.
