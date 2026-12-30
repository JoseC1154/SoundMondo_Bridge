<!-- FILE: synth_intelligence/SEMANTIC_PLAN.md -->
# From a tone request to a MONTAGE M listening plan

Use this offline Python module to plan one Part. The example asks for a rounded
strike, longer tail and wheel vibrato, then checks both effect paths. No source
or provider is required. Run from the project root.

```sh
python3 -B -m synth_intelligence.semantic_plan <<'JSON'
{"schema":"tone-request/1","model":"MONTAGE M","brief":"warm electric piano","engine":"FM-X","part":2,"attack":"softer","release":"longer","modulation":"vibrato","effects":["reverb","chorus"],"controller":"wheel_vibrato"}
JSON
```

Read the steps in order. Start dry at matched listening level. On FM-X, first
identify which operators reach the output and which modulate them. Listen for
a prompt onset at low velocity and a distinct strike at stronger touch. Check
key-up with and without the pedal. Then compare each effect in isolation.
For wheel vibrato, check stable pitch at rest, a controllable excursion and
a clean return. The plan supplies questions and references. It never supplies
new values to a device or validates a playable result.

## Contract

Every example key is required. The existing planner JSON parser bounds input
to 1024 UTF-8 bytes and rejects duplicate fields, floating point and nonfinite
numbers. Invalid requests exit 1. Use one value per dimension.

| Field | Choices |
| --- | --- |
| brief | warm or bright followed by piano, electric piano, strings, pad or bass |
| engine | AWM2 (Normal only), FM-X or AN-X |
| part | integer 1–16, a proposed slot without a playability claim |
| attack / release | softer or sharper / shorter or longer |
| modulation | unchanged or vibrato |
| effects | list of zero to two distinct entries, reverb and/or chorus |
| controller | unchanged, super_knob_brightness or wheel_vibrato (requires vibrato) |

Omission from the effects list requests no new effect. It does not switch off
inherited effects. The planner reuses the [typed Part vocabulary](PLANNER_CONTRACT.md)
and projects only requested EP listening goals from [the timbre planner](TIMBRE_PLAN.md).
The [conversation adapter](CONVERSATION.md), browser, provider boundary and
write gates have no new commands. Never send the local report to a provider.

## Reading the evidence

Use `vocabulary(engine)` for the machine-readable catalog. Each symbolic
address is a native Data List reference with hex columns. The last column is
the field offset. The letters p, ee, o, f and bb denote Part, Element,
Operator, filter and controller row respectively. Use the Yamaha index
tables. Display indices and encoded words can differ. For example algorithm
13 is stored as index 12. `validate_value(engine, parameter, value)` checks
only the integer display domain. A valid index cannot prove availability in a
specific route, convert time into milliseconds or identify an effect.
Type-dependent selectors have no accepted numeric domain here.

| Evidence | Scope |
| --- | --- |
| manual-only | Documented for that engine or shared scope. AN-X has no qualified native inspection profile here. |
| inspector | [Native inspector](inspect_performance.py) can observe Part sends and enabled row numbers on recognized layouts. |
| specific-pair-diagnostic | [CI](../experiments/native_part/READBACKS.md) checks selected algorithms, operator levels and routing in particular roles. No generic edit mapping follows. |

The optional local Python call `plan(raw, capture=data, pin=expected_sha256)`
requires an exact reviewed native donor or one of three reviewed player
revisions and the requested Part's matching engine. Names and raw data stay
out of the report. This checks stored fields only. A goal such as bass does
not identify the current instrument. For those three revisions, Part 7
includes existing Ribbon, knob and stale-route diagnostics. A null screen
means no such inspection. Zero warnings never qualifies a route.

The separate [Velvet Relay recipe](../designer_velvet.js) verifies exactly
one original and draft pair, with OP7 level 80 to 72 and HD Hall send 12
to 21. The numeric example grants no editable mapping here. Neither that
preset's file offsets nor the [Dusk Glass](../experiments/DUSK_GLASS.md)
pad swell transfer to arbitrary sources. Confirm effect algorithms, Common
links, controller curves and actual paired readbacks separately.

## Primary references

- [MONTAGE M Data List H0](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf),
  labeled for firmware 3.01 and later. SHA-256
  `6ed497c060bf1e1407c2827d2dc0a46e83e0e156f241a64d9e4a3e74c41ea60e`.
  See pp. 219–221 for layout, 230–238 for shared controls and effects,
  240 and 246 for sends and routes, 248–250 for Normal Elements,
  251–252 for FM-X and 253–255 for AN-X. Check revisions before expanding.
- Yamaha Operation Manual [Super Knob](https://manual.yamaha.com/mi/synth/montage_m/en/om02screenparameters0050.html),
  [AWM2](https://manual.yamaha.com/mi/synth/montage_m/en/om02screenparameters0080.html),
  [FM-X Common](https://manual.yamaha.com/mi/synth/montage_m/en/om02screenparameters0140.html),
  [Operator](https://manual.yamaha.com/mi/synth/montage_m/en/om02screenparameters0150.html)
  and [AN-X](https://manual.yamaha.com/mi/synth/montage_m/en/om02screenparameters0170.html).

Run `python3 -B -m unittest discover -s synth_intelligence -t .` and
`python3 -B -m unittest experiments.native_part.test_readbacks test_bridge.PlanningEndpointTests`.
The existing private fixture environment variables remain optional.

## Trying it in Designer

On the local Bridge, open **Designer → Describe your sound**. Try “A glassy EP
with a soft attack, longer release and gentle movement” and choose
**Sketch this sound**. Choose a pitch sway or a wider shimmer. Expand **What
to check at the keyboard** for the engine and routing checks. You can also
try “Warm EP with a dreamy pad” to see the two suggested roles.

The sketch uses short English phrases. An unfamiliar clause stops the sketch.
Conflicting tone or envelope directions require a choice. Editing the brief,
replacing files or leaving Designer clears the result. The sketch uses the
existing recipe description when Designer already recognizes a recipe or
follow-up. Otherwise the local Bridge receives the text as entered.
Only an explicit sketch or clarification sends a request. No audio, filenames,
presets, source fingerprints or playback evidence are part of that request.

The proposed layout uses FM-X for an EP and AWM2 for a piano or pad.
The reference layouts put a single hall EP in Part 1 or a lead EP in Part 2.
For layers, a warm backing pad in Part 1 is a suggestion. Additional gestures
and envelope requests apply to the lead. These choices never establish the
engine, availability or routing of an actual file. The underlying Part planner
requires both envelope directions. The adapter discards unspecified steps
and their dependent listening examples. Shared effects and controller links
remain unverified. AN-X and arbitrary Part targeting are outside this interface.

The same-origin POST `/api/sound-sketch` accepts a brief of up to 180 characters
and an ordered list of answers, initially empty, within the existing 1,024-byte
JSON limit. The server checks each answer against the next question on every
request. A response contains one question, an unsupported result or a listening
plan. No response carries a review ticket. For a simple EP idea the user can
explicitly replace the wording with a related fixed recipe. Only the separate
source checker, exact preset review and fresh approval can lead to a download.

## Clarifying a sketch

Try **EP with gentle movement**. First choose a tone, or open **Other — describe
what you mean** and type “more sparkle”. The next question keeps that tone.
For movement, choose pitch sway, a wider shimmer or both. “Chorus and a little
vibrato” also selects both. Tone, attack, release and controller alternatives
each take one direction. Use **Revise last answer** to go back. Escape or
**Cancel** closes the answer field without changing the brief.

The brief limit is 180 characters. An Other reply uses up to 80 characters.
Only the final item of the answers array may be an object such as
`{"topic":"motion","other":"stereo spread"}`. The topic must match the active
question. The local planner checks the whole phrase against that question's
vocabulary. It returns accepted choice IDs for replay. A reply outside the
supported meanings, including negation, returns `unresolved` without advancing
or producing a plan. The field stays editable. No answer creates sound.

The separate recipe picker checks Other in the browser against its displayed
alternatives only. It can point out a choice, never select a file, approve
an export or combine recipes. Replacing the original description still takes
an explicit choice. No text or answer history is saved by the planner.
