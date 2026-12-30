<!-- FILE: docs/SOUND_MOVEMENT.md -->
# Sound Match movement study

Open the local Bridge, choose Sound Match → Inspect a reference WAV, then
select a permitted isolated sustain, Analyze selection → Analyze movement.
Try 4–12 seconds. A 0.4 Hz pulse needs more than eight seconds including
margins. Use the observations as listening prompts, for example “Does the
sound swell as it brightens?” A level pulse, a change of tone and pitch sway
can coexist. The steady comparison and Designer suggestions do not use these
traces. No sound is generated or changed.

The button runs a separate browser worker with the existing bounded WAV
decoder and selection checks. No playback, upload, storage or BPM input.
Changing the selection, clearing the file or leaving the view drops the
movement job and traces. Keyboard focus stays on the button during work
unless you move it. The job times out after ten seconds.

## Reading the lines

- Window centers advance by 20 ms. The 4096-sample Hann window spans about
  93 ms at 44.1 kHz or 85 ms at 48 kHz. Incomplete windows are omitted.
  Level uses the square root of summed channel power relative to the
  strongest window. Antiphase channels therefore retain energy.
- Trim 300 ms inside each 10% level crossing at the ends. Require at least
  75 interior windows, no windows below 2% of peak there and a clean
  selection. Edge changes can be articulation or modulation. Slow attacks,
  changing rates, deep gating and large transients can obscure movement.
  Reject any interior window with over 25% of power in bins 1–3 and
  the last four bins combined. Overlapping spectral lobes near DC or
  Nyquist can make a steady signal appear to pulse.
- Pitch uses a log-interpolated spectral peak at 110–1200 Hz. Require 65%
  fundamental power and 99% harmonic power within two bins of harmonics
  1–20 in every window, under 15% total pitch ratio spread and under 2.5%
  steps. A dominant partial, close beating or overlapping harmonics can
  still fool this heuristic. Pitch is relative to the first interior frame.
  Brightness is power centroid divided by estimated pitch when available.
  Otherwise raw centroid in Hz also follows tuning, noise and layers.
- Lines flatten below a 5th–95th percentile swing of 8% of peak level,
  8% of mean brightness or 12 cents respectively. Visible curves use
  separate scales. Broad trends compare halves or the center and ends.
- Search the full 50 Hz trace band from 0.02 to 24.98 Hz in 0.02 Hz
  steps, fitting a constant, sine and cosine by least squares. Refine the
  best fit locally before checking 0.4–8 Hz eligibility and three cycles
  between the first and last window centers. Round only for display.
  Require explained variance ≥0.72 overall and ≥0.55 in each half.
  Within 0.02 Hz of an endpoint or below 3.1 cycles require ≥0.95
  overall and label tentative. Otherwise strong means ≥0.90 overall.
  Estimates near a boundary can fall on either side of the cutoff.
  These scores describe repetition, with no calibrated probability or
  guaranteed precision. Irregular pulses can be missed, and beating or a
  harmonic can dominate. An unresolved rate leaves periodicity open.
  No modulation source, filter, tempo lock or synth setting is identified.

## Synthetic checks

With the project's existing Playwright and NumPy environment and
CHROMIUM_PATH pointing at Chromium, run
`python -m unittest test_movement_web test_reference_web`.
Run `node test_movement_worker.cjs` for direct boundary probes.
The rate oracle uses a separate 10 ms RMS series and zero-padded NumPy FFT.
Tests use generated tones, a moving fourth harmonic with and without
constant energy, pitch modulation, noise and edge cases. Real synth
textures and subjective similarity are unqualified.
