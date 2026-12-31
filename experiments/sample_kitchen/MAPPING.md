<!-- FILE: experiments/sample_kitchen/MAPPING.md -->
# Nine-cell abstract mapping

From the repository root with Python 3.10+ on POSIX, run

```sh
cd experiments/sample_kitchen
python3 -B proof.py grid | python3 -B mapping.py plan | python3 -B mapping.py validate
```

Omit the last pipe to inspect the map. Each command reads at most 16 KiB
of JSON on stdin when input is required. Validation exits 2 on invalid
input and 0 for the exact abstract plan only. Object key order and JSON
whitespace are immaterial. The SHA-256 values bind canonical JSON with
sorted keys, compact separators and a final newline.

The existing dry-run grid defines nine future source slots, indexed
from zero in root-major order. Each row has inclusive note and velocity
bounds. Midpoint ties go to the lower center.

| Root | Notes | Velocity 40 | Velocity 80 | Velocity 120 |
|---|---|---|---|---|
| 48 | 48–54 | 1–60 | 61–100 | 101–127 |
| 60 | 55–66 | 1–60 | 61–100 | 101–127 |
| 72 | 67–72 | 1–60 | 61–100 | 101–127 |

Outside this note span there is no mapping. Velocity zero is excluded.
No crossfades, normalization or gain changes. The planner never reads,
creates or alters audio. The indices identify planned cells only.
They cannot prove sample identity, measured pitch, velocity or levels.
There is no interpolation or playback engine.

The existing nine-cell estimator assumes 88,200 frames of mono PCM16
at 44.1 kHz per slot. Its five unknown budgets remain blocking. The
validator rejects user-supplied limits or overrides. No device fit,
Yamaha encoding, capture, import, transfer or export is qualified.

From the repository root run the regression suite with

```sh
python3 -B -m unittest experiments.sample_kitchen.test_mapping experiments.sample_kitchen.test_resources experiments.sample_kitchen.test_proof experiments.sample_kitchen.test_derivative
```
