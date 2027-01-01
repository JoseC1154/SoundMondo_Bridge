<!-- FILE: experiments/expression_designer/HANDOFF.md -->
# Review a held-note gesture

This offline companion to **Shape a held note** covers one inspected M6
Normal Part per report. No changes to the app. Use a private working
directory and unused output names. From the project root with Python 3.10+
on POSIX, supply an existing authorized local snapshot.

```sh
set -C
python3 -B -m experiments.expression_designer.handoff start local.syx stage-1 1 > intent.json
# Edit only routes and preserve in intent.json, then save.
python3 -B -m experiments.expression_designer.handoff pack local.syx stage-1 1 < intent.json > plan.json
python3 -B -m experiments.expression_designer.handoff review local.syx stage-1 1 --packet plan.json < intent.json
```

For AWM2, replace the empty routes list with this example. Press harder
to request more brightness across the channel. The manual choice asks for
a gentler, later response than the starting suggestion.

```json
[{"source":"m6_channel","target":"element_cutoff","slot":2,
  "suggestion":{"direction":"increase","depth":"moderate","curve":"linear"},
  "override":{"direction":"increase","depth":"subtle","curve":"late"}}]
```

Use null for no override. Each complete shape uses increase/decrease,
subtle/moderate/strong and early/linear/late. These are artistic intentions
only. No ratio, controller curve number or measured response is implied.
Keep inherited paths in preserve, for example part_slots [2] to block
ordinary row 2. Reservations can only add conflicts.

* Copy the guided choices manually. See [DX](README.md) for the H0
  destination matrix. m6_channel and external_channel share ordinary CAT
  rows. external_poly uses independent PAT key sets. Slot numbers 1–4
  are prototype limits. Up to eight routes, no repeated table slot or
  destination. PAT Part volume and direct sends stay unavailable.
* The [native audit](../expression_audit/README.md) binds the Part and
  engine to the complete snapshot hash and enabled Common and Part rows.
  Only supported AWM2/FM-X layouts qualify. AN-X and unknown targets are
  rejected. A documented ID confirms vocabulary only. Disabled rows,
  key sets, selectors, actual routing and pressure response remain unresolved.
* The declared alias identifies the intended instrument in this workflow.
  It cannot authenticate a device or prove that a snapshot is current.
  Keep the independent current intent (8 KiB maximum) and original snapshot.
  Review regenerates the complete pressure-handoff/1 packet (32 KiB maximum)
  and requires byte equality allowing one final LF. The body SHA-256 detects
  drift, with no signature or trust in imported approval fields. Review
  changes to reservations and manual overrides before issuing a fresh report.
* Exit 0 means a structurally valid report, even for blocked or unavailable
  ideas. Invalid inputs exit 2. No receipt is accepted. No assignments,
  MIDI, playback or gain changes. [Acceptance controls](ACCEPTANCE.md)
  remain separate from planning.
