<!-- SoundMondo Bridge | offline audio feasibility | source signature: smbridge-audio-analysis-v1 -->
# Sound matching from isolated instruments

**Recommendation** — start by ranking authorized, locally rendered candidates
for a single isolated sound. Show the player which attributes differ and let
them audition alternatives. A close measurement cannot identify a unique
Performance. Layers can mask one another, gain and filtering can compensate
for source differences, and one strike reveals little about velocity curves,
key ranges, controls or the distinction between release and reverb.

## Compare two auditioned candidates in Sound Match

In the local Bridge, optionally collect the exact source presets in Designer
first. In Sound Match, inspect a permitted isolated reference WAV, select
0.6–8 seconds including quiet margins, then open **Which of two takes is
closer?** Supply two independently auditioned WAVs trimmed to the selection’s
exact frame count. Match the format, note, velocity, hold, controller state,
recording chain and gain. Use one steady note without chords or octave
doubling. All three recordings stay in a browser worker. The original
one-candidate inspector remains available for less constrained comparisons.

* Use mono or stereo 44.1 or 48 kHz PCM16, PCM24 or float32. Each file is
  bounded to 32 MiB and 60 seconds. Enter a shared MIDI note 60–84 (A4 =
  440 Hz) and the known velocity of each strike. The velocities must agree.
  Velocity, recipe, take independence and playback conditions are declarations.
* The worker checks overall RMS ≥ −60 dBFS and peak below 0.999 full scale.
  Active Hann windows must have a dominant stable fundamental (≥60% of
  power) and ≥98% of power near its first 20 harmonics. Pitch must be within
  0.5% of the declared note and consistent across takes. Octaves, weak
  secondary notes and noise can fool this heuristic. Complex or very fast
  attacks can be rejected even on genuine presets.
* The 10 ms RMS envelope must show one continuous region spanning at least
  300 ms between its first and last 10% blocks, with resolved rise and fade.
  Corresponding boundaries must agree within two blocks. These acoustic
  boundaries include effects and cannot establish MIDI event timing. Near
  identical PCM including rescaled copies is rejected by normalized correlation
  (≥0.99999999). The search includes both directions through three blocks
  (30 ms, 1,323 frames at 44.1 kHz or 1,440 at 48 kHz) because the two-block
  edge tolerance uses rounded timing. After zero lag and a possible 1% peak
  alignment, a sampled residual bound screens every remaining lag. At most
  twelve more full correlations per pair are allowed. Excessive ambiguity
  stops the comparison. Passing this check cannot prove independent takes.
* Compare the power-weighted centroid, 10–90% rise, 90–10% fade and
  peak-to-RMS crest across the whole selection. The smaller absolute displayed
  difference leads each row. Differences within one display step are called
  close. These are display conventions without perceptual calibration.
  A lower crest suggests less peak contrast for this strike only. RMS is
  level context and never chooses a candidate. No overall similarity score,
  automatic adjustment, velocity curve or listening result is inferred.

An optional label names a recipe the player says they auditioned. A suggestion
can fill the Designer brief only when exactly one compatible source set is
present. The WAV cannot identify that preset. Opening the review, validating
the inputs, approving and exporting remain separate actions. Run the
synthetic Chromium cases with `CHROMIUM_PATH` configured and
`python3 -B -m unittest test_reference_web`.

## Reproduce the offline experiment

From the repository root with Python 3.10+ and an environment containing
[NumPy](https://github.com/numpy/numpy/blob/main/LICENSE.txt) (BSD 3-Clause,
check bundled components before distribution), run

```sh
python3 -B experiments/sound_match/match.py
python3 -B -m unittest discover -s experiments/sound_match -v
```

The CLI prints JSON to stdout. It generates one-second 400 Hz test signals in
memory. Tests also use deterministic noise and an impulse. No file ingestion,
playback, model downloads, network, renderer, optimizer, MIDI or app changes.
NumPy is experimental only. No dependency change to Bridge.

Measured with Python 3.12.16 and NumPy 2.3.5, relative to identical dual mono
with a 20 ms linear attack, gate ending at 600 ms and 120 ms linear release.
All variations except half gain were compared at equal whole-clip RMS.
Distances are absolute, rounded here to five decimal places. Lower is closer.

| Probe | RMS Δ dB | Envelope | Spectrum | Time × frequency | Side share Δ |
|---|---:|---:|---:|---:|---:|
| Identical | 0 | 0 | 0 | 0 | 0 |
| Half gain | 6.02060 | 0 | 0 | 0 | 0 |
| Third harmonic at 0.6 amplitude ratio | 0 | 0.00001 | 0.26471 | 0.26471 | 0 |
| 300 ms attack | 0 | 0.14045 | 0.00028 | 0.23841 | 0 |
| 360 ms release | 0 | 0.11991 | 0.00059 | 0.10765 | 0 |
| Right channel at half gain before RMS matching | 0 | 0 | 0 | 0 | 0.10000 |

The five tests require zero self-distance, a gain-only change within
0.00005 dB of 6.0206 with other distances below 1e-10, matched RMS changes
below 1e-10 dB with the intended descriptor responding, and sensitivity to
moving a harmonic burst despite unchanged aggregate spectrum. They check
invalid input and warning flags. These are numerical regression checks.
Perceived similarity, hardware response and stock loudness remain unverified.

## What the numbers mean

* Supply onset-aligned stereo float samples in [-1,1], 16 kHz, exactly 16,000
  rows. Rate, tuning and gate are caller assumptions. Reject silence, RMS
  below -100 dBFS, nonfinite values, invalid shape/type or missing window
  energy. Retain raw sample peak, RMS (unity reference) and crest factor.
  These are neither true peak nor integrated perceptual loudness.
* Compare peak-normalized 10 ms block RMS by mean absolute difference. First
  block reaching 90% approximates attack. End of last block above or at 10%
  after gate estimates tail length. Slow attack reached 270 ms vs 20 ms.
  Longer release gave 320 ms vs 110 ms. Background noise or echoes bias both.
* Use 50 ms Hann windows every 10 ms, average stereo channel powers, normalize
  the entire time-frequency grid to unit mass. Compare grids and their
  frequency marginals by half the sum of absolute differences. The grid
  includes envelope differences. Report power centroid and share around
  harmonics 2–20 within ±20 Hz of multiples of the known fundamental, up to
  Nyquist. This includes coincidental noise energy. No pitch tracker. The
  8 kHz ceiling misses high-frequency detail and windows soften transients.
* Side power is mean square of (L−R)/2 divided by overall mean square.
  This responds to pan and phase too. It cannot identify a chorus, room,
  delay or which side is louder. Future measurements should add signed
  balance, interchannel correlation, echo lags and frequency-dependent decay.
* Treat near-full-scale peaks, a weak expected fundamental and truncated
  tails as review flags. A clean flag list gives no calibrated confidence.
  A missing fundamental may be intentional. Keep low confidence for unknown
  pitch, wet/mixed sources, unstable attacks or near ties. Abstain on invalid
  data. Estimate repeatability across takes and compare rank margins with
  variation from repeated renders before offering any confidence category.

## Proposed local renderer contract and search

No renderer is assumed. A future offline adapter must expose capabilities
(engine/version, approved parameter IDs with units, ranges, steps and legal
combinations, rate, channel layout, seed support, latency and reset behavior).
Reject unsupported controls or formats. Never substitute a hardware route.

1. Require authorized dry individual strikes, known pitch, velocity, onset,
   gate, controller/scene state, output gain, effects state and a complete
   tail. Retain source PCM privately outside Git. Use equivalent reference
   conditions per [stock calibration](SOUND_DESIGN.md#stock-level-loudness-and-gain-calibration-required).
   Lock recording gain. Measure solo and combined output. Compare soft,
   medium and hard strikes across registers for RMS slope, brightness,
   transient energy and sustained level. Measure wet pairs separately.
2. Call local `render(candidate_id, overrides, strike, rate, frames, seed,
   deadline)` after resetting voices and effects. Return finite float stereo
   PCM, actual rate, latency in samples, gate indices, applied values,
   version, seed and clipping status or a typed error. Compensate reported
   latency only. Reject clipping, changed settings, truncated tails and
   inconsistent lengths. Expand the prototype for full-rate variable
   durations, known per-strike pitch and shorter transient windows first.
3. Retrieve a few authorized starting patches by descriptor distance. Fix
   discrete architecture per run. Tune only verified continuous controls,
   snapping to legal steps. Begin with a bounded grid or seeded random search.
   As a trial objective average 0.4 spectrum + 0.3 envelope + 0.2 grid +
   0.1 side distance across training strikes. Keep absolute gain and peak
   headroom as separate gates. Validate weights by listening, especially
   because grid and envelope overlap.
4. Cap the entire job at 32 candidate evaluations, 128 individual render
   attempts including failures and validation, or 60 seconds, whichever
   comes first. Reserve validation budget. Enforce cancellation and deadline
   in a local worker, stop after eight trials without 0.001 improvement,
   and return incomplete status on timeout or missing validation. Keep only
   parameter deltas, scores, provenance and review flags locally. No uploads,
   writing patches or device access.
5. Proposed pilot gate — compare against the unchanged starting patch and
   equal-budget random search on held-out pitches and velocities. Require
   median distance improvement of at least 10% over the starting patch
   (report ties separately for zero baseline), no regression versus random
   search, no clipping and sustained RMS within 2 dB of a calibrated reference
   per strike. Check repeatability and player preference in blinded,
   level-matched comparisons plus a separate normal-gain playability check.
   Report failures by instrument family. Thresholds need empirical calibration.

## Candidate research and licensing

These are options for evaluation only. Review exact revisions, dependencies,
weights, data rights and redistribution terms independently before adoption.
No models or third-party code were copied into this experiment.

| Candidate and primary evidence | Finding and implication |
|---|---|
| [librosa spectral centroid](https://librosa.org/doc-playground/latest/generated/librosa.feature.spectral_centroid.html) and [ISC license](https://github.com/librosa/librosa/blob/main/LICENSE.md) | Useful for spectral features. Match magnitude versus power conventions, padding and window settings before comparing implementations. |
| [Essentia licensing](https://essentia.upf.edu/licensing_information.html) | Audio analysis alternative. Project describes AGPLv3 and proprietary licensing. Review distribution and model terms before integration. |
| [Demucs](https://github.com/facebookresearch/demucs) | Original MIT repository archived in 2025. Broad stem separation can leave multiple instruments in “other”. Prefer a dry solo. For separately authorized material only, compare local harmonic/percussive masking or stem estimates against known isolated controls. Masking can strip attacks and separation can leak other instruments. Reject contaminated results. |
| [Sound2Synth paper](https://ijcai.org/proceedings/2022/682) and [repository](https://github.com/Sound2Synth/Sound2Synth) | FM parameter estimation research. No clear reuse license verified in the repository reviewed. Treat as reference only. |
| [FM-SynAPSE](https://github.com/DBraun/SynAPSE) | MIT repository for joint DX7 parameter/audio embeddings and retrieval. A retrieval precedent. DX7-specific results do not establish MONTAGE FM-X, AWM2 or AN-X compatibility. |
| [Optuna](https://github.com/optuna/optuna/blob/master/LICENSE), [CmaEsSampler](https://optuna.readthedocs.io/en/stable/reference/samplers/generated/optuna.samplers.CmaEsSampler.html) and [cmaes](https://github.com/CyberAgentAILab/cmaes) | MIT Optuna and MIT cmaes implementations. The documented sampler excludes categorical distributions. Evaluate CMA-ES within a fixed topology only if the render budget supports enough generations. |

A trustworthy local renderer and authorized validation set are the next
dependencies. Neither a valid parameter file nor simulated playback establishes
what an instrument sounds or feels like.

## Compare a private pair of WAV exports

This separate CLI reuses the envelope, spectrum and distance calculations
above at the original 48 kHz. It reads local files and prints JSON to stdout.
It cannot operate a DAW or check the source, control, license or instrument.
Only synthetic tests have run. Real ESP, hardware, recall and automation
evidence remain pending.

### Make three exports after session approval

1. Follow the [private ESP procedure](ESP_INTEGRATION.md#smallest-decisive-experiment)
   with an existing authorized, activated ESP and DAW. Disconnect the M6,
   disable external MIDI and sync, use low monitoring and a blank project.
   Solo one steady, dry, normally tuned Part with a clear fundamental. No
   backing tracks, click in the export, other notes, arp, time effects,
   processing, automation, sustain pedal or controller moves.
2. Set 120 BPM, 4/4, 48 kHz. Draw just note number 60, velocity 80, internal
   channel 1, from 2.1.1 to 2.3.1 (2.000 to 3.000 seconds). Export exactly
   1.1.1 through the start of 5.1.1 (8.000 seconds, including pre-roll and
   release). Select stereo WAV, IEEE float32 preferred, normalization,
   warping, dither and automatic tail extension off. Use identical export
   mode, gain, timing and format throughout. Leave over 1 dB peak headroom.
3. Export A at the starting value, then independently export A2 unchanged
   after full decay. Change only one visible parameter in ESP, for example
   Part 1 Volume from 90 to 45 if supported and confirmed on screen. Record
   the actual control name and both values. Export B. Keep all prints private
   outside the repository. Never use a duplicate of A as a real repeat.
4. From the repository root with NumPy available, substitute the local paths
   of the authorized exports in this command. Use `synthetic-test` instead
   for generated diagnostics. The evidence label is the caller's declaration.

```sh
python3 -B experiments/sound_match/compare.py /private/A.wav /private/B.wav \
  --repeat /private/A2.wav --evidence user-authorized-render
```

### Read the result

- Exit 0 means `comparable` under the numeric screens below. Omit `--repeat`
  to inspect a pair only. Then `repeat_control` is missing and no repeat
  variation has been established. Invalid input gives exit 2 and JSON with
  the failing pass. Discard partial measurements on failure. Incorrect CLI
  syntax gives usage on stderr.
- Check `repeat_quality` separately. `comparable` means the numeric screens
  passed and `repeat_control: measured` means A2 was analyzed. Neither verifies
  repeatability. Missing A2 leaves quality `unassessed`. Any normalized A2
  distance above 1e-10 triggers `indeterminate` and a warning naming the
  affected measurements, even at matching RMS. This conservative tolerance
  filters numerical roundoff only. Quantization alone may trigger it.
  `no_shape_delta_detected` means these descriptors agreed within tolerance
  for this pair. It gives no perceptual or causal guarantee.
- Each pass includes a SHA-256 of the audio payload for private identification,
  whole-export sample peak and headroom, pre-roll RMS (null for digital zero),
  onset from file start in 10 ms steps at 10% of sustained RMS and sustained
  RMS at 2.100–2.900 s. Other descriptors use 2.000–8.000 s, including
  silence, with attack relative to scheduled onset and tail relative to
  scheduled note-off. No time shifting or level correction is applied.
- Compare signed `B_minus_A.sustain_db` and `peak_db` with the corresponding
  `A2_minus_A` values. Negative means quieter. The absolute post-onset level
  difference ignores direction. Compare each gain-normalized shape distance
  to its own A2 distance. Treat changes similar to the control as unresolved.
  One repeat estimates variation only for these passes. It cannot establish
  statistical significance. Equal audio hashes can occur with deterministic
  independent renders. A steady half-amplitude synthetic test gave −6.0206 dB
  and normalized distances below 1e-10. No slider law is assumed.
- For the full manual trial, also obtain A3 and recalled B2 as described in
  [the acceptance procedure](ESP_INTEGRATION.md#score-each-run). Compare
  A against A3 and B against B2 separately. Check total A spread, B against
  the lowest A, and displayed recall independently. Report an approved
  summary with run ID, versions, format, routing, control path, before/after
  values, repeat spread, signed level change, shape distances, headroom,
  timing, warning flags and failures. Leave engine, hardware and programmatic
  control unverified without independent session evidence. Do not share WAVs,
  projects, credentials or private paths.

### Scope of the screens

Only separate regular files up to 4 MiB each, little-endian RIFF/WAVE with
up to 128 chunks, one ordinary fmt chunk and one data chunk, 384,000 stereo
frames at 48 kHz. Use matching signed integer PCM16/24 or IEEE float32.
Extensible WAV, compressed formats and RF64 are unsupported. Metadata is
optional. The reader checks outer chunk bounds and space for padding, and
requires at least four payload bytes for any `fact` or `LIST` chunk. It ignores
metadata contents, including declared sample counts, list types and nested
chunks. A comparable result does not certify metadata integrity. Re-export
unsupported files consistently.

The CLI rejects nonfinite samples, peaks at or above −1 dBFS, sustained
RMS below −60 dBFS, pre-roll RMS less than 30 dB below sustain, pre-roll
10 ms blocks above −20 dB relative to sustain, a block below that level
from 2.100 to 2.990 s, or a final 100 ms containing a block above −40 dB
relative to sustain. A Hann-windowed sustain must have at least 5% of its
power within 4 Hz of 261.63 Hz. Onsets must agree within 20 ms of A and
A2 sustained RMS within 0.5 dB of A. These heuristics target this diagnostic
only. They can reject valid complex sounds or miss shorter dropouts, earlier
clipping, extra notes, altered gate lengths and changed performance settings.
Confirm note, velocity, duration, tuning, gain, pedal and all unchanged
controls manually. No measured difference establishes its cause.

## Compare solo Parts and the actual Performance

Use one trusted local directory per matched single strike. Only use authorized
isolated exports or your own synthetic test signals. Keep WAVs and manifests
outside Git. Capture a comparable stock or known-good reference and a
candidate at identical note, velocity, output gain, pedal, controller,
scene and recording settings. Disable normalization and backing tracks.
Keep each sound's mix settings intact. Print each expected active Part solo
and separately print the actual full Performance on both sides. Soloing
can change shared effects, dynamics and routing. Never infer mix levels by
adding these solos.

Save this example as report.json with stock-part1.wav, candidate-part1.wav,
stock-performance.wav and candidate-performance.wav alongside it.

```json
{
  "parts": [1],
  "evidence": "user-authorized-render",
  "stock": {"setup": 1, "note": 60, "velocity": 80, "sustain_pedal": false,
            "start_ms": 2000, "end_ms": 3000, "duration_ms": 8000, "rate": 48000, "channels": 2},
  "candidate": {"setup": 1, "note": 60, "velocity": 80, "sustain_pedal": false,
                "start_ms": 2000, "end_ms": 3000, "duration_ms": 8000, "rate": 48000, "channels": 2}
}
```

Use synthetic-test for generated fixtures. Choose unique integer slots 1–16
and supply both files for each, e.g. stock-part4.wav and candidate-part4.wav.
Only listed slots are checked. Repeat in separate directories for other
notes (0–127), velocities (1–127) or setups (local matching ID 1–9999).
Both metadata objects must agree exactly. All other values are fixed above.
The tool cannot verify these declarations, ownership or file independence.
Use distinct regular files in a stable directory, no symlinks or hardlink
reuse. The 16 KiB JSON and up to 34 separate 4 MiB WAVs use fixed names.
The existing compare.py decoder requires matching stereo 48 kHz, eight
seconds, PCM16, PCM24 or float32 throughout. Metadata integrity is unchecked.

```sh
python3 -B experiments/sound_match/part_report.py EXPORT_DIRECTORY
python3 -B -m unittest discover -s experiments/sound_match
```

JSON on stdout. Exit 0 means measured, 1 means review warnings (including
missing files), 2 means invalid input. Missing sides and unavailable deltas
are null. All deltas subtract stock from candidate, in dB or ms. Silence
has null logarithmic levels. Use these screening conventions for triage.

- Stereo RMS covers the scheduled hold (2–3 s) and the entire 2–8 s window
  including silence. Differences over 3 dB in either direction flag roughly
  a doubling or halving of mean power. Peak and headroom cover all eight
  seconds. Peaks at or above −1 dBFS flag limited margin. A rail flag means
  within one positive integer step of full scale or float magnitude ≥1.
  Neither sample peaks nor RMS prove clipping history, true peak or perceived loudness.
- Use 10 ms stereo RMS blocks. A maximum held block below −60 dBFS or
  pre-roll reaching 1% of that maximum with nonzero energy makes timing
  uncertain. Onset is the first 10% crossing relative to scheduled key-down.
  Attack runs from there to the first 90% crossing. Release measures from
  key-up to the end of the last block at or above 1%, zero if none. Activity
  in the final 100 ms leaves release unknown. Echoes, delays, brief noise
  and modulation can all change these numbers. No alignment is applied.
- Count simultaneous solo blocks from key-down using each solo's own 1%
  threshold. Report maximum concurrency and time with at least two active
  Parts overall and after key-up. Missing or uncertain solos suppress that
  side's overlap estimate. Increased concurrency or more than two extra
  blocks of overlap, delay, attack or release prompt review. These are
  resolution-based prompts. Intentional layering may produce every flag.
  This cannot establish masking, identify a missing component inside a
  mix, or grade musical quality.

No repeats are assessed here. Keep [paired controls](#compare-a-private-pair-of-wav-exports)
and [strict gain checks](GAIN_CALIBRATION.md) separate and unchanged.
A clean report never authorizes gain changes, identifies an engine or
replaces audition. There is no renderer, upload or adjustment step.
