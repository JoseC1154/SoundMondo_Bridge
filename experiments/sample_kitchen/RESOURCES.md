<!-- FILE: experiments/sample_kitchen/RESOURCES.md -->
# Sample Kitchen · dry resource estimates

Run from the repository root using Python 3.10+ and the standard library.
The CLI accepts only built-in profiles or one UTF-8 JSON plan on stdin.
It prints JSON and never reads samples, starts capture or writes files.

```sh
tool=experiments/sample_kitchen/resources.py
python3 -B "$tool" profile one
python3 -B "$tool" template nine | python3 -B "$tool" estimate
python3 -B -m unittest experiments.sample_kitchen.test_resources
```

Edit the template values to model another scenario. Input is limited to
16 KiB with exact fields, integer counts and no duplicate keys. Invalid
plans exit 2. Exit 0 means the estimate was computed. Always inspect
`budget_or_mapping_stops` and `target_status`. Even with every local budget
satisfied, actual import remains blocked and unverified.

## Capture and map assumptions

| Profile | Roots × strikes | Logical samples | Original PCM bytes | Session seconds |
|---|---:|---:|---:|---:|
| one | 1 × 1 | 1 | 176,400 | 2.5 |
| nine | 3 × 3 | 9 | 1,587,600 | 22.5 |
| 15x3 | 15 × 3 | 45 | 7,938,000 | 112.5 |
| 30x6 | 30 × 6 | 180 | 31,752,000 | 450 |
| 88x12 | 88 × 12 | 1,056 | 186,278,400 | 2,640 |

These are editable scenarios. The first two mirror the [M1 proof](README.md)
root and velocity labels. The larger examples distribute roots over MIDI
21–108. Each key or velocity row is [center, low, high] inclusive, ordered
by unique increasing center inside its band. Audit all notes within the
declared key span and strikes 1–127. The subset uses notes 1–127. Gaps and
overlaps stop mapping. Narrow spans make no claim outside the requested range.

Multiply roots × velocities by round-robin takes (1–16), pedal states
(1–2), articulations (1–16) and pressure variants (1–16). These are
independent capture dimensions, capped at one million samples for this
experiment. A pressure variant is a separate take of a held-note gesture.
The count gives no assurance the target can switch or interpolate variants.

Timing defaults to 100 ms pre-roll, 1,100 held, 700 release and 100 post-roll
plus 500 ms non-recorded overhead per take. Each field accepts 0–60,000 ms
with positive hold. Session time assumes sequential takes without retries.
Round the entire captured interval up once to whole frames per take.
Times are nominal. PCM bytes equal frames × samples × channels (1 or 2)
× bytes per sample (2, 3 or 4) at 44,100 or 48,000 Hz. Copies (0–16)
are full-length same-format derivatives, separately budgeted without
multiplying mapped samples. No normalization, trimming, oversampling,
WAV headers, filesystem overhead or Y2L packaging is modeled.

Model one mono or stereo Key Bank per logical sample. For each variant,
flatten root-major then velocity-minor. Split sequentially into groups
of `banks_per_group`, starting a new proposed Waveform per group and never
mixing variants. The default packs one variant into one proposed group.
Actual partition feasibility and selector routing require independent review.
The user may supply local budgets for total PCM bytes including copies,
session milliseconds, total Key Banks, Key Banks per Waveform and total
Waveforms. Null means unknown and stops planning. A group size is a choice,
never a device ceiling. No available memory or container size is inferred.

## Hybrid voice stress scenario

Enter disjoint counts of notes held by fingers, sustained after key-up and
still sounding in release (0–512 each). Enter simultaneous per-note voice
costs (0–128 each, sampled user AWM2 required). Count sounding Elements or
other known costs, including unison where applicable. All layers are assumed
to sound on all these notes. Multiply the user layer cost by the maximum
key and velocity overlap product as a conservative stress case. Do not
pre-count those same overlaps in the layer cost. Exclusive velocity zones,
alternate takes and other mutually exclusive variants add no concurrency.
For simultaneous variants increase the layer costs explicitly. This model
cannot predict actual voice stealing, processor load or active host limits.

Example: 8 held + 5 pedal-held + 3 releasing with 5 preset and 4 user
AWM2 layers means 80 preset and 64 user voices on hardware. ESP would
require 144 from its shared AWM2 pool, over its documented maximum of 128.

## Yamaha evidence

- [MONTAGE M Operation Manual v3.00 K0](https://data.yamaha.com/files/download/other_assets/2/2172442/MONTAGE-M_operation_manual_En_v300_K0.pdf#page=325),
  pp. 325–327 describes Key Banks, stereo and note/velocity limits. Pages
  591 and 594 describe full conditions. Numeric Key Bank and Waveform
  ceilings remain unverified. Page 600 lists separate 128 preset AWM2,
  128 user/library AWM2, 128 FM-X and 16 AN-X maxima.
- [ESP Manual v3.0.1 p. 8](https://data.yamaha.com/files/download/other_assets/0/2232310/ESP_manual_En_v301_D0.pdf#page=8)
  lists adjustable ceilings in MONTAGE M mode of 128 combined AWM2, 128
  FM-X and 16 AN-X. Buffer cache is separate. These estimates do not apply
  to MODX M or other unreviewed versions.
