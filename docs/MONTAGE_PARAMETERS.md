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
   routing or device adapter. The local Designer only displays proposals. See [the handoff](../AGENTS.md)
   for the existing player-confirmed audition boundary.

## Local Designer preview

Run `python3 bridge.py`, open Designer on the local Bridge and choose **Preview plan**.
The four combinations above work for MONTAGE M and the original MODX. A brief
produces a proposal for review. No sound or draft file is created. A future
playable file would need independent verification before keyboard editing.

For a whole Performance the panel adds optional `scope` set to `performance` to the original request
`{"brief":"Warm keys with slow pad","model":"MONTAGE M"}`, to
`/api/designer-plan` as `application/json`. The local Host and matching
HTTP Origin are required. The server accepts one UTF-8 JSON object up to
1024 bytes with unique keys. The whole Performance response is the validated `performance/1`
manifest. The brief stays in memory and the panel never calls the converter,
MIDI or a model service. Changing any input clears the proposal.

For [Part requests](../README.md#designer-request-preview-local-only), the
same endpoint returns only a validated request receipt. Neither the Part
description nor a source revision label establishes verified settings,
source availability, slot occupancy or preservation of other Parts.

MODX M is a separate planned target. Yamaha documents .Y2U User files and
.Y2L Library files for [MODX M](https://data.yamaha.com/files/download/other_assets/0/2584700/MODX-M_operation_manual_En_C0.pdf#page=52)
and [MONTAGE M](https://manual.yamaha.com/mi/synth/montage_m/en/om01basicoperation0240.html).
Those file formats give no evidence of direct Bridge Sync or parameter mapping
on MODX M. Both remain unverified. Do not select original MODX as a substitute.

Run `python3 -B -m unittest test_bridge.PlanningEndpointTests` for HTTP checks.
With a local Bridge running and Playwright available, run
`node test_designer_plan_browser.cjs`. Set BRIDGE_URL and CHROMIUM_PATH
for a different local port or an existing Chromium executable. The test uses
a fresh browser context and intercepts Web MIDI. It tests rendered proposals,
input changes and failures. It establishes no hardware or listening result.

## Offline Editor inspection

From the repository root, run
`python3 -B -m synth_intelligence.inspect_performance CAPTURE.syx` on a
trusted, stable regular file. Keep stdout private because the JSON contains
Performance and Part names. Exit 0 returns `performance-inspection/1`.
Exit 2 rejects an invalid file without returning partial settings. For
in-memory use call `inspect_capture(data)` with immutable bytes. It raises
`ValueError` on rejected data. No writing, Sync, MIDI or device query occurs.

Evidence comes from the [MONTAGE M Data List H0](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf)
Common and Part tables, `legacy_m6_layout.py`, `legacy_forge_readback.py`,
the native Part and AWM2 pair experiments, and observed M6 layouts. Payload
offsets below are hex. Words use two seven-bit bytes, high first.

| Address | Stored observation |
| --- | --- |
| 06 or 1p / 00 00 00 | 20-byte Performance or Part title, printable ASCII with space or NUL padding |
| 06 00 02 00 | Volume at 06, raw pan at 08 |
| 1p 00 01 00 | Keyboard Control and mute bytes at 02 and 03, independently |
| 1p 00 02 00 | Volume, raw pan, reverb send, variation send, dry level at 10, 12, 14, 16, 18 |
| 06 or 1p / 05 rr 00 | Controller Box switch word at 00. List enabled row numbers 1–32 only |
| 2p or 3p family | AWM2 or FM-X engine blocks for zero-based slot p |

The decoder accepts only Device Number 1 Performance dumps with the observed
1.2.0 bulk version and four complete ordered address/length inventories:
one AWM2 Part, two mixed Parts, or two observed eight-Part mixed layouts.
The layout digest covers addresses and sizes only. Field values come from
the input. All frames must validate. The supported subset limits pan to
1–127, other reported levels to 0–127 and switches to 0 or 1. Unknown
layouts, including AN-X, are excluded. The version word does not identify
installed firmware. Untested payload fields remain opaque. Enabled rows
do not prove effective routing and mix levels do not prove audibility.
The report never grants write eligibility or certifies the entire file.

Run `python3 -B -m unittest synth_intelligence.test_inspect_performance`.
Set `SMBRIDGE_INSPECT_FIXTURE` to the private player edit for the optional
CLI regression. In the local Bridge, import a .syx in **Library**, open **Editor**, select
the snapshot and choose **Inspect snapshot**. Only this action posts the
selected bytes to the same loopback origin at `/api/editor-inspect`.
The endpoint retains the three-second body deadline. Alongside those
four structural profiles, Editor and Home support three exact SHA-256
identities at two additional lengths via `editor_snapshot.inspect_editor`.
The CLI, Expression audit and Sync allowlists are unchanged.

| Source | Bytes / packets | Additional read-only checks |
|---|---|---|
| Classic 80's DX7 EP factory | 15,942 / 241 | Part 1 FM-X Algorithm 13, OP7 level 80, Reverb Send 12 |
| Velvet Relay EP draft | 15,942 / 241 | Same stored title and algorithm, OP7 level 72, Reverb Send 21 |
| Dusk Glass EP draft | 25,541 / 379 | Part 1 AWM2 volume/reverb/variation 36/54/0, Part 2 FM-X Algorithm 67, OP1 level 64, both keyboard-controlled and unmuted |

See the [reviewed identities](../README.md#midi-and-private-sounds) and
[native field evidence](../experiments/native_part/READBACKS.md). Every
packet must pass framing and checksum checks. Both optional Common rows,
98 shared rows per Part and complete expected engine inventories are required
for these exact identities, along with bulk version 1.2.0 and valid stored
fields. A changed copy, unsupported revision or contradiction yields no
settings. Sparse native captures remain unqualified. Missing slot evidence
never implies a vacant Part. Operator level cannot establish loudness or
carrier role.

Run `python3 -B -m unittest test_editor_snapshot` for synthetic HTTP and
simulated Editor/Home coverage. Only tests substitute synthetic identities.
Private confirmation still requires inspecting the three exact original
files offline with no instrument connected and checking the table above.

The endpoint never opens a supplied path or saves the request. The view
checks the returned digest, renders text only and clears when the source
changes or leaves the queue. It cannot observe subsequent changes to the
file on disk or the instrument. Reimport the new snapshot to inspect it.
Run `node test_editor_browser.cjs` against the local Bridge with Playwright.
The optional private fixture variable above enables real capture coverage.
