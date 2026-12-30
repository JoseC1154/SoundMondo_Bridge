<!-- FILE: docs/SOUND_MOVEMENT.md -->
# Sound Match movement study

Open the local Bridge, choose Sound Match → Inspect a reference WAV, then
select a permitted isolated sustain, Analyze selection → Analyze movement.
Try 4–12 seconds. A 0.4 Hz pulse needs more than eight seconds including
margins. Use the observations as listening prompts, for example “Does the
sound swell as it brightens?” A level pulse, a change of tone and pitch sway
can coexist. Steady-note comparisons and their strict ranking gates remain
independent. A movement result cannot rescue a refused comparison.

## Choose a listening priority

After a successful analysis, use **Listening priority** under the result.
For a demonstration, first check the aspects to inspect. Only measured,
checked categories are offered. Choose a musical contrast to open a short
EP Tasting Menu in Designer. The order follows your choice alone. It does
not estimate similarity or identify a sound from a voice. For example,
more depth starts with Velvet Relay, while a pad underneath starts with
Dusk Glass. Each draft still needs its own exact sources and fresh review.

Following a change (or several together) opens a listening plan only.
No recipe copies the movement. Other recognizes a few complete phrases
such as “softer attack” and keeps unknown wording plan-only. The action
replaces the Designer description and review. Only fixed movement labels
and a goal category pass between views. No audio, traces, notes, rates,
filenames, scores or candidate declarations pass through this handoff.
Changing the analysis or comparison retires the offer. Leaving Designer
or clearing focus ends the shortlist. No sound is created by this step.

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

## Demonstrate a sound on the local Bridge

In Sound Match, open **Demonstrate a sound**. Mark any combination of
pitch sway, volume pulse and brightness. Other keeps a short listening
note in the panel without interpreting it. Press Record to request access.
Wait for Recording. Try **3–5 seconds** of one connected “wah” or four
or more evenly spaced short hums with brief gaps. Stop and analyze when
comfortable. The minimum capture is 2.5 seconds and the automatic limit
is 12 seconds. Cancel discards the take. A completed analysis releases
the recording, keeping only the local measurements for display. If no
aspect is checked, choose one to see its result.

Clear demonstration keeps Pitch sway, Volume / rhythm and Brightness
checkboxes for the next attempt in this panel. It clears Other, listening
text, measurements and pending Designer choices. Recording again replaces
the measurements and requires a fresh listening direction. Leaving the
view clears the checkboxes too.

Capture runs only in the foreground, top-level local Bridge page. Closing
the panel, hiding the page or leaving Sound Match clears the demonstration.
Loss of focus during recording cancels the take. A browser permission prompt
can outlive Cancel. Any stream arriving after cancellation is stopped.
Permission retention belongs to the browser. The app keeps no permission
or recording preference.

Web Audio supplies mono float32 at the context rate (44.1 or 48 kHz).
The reported frame count and duration describe those samples. The device
may resample or process input. The app requests no automatic gain, echo
cancellation or noise suppression and rejects reported active automatic
gain. Actual device processing cannot be independently verified.

The input worklet has no audio output. The page stops capture at 12 seconds
or the frame limit, whichever comes first. A short in-memory WAV passes
through the same bounded decoder as a selected WAV. No samples
go to Bridge or a provider. The app releases its audio references and
terminates the worker after analysis. Only the movement summaries
remain in tab memory until cleared or replaced. Memory reclamation is
browser-managed. There is no playback, transcript, note sequence, download,
automatic edit, candidate ranking or Designer approval from this input.
Use estimates as listening prompts only. Breathing, pulse gaps, noisy rooms
and complex vocal sounds can obscure pitch or prevent a usable result.

### Pauses and interrupted capture

After a single initialization callback the worklet requires continuous
Web Audio frame numbers and a nonempty input block. The page checks both
frame numbers and cumulative sample offsets. A mute, lost interior block,
missing input, stream interruption or backlog over 500 ms at stop prevents
analysis. These checks cover the browser stream. They cannot establish
device continuity before Web Audio, detect every truncated tail or tell
driver-inserted zeroes from intentional silence.

Quiet samples in continuous blocks can separate gestures. The demo worker
uses level estimates every 20 ms, opening a burst at 24% of peak and
ending it after three frames below 10%. All 4–24 bursts must span 7–50
frames each. Two strong windows per burst at least 60 ms apart must pass
the period and harmonic checks. Require at least 1.26 seconds between the
first and last starts, all intervals 260–1300 ms and within 15% of their
mean. Display the reciprocal mean, rounded to one decimal, as low-confidence
burst spacing only. Irregular or unclear sequences get a retry suggestion.
The detector cannot establish a human voice, tempo or effect. Tonal room
noise and device processing can imitate gestures.

Select Volume / rhythm to see the estimate. The only offered Designer
observation for separated bursts is varying volume. The user still chooses
the listening goal. No rate or phrase is transferred. A single connected
sound must have voiced evidence in at least four of seven sampled interior
windows before using the existing sustained analysis and three-cycle test.
The separate WAV comparison and ranking rules are unchanged.

Run `node test_short_gesture.cjs` and, with CHROMIUM_PATH set, run
`python -m unittest test_short_gesture test_demonstrate test_listening_intent`.
The browser uses generated signals and a fake stream only.
