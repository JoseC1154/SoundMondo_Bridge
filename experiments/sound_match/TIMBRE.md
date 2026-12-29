<!-- FILE: experiments/sound_match/TIMBRE.md -->
<!-- SoundMondo Bridge | offline timbre ranking | source signature: smbridge-timbre-guide-v1 -->
# Compare isolated keyboard test notes

Run offline on a trusted local POSIX directory of permitted, isolated prints.
Use headphones and an independent listening check before choosing any sound.
This experiment produces descriptive targets for planner review. It cannot
identify an instrument, derive a patch, choose a specific effect, or certify a match.

## Input

Use one original test strike per file, MIDI 60 on channel 1 at velocity 80,
120 BPM 4/4, key down at 2 s and up at 3 s, no pedal, 8 s total. Optionally
add a separate velocity 40 strike for **every** source. Match routing,
controllers, gain staging, note timing and playback conditions. No backing,
normalization or processing after capture. Compare equivalent dry conditions
separately from intact wet sounds. Document any bypass choices locally.
Use a distinct print per cell, stereo float32 48 kHz WAV, at most 4 MiB each.
Standard takes exactly 384000 frames. For the observed Studio One length use
"studio" throughout with 383998 frames and a matching fact count. Never pad.

From the checkout, point the command at a trusted working directory with
ref-80.wav, c1-80.wav and c2-80.wav. Set matched and isolated true only if
you can attest to the conditions above. The CLI reads job JSON from stdin
(up to 8192 bytes), reads fixed basenames only, and emits JSON on stdout.

```sh
script="$PWD/experiments/sound_match/timbre.py"
cd "$PRINTS" || exit 1
python3 -B "$script" <<'JSON'
{"mode":"standard","evidence":"authorized-local","effects":"dry","matched":true,
 "isolated":true,"candidates":2,
 "prints":[["ref",60,80,"dry"],["c1",60,80,"dry"],["c2",60,80,"dry"]]}
JSON
```

Use 1–4 sequential candidates. Rows must follow source order with velocity
40 before 80 when both are present. File names follow ROLE-VELOCITY.wav.
Use "synthetic" for generated fixtures. Metadata is asserted, never authenticated.
Exit 1 rejects the whole batch. Exit 0 includes ambiguous and single comparisons.

## Interpretation for a planner

* Read planner.targets in velocities order. Each gives relative held power
  shares for harmonics 1–8 and the remaining harmonic bands combined, plus
  upper_to_low_db (3+ versus 1–2, numerator floor 1e-8) and full post-onset
  centroid. Harmonic shares omit residual energy. This broad tilt proxy can
  guide brighter or darker audition choices.
* attack90_ms is first 90% of peak frame, late_minus_early_db compares
  700–1000 to 100–400 ms after note-on, sustain_fraction is late RMS
  relative to peak frame, tail20_ms is last release frame at −20 dB or
  above. Resolution is 10 ms. movement_db measures detrended held 50 ms
  log-level scatter. Movement, stereo side share and tail can suggest what
  to audition with effects enabled. Envelope, layering and processing can
  all contribute. No effect attribution follows.
* Raw held RMS and peak dBFS stay outside the distance. Velocity response
  reports 80 minus 40 held dB and centroid Hz when available. One strike
  per velocity cannot establish a curve. Distances average seven equal
  terms over velocities. Harmonic and broadband spectral total variation,
  mean normalized in-gate envelope difference and absolute side-share
  difference are combined with absolute attack, tail and movement differences
  scaled by 250 ms, 1000 ms and 6 dB respectively and capped at one.
  Scales and the 0.01 lead required at every velocity are exploratory
  heuristics. A conflict or near tie yields ambiguous and no preferred
  candidate. A sole candidate has no rank preference. Even the closest
  candidate may be far away. This is audition order only.
* Uses [the paired analyzer](compare.py) for bounded WAV decoding, individual
  headroom, onset, sustain, tail and expected-note checks and [normalized
  features](match.py). The standard mode lacks Studio One’s sample-level
  onset test. Further screens require a connected envelope and, per
  energetic channel, at least 15% fundamental power, peak within 1.5 Hz
  of MIDI 60 and 95% power within ±4 Hz of harmonic centers during
  2.1–2.9 s. Active 100 ms windows require 85% within ±20 Hz. These
  intentionally reject many noisy, layered, modulating, slow or inharmonic
  sounds. Same-pitch layers, octave mixtures, quiet events or small detuning
  can still evade screening. No source separation or proof of isolation.
  No repeat control here. Keep supervised audition and gain gates independent.

Run from the checkout with NumPy installed. Tests synthesize single tones
and rejection cases in temporary directories only.

```sh
python3 -B -m unittest discover -s experiments/sound_match -p 'test_timbre.py'
python3 -B -m unittest discover -s experiments/sound_match
```
