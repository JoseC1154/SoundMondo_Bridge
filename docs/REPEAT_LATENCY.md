<!-- FILE: docs/REPEAT_LATENCY.md -->
<!-- SoundMondo Bridge | repeat delay diagnostic | source signature: smbridge-latency-docs-v1 -->
# Can one constant delay explain a repeat difference?

**Diagnostic only. Keep the original repeat warning and stop gain calibration.**
The published comparison measures changes relative to fixed time windows.
That is useful for timing reproducibility. Its normalized shape warning alone
cannot distinguish a shifted waveform from a change in the instrument.

## Reproduction

Run from the repository root with Python and NumPy.

```sh
python3 -B -m unittest discover -s experiments/sound_match -v
```

Before implementing alignment, the unchanged comparison CLI was run with
the original synthetic `test_compare.tone()` as A and B, and a delayed copy
as A2, exported to separate float32 files. Both repeats were indeterminate.
The diagnostic CLI tests reproduce the A/A2 pair. All measurements below
are synthetic. No private audio was examined.

| Delay samples | Delay ms | Raw onset Δ ms | Raw sustain Δ dB | Raw envelope | Raw spectrum | Raw time-frequency | Aligned max shape |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 31 | 0.645833 | 0 | −0.001655 | 0.00407456 | 0.00003155 | 0.00059687 | 0 |
| 47 | 0.979167 | 0 | −0.004733 | 0.00467167 | 0.00004946 | 0.00090598 | 0 |

Peak and stereo distance were unchanged. The onset estimate uses 10 ms
blocks. A sub-ms shift can change both the samples inside each block and
the phase at the edges of the sustained RMS window. Windowed spectra move
with the attack and tail. The original 1e-10 repeat screen detects these
differences. This establishes a possible confound only. Similar RMS changes
in another session cannot identify the waveform, offset or cause.

## Private use after separate authorization

First retain the complete [raw comparison](AUDIO_ANALYSIS.md#compare-a-private-pair-of-wav-exports).
Compare only separate unchanged A and A2 passes from the same setup. Never
substitute a changed parameter pass. Use the same 8 s, 48 kHz stereo WAV
protocol and matching format. The evidence label is a caller declaration.

```sh
python3 -B experiments/sound_match/latency.py A.wav A2.wav --evidence user-authorized-render
```

For generated probes use `--evidence synthetic-test`. JSON goes to stdout.
Keep payload hashes private. No aligned WAV is written. Raw and aligned
deltas use repeat minus baseline. Positive lag means the repeat is later.
Never supply aligned values as evidence to [gain.py](GAIN_CALIBRATION.md).

## Conservative interpretation

1. Validate the original files and measure both unchanged with the comparison
   harness. Stop for invalid data or failed headroom (exit 2), or raw onset
   disagreement over 20 ms or sustained level difference over 0.5 dB (exit 1).
2. Score integer offsets separately in each channel using signed dot products
   with zero extension and fixed full-file energy normalization. Search ±96
   samples, retaining the outer half as a guard against boundary choices.
   Require a unique best lag in each channel with best minus runner-up above
   1e-8, the same lag on both sides, and magnitude at most 48 samples (1 ms).
   The margin is a conservative tie screen, not calibrated confidence. Silent
   channels, ties, disagreement and out-of-range peaks stop without alignment.
3. Shift both channels together in memory. No wrapping, warping, fractional
   interpolation, phase correction or gain adjustment. Rerun the measurement
   screens. Show raw and aligned results when available. Check exact decoded
   sample equality in both directions, including zero-filled edges. Report
   the maximum absolute residual each way. A better score alone cannot pass.
4. Exit 0 means identical PCM or exact consistency with one integer shift.
   Even an exact shift could be a real change in onset timing. Neither the
   source of latency nor unchanged synthesis can be inferred. Exit 1 means
   indeterminate. Review the reason and retain raw evidence. All outcomes
   keep gain authorization false.

A fractional delay, dither, random phase, modulation, changed dynamics,
channel skew or small pitch change can leave residuals. The diagnostic
cannot classify their cause. The tests include a half-sample tie, opposing
channel offsets, attack and phase changes, level and harmonic changes,
clipping, edge loss and out-of-range lag. The original thresholds and
provenance requirements remain in force.
