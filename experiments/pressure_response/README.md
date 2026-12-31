<!-- FILE: experiments/pressure_response/README.md -->
# EH · Synthetic held-level diagnostic

Run from the repo root with Python 3.10+ and the existing NumPy dependency.

```sh
python3 -B -m experiments.pressure_response.diagnostic rising
python3 -B -m unittest experiments.pressure_response.test_diagnostic
```

The CLI takes one fixed case name. It generates two in-memory, phase-distinct
440 Hz test tones with a 0.02 dB repeat offset. Only JSON is printed.
No external audio input, saved WAV, playback, MIDI event or device interaction.
The internal measurement helpers are for these fixtures only.

Each pass declares note 69 at initial velocity 80, held from frame 48000
to 336000 exclusive. Six successive one-second intervals declare pressure
0, 32, 64, 96, 127 and return to 0. Each measurement uses the middle
600 ms [start + 9600, end − 9600) of that interval. Timing and velocity
are declarations, never inferred from audio or independently verified.
The [Sound Match decoder](../sound_match/compare.py) and block RMS helper
are reused for 8 s, 48 kHz stereo PCM16. This separate protocol requires
identical channels and silent outer seconds. It does not use the shorter
Sound Match note window or establish any comparison or gain approval.

## Reading the result

- Invalid inputs exit 2. Examples are silent, clipped and mistimed.
  Reject identical PCM repeats, peaks at or above −1 dBFS, inactive
  100 ms held blocks (RMS or standard deviation below 0.001) and gaps
  of 50 ms or longer below 0.001 absolute amplitude.
- Valid measurements exit 0, including inconclusive results. Inspect
  status and reason. Each stage reports sample peak and RMS in dBFS.
  Relative dB subtracts each pass's own starting RMS. Repeat spreads
  show absolute differences in raw and relative levels at every stage.
- Return drift, either repeat spread or the range of six 100 ms RMS
  blocks within a measured window above 0.10 dB makes the result
  inconclusive. The drift and unstable cases exercise these limits.
- Flat requires every change within 0.10 dB. A measurable response
  requires at least one shared stage changing by at least 0.50 dB in
  both passes. The intermediate small case remains inconclusive.
  Rising and falling require each step above 0.10 dB in magnitude in
  the same direction. The turn case has both directions in both passes.
  Other shapes remain unresolved. The return is excluded from shape.

These are experimental thresholds for the synthetic level test only.
Distinct PCM does not establish independent recording provenance.
A repeated envelope can mimic pressure. A flat level can hide timbral or
pitch movement. No claim about pressure causality, note isolation, routing,
Yamaha support or response follows. DX and EE remain separate. Per-note
testing would require separate input evidence and an untargeted control.
