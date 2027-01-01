<!-- FILE: experiments/hybrid_builder/README.md -->
# Hybrid Instrument Builder · offline sketch

Start with the touch you want. For a worship sketch, let the grand and air pad
continue under firm strikes while the electric keys join them. For an ambient
sketch, hand the attack from your sample to FM keys as you play harder.
These are design intentions. No sounds are loaded or auditioned.

From the repository root, use a fresh scratch directory for the optional preview.

```sh
python3 -B -m experiments.hybrid_builder.plan brief "Layer grand piano with fm keys on firm strikes with air pad and reserve muted bass" | python3 -B -m experiments.hybrid_builder.plan review
python3 -B -m experiments.hybrid_builder.plan example worship | python3 -B -m experiments.hybrid_builder.plan preview > worship.html
python3 -B -m experiments.hybrid_builder.plan example ambient | python3 -B -m experiments.hybrid_builder.plan review
python3 -B -m unittest experiments.hybrid_builder.test_plan
```

Open the static HTML locally. The JSON from brief or example is editable before
review. The report contains your Part labels. Keep them generic and local.
No script, storage service, device connection or converter is needed.

## Bounded vocabulary

Use “Layer … with …” for two to seven distinct active labels. Choose grand piano,
fm keys, velvet relay, my sample, air pad, library strings or soft strings.
Optionally add “on soft strikes” (1–79) or “on firm strikes” (80–127) to each.
Finish with “and reserve muted bass” to keep Part 8 independent with keyboard
control off. Unrecognized constraints stop the brief. This grammar has no AI.
Names default to the source label. To repeat a role, edit the example JSON with
a distinct name and slot for each instance.

The example is the hybrid-sketch/1 request schema. Review and preview accept
one UTF-8 JSON object up to 16 KiB on stdin. Unknown or duplicate fields fail.
Use inclusive note 0–127 and velocity 1–127 intervals. Default 21–108 covers a
piano, independent of physical key count. Use positive integer cost 1–128 per
sounding note per Part. Held, sustained and releasing are disjoint counts
0–512 each with a positive sum. These are scenario bounds.

* permission_for starts null. Setting it to the exact source label records a
  planning declaration only. Recheck rights and identity for every actual
  asset. The plan hash binds the request and cannot authenticate a source.
* Velvet Relay references the exact whole draft target from
  [native Designer](../../designer_native.js). No source is inspected here.
  Its extraction, Common dependencies and transplant remain unverified.
  Library strings assume user AWM2 for budgeting only. Verify the installed
  dependency, waveform family and routing separately.
* Pressure suggestions default to channel aftertouch. Remove with JSON null
  or choose a source and engine target from the [DX matrix](../expression_designer/README.md).
  External poly pressure has its own destination table. M6 keybed poly and
  unsupported key destinations are unavailable. No assignment slots are
  reserved. Existing routes, element or operator selection, curve, direction,
  actual response and ESP forwarding remain unknown.
* [EB](../sample_kitchen/RESOURCES.md) supplies versioned ceilings and the
  hypothetical 15×3 original PCM profile for each “my sample” layer (45 takes,
  two seconds each, mono 44.1 kHz PCM16). No sharing credit, Library bytes,
  overhead or compression assumed. Zero scenario bytes means no such layer.
  Actual free space and file size remain unknown.
* Each pool uses the largest simultaneous cost at any one key and strike
  multiplied by sounding count. This gives a conservative envelope under the
  chosen costs even for split zones. ESP combines both AWM2 costs before
  taking the maximum. Hardware pool peaks need not coincide. Costs are
  editable assumptions, including the grand's four voices. Muted bass is
  excluded. Recalculate before changing the design. No actual polyphony,
  controller clearance, gain, device readiness or playable output is implied.
