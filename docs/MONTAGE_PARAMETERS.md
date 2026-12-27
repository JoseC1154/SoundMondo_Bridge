<!-- SoundMondo Bridge | Performance planning | source signature: smbridge-parameters-v1 -->
# Performance planning v1

This offline prototype describes a sound for Designer and Editor review. It cannot
load a Performance, write MIDI, approve conversion or produce a sound download.
Use Python 3.10+ from the repository root.

```sh
python3 -m synth_intelligence.brief "Warm keys with slow pad"
python3 -m synth_intelligence.brief "Bright keys with soft pad" --model MODX
python3 -m unittest synth_intelligence.test_spec
```

The grammar accepts warm or bright keys with a slow or soft pad, ignoring
case and outer whitespace. Additional instructions fail so they cannot be
silently lost. These original sketches use placeholder stock roles. Warm
requests a 6 ms attack and bright requests 2 ms. Slow adds a 480 ms pad
attack and soft a quieter 180 ms pad. These are hypotheses for audition.
Changing attack alone cannot establish brightness.

## Evidence register

Reference IDs identify documentation baselines. Confirm the actual firmware
before attempting any mapping. Online Operation Manual sections may change.

| Baseline | Yamaha evidence | Scope |
|---|---|---|
| M-QG-B0 | [MONTAGE M Quick Guide B0, specifications p. 48](https://usa.yamaha.com/files/download/other_assets/0/1609570/MONTAGE-M_QG_En_B0_web.pdf#page=48), [AWM2 Part Common](https://manual.yamaha.com/mi/synth/montage_m/en/om02screenparameters0080.html) | Up to 128 AWM2 Elements with extended mode, otherwise eight. FM-X has eight Operators and 88 algorithms. AN-X has three oscillators and noise. |
| M-QG-B0 | [Performance screen, Keyboard Control Switch and Mixing](https://manual.yamaha.com/mi/synth/montage_m/en/om02screenparameters0050.html), [Utility, Quick Setup](https://manual.yamaha.com/mi/synth/montage_m/en/om02screenparameters0320.html), [Scenes](https://manual.yamaha.com/mi/synth/montage_m/en/om01basicoperation0080.html) | 16 addressable Parts. Quick Setup lists Keyboard Control for 1–8 and Part Mode for 1–16. The planner limits the simultaneous group to 1–8. An off Part can still play individually when selected. Eight Scenes. |
| MODX-RM-C0 | [Original MODX Reference Manual C0, pp. 52 and 55](https://data.yamaha.com/files/download/other_assets/2/1192582/modx_en_rm_c0.pdf#page=52), [Owner’s Manual A0, p. 75](https://data.yamaha.com/files/download/other_assets/5/1162395/modx6_modx7_modx8_en_om_a0.pdf#page=75) | Keyboard Control 1–8, mixer 1–16, eight Scenes. AWM2 up to eight Elements, FM-X eight Operators and 88 algorithms. No AN-X or onboard Ribbon. Excludes MODX+, MODX M and original MONTAGE. |
| Voice budgets | [MONTAGE M polyphony](https://usa.yamaha.com/products/music_production/synthesizers/montagem/index.html), original MODX Owner’s Manual above | M has separate maxima of 128 preset AWM2, 128 user AWM2, 128 FM-X and 16 AN-X. MODX has 128 AWM2 and 64 FM-X. Do not pool engines or predict held notes from Part count. |
| Bridge tree 8253a653 | [Sound design §3](SOUND_DESIGN.md), [volume verifier](../sound_designer.py), [Bridge scope](../README.md#sound-designer-layer-volume-mixer-preview) | Reviewed recent legacy AWM2 Part volume uses payload offset 0x24. The verifier checks the native low byte at 0x11 of the 0x10–0x11 field. Common and Part glide have distinct switches. No mapping is executed here. |

The eight-Part group is a conservative planning boundary. Quick Setup alone
does not prove every firmware mode. The legacy general gate separately needs
eligible contiguous AWM2 Parts from 1, known banks, effects and fields, and
other existing checks. A scene proposal, FM-X design or valid model profile
grants no exception. Native review still requires an exact approved fingerprint.

## Designer and Editor contract

Call `synth_intelligence.brief.draft(text, model)` for a fresh JSON-compatible
dictionary. Use the printed example as a complete template. On each revision
run `synth_intelligence.validate(plan)` on the decoded object. It returns
`None` or raises `ValueError`. Reject duplicate JSON keys at ingestion.
Treat all text as inert descriptions. Preserve the original and assign a new
revision. Never infer conversion eligibility from validation.

- `performance/1` is closed at every object. Common includes the original
  brief, name, revision, target peak margin in dB, stress test and glide.
  At least one Part must be keyboard controlled. Null glide reasons mean off.
  An explicit reason enables Part glide and requires Common glide. Imported
  hardware settings need separate review before applying this design policy.
- Part IDs are one-based. Inclusive MIDI notes span 0–127 and note-on
  velocities 1–127. Use ascending intervals. Each Part needs room for three
  distinct calibration velocities. Response, envelope targets (0–30000 ms),
  volume (0–127) and headroom (1–24 dB) are design constraints. Milliseconds
  and percentages have no assumed raw encoding. AWM2 declares one bank and
  active Element count, FM-X the algorithm and slot count, AN-X the active
  oscillator count and noise switch. Resolve extended mode separately.
- Every Part references one declared comparison dependency. Stock and
  authorized user labels are requests for material. They establish neither
  availability nor rights. Obtain the authorized source and record its
  version and digest privately before use. No sample data belongs here.
- Each named control has one proposed Part destination or explicit null for
  unused. This includes Ribbon, switches 1/2, pitch bend, sustain, foot
  controllers 1/2 and an assignable knob. Null makes no claim about an
  existing device assignment. Super Knob is mandatory. Start is percent
  of travel, with descriptions at 0/50/100 and a curve. Switches use off/on.
  Scenes describe desired Super Knob positions only. Check actual memory
  flags, Common knob links, Part destinations, polarity and ratios separately
  using [Common Edit](https://manual.yamaha.com/mi/synth/montage_m/en/om02screenparameters0060.html).
- Controls and Scenes begin `proposed` with null evidence. `programmed`
  requires source, version and checked readback references with null audition.
  `verified` additionally requires a hardware audition record. Validation
  checks shape only. Editor must independently match those records to the
  revision, model and firmware, and reset claims after edits. Mock tests
  cannot establish hardware verification.

## Audition still required

1. Match each Part to a comparable authorized stock reference. Solo at the
   same note, soft/medium/hard velocities, controller state, output and gain.
   Compare peak and relative loudness. Preserve stock gain structure. Inspect
   Element or carrier output, velocity curves, envelope, filter gain, inserts,
   dry signal, sends, returns and master before adjusting volume.
2. Combine the layers. Confirm clear attack and gentle bloom across the
   keyboard. Repeat sustained chords through release tails and listen for
   voice stealing. Sweep Super Knob through both Scenes and pedal extremes.
   Check the proposed 6 dB peak margin against a fixed digital meter and
   log deviations. Keep the lead steady and monitor quietly.
3. Record readback, listening results and remaining issues separately.
   This prototype has no measurements, detailed engine programming, effect
   routing, device adapter or UI integration. See [the handoff](../AGENTS.md)
   for the existing player-confirmed audition boundary.
