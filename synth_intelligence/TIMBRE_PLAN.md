<!-- FILE: synth_intelligence/TIMBRE_PLAN.md -->
# Electric piano design study

Run locally from the project root with Python 3.10 or later.

```sh
python3 -B - <<'PY'
from pprint import pprint
from synth_intelligence.timbre_plan import plan

pprint(plan("A warm romantic ballad electric piano with soft attack, expressive, subtle chorus"))
PY
```

This standalone function produces a listening plan. It has no web integration,
asset access, preset generator or playback. The plan separates requested choices
from suggested defaults. For example, start with a responsive, rounded strike.
Listen for the tine to recede into a sustained pitched body. If dry chords stay
clear but the wet version smears, investigate effect tails first. A quieter
version of the same patch does not establish a closer match.

## Text and optional observations

Use one short English description up to 160 characters. Include EP, FM-X EP
or electric piano. Combine descriptors in any order with spaces, commas,
“and” or “with”. Choose at most one per row.

- warm / bright
- romantic / ballad / romantic ballad
- soft attack / crisp attack
- natural decay / short decay
- short release / long release
- expressive / even dynamics
- solo / grand layer / pad layer
- dry / subtle chorus / room reverb
- sustain / gentle vibrato

This first parser uses phrases. Extra words or conflicting instructions
withhold the route. Invalid characters raise ValueError. A musician referring
to a recording should supply their own description of its keyboard tone.
Do not include title, artist, melody, song data, audio, paths or links.
No title lookup or inference occurs.

An optional manually selected subset of the [local reference inspector](../reference_worker.js)
measurements can guide comparison. This synthetic example uses an isolated note.

```python
summary = dict(authorized=True, isolated=True, rate=48000, quiet=False, rails=0,
               centroid=1530.5, rise=20, fade=350)
result = plan("warm EP", reference=summary)
```

Authorization and isolation are operator attestations. Use a clean unclipped
interval with quiet margins. Rate is 44100 or 48000 Hz. Centroid is in Hz.
Rise (10–90%) and fade (90–10%) use 10 ms blocks within the inspector's
12-second limit. None means unavailable. Zero means both thresholds fell in
the same block. Each reported edge needs three quiet blocks, even at zero.
Allowing one shared peak block leaves 11,930 ms combined, or 11,960 ms
for one reported edge when the other is unavailable. These upper bounds
cannot verify the actual selected interval or its margins.
These measurements describe the selected window. Fade includes
effects and playing technique. Decay, velocity response, oscillator settings
and a match score cannot be inferred from them. Compare corresponding notes
at matched touch and recording conditions. Keep any audio outside this module.

## Evidence and next decision

The [AX study](../experiments/AX_OP1.md) qualifies a separate editable ESP
VST3 preset for one exact CFX + FM EP source. The output gives both allowed
input fingerprints and the recalled trial fingerprint. The Part 2 OP1 Level
70 to 71 change is an experiment in discrimination. It does not implement the
requested envelope, guarantee warmth or isolate the EP in the saved Performance.
Use the existing local Designer review separately. No qualifying original means
no trial. A different save, a native SysEx or a Y2L is outside this route.

Before adopting any manual variant, confirm the operator graph, check the
[design checklist](../docs/SOUND_DESIGN.md), and compare repeated independent
renders and player feedback across touches. Reject unintended controller
effects and verify chord headroom. A separate [AWM2 attack recipe](SOFT_ATTACK.md)
is relevant only to an explicitly requested soft attack on a qualifying MODX
source. Its four raw steps have no established millisecond conversion.

Run `python3 -B -m unittest synth_intelligence.test_timbre_plan synth_intelligence.test_spec synth_intelligence.test_planner_contract synth_intelligence.test_soft_attack test_ax_op1`.
