<!-- SoundMondo Bridge | offline audio feasibility | source signature: smbridge-audio-analysis-v1 -->
# Sound matching from isolated instruments

**Recommendation** — start by ranking authorized, locally rendered candidates
for a single isolated sound. Show the player which attributes differ and let
them audition alternatives. A close measurement cannot identify a unique
Performance. Layers can mask one another, gain and filtering can compensate
for source differences, and one strike reveals little about velocity curves,
key ranges, controls or the distinction between release and reverb.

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
