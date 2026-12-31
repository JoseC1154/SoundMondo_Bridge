<!-- FILE: experiments/expression_audit/README.md -->
# EE · Conflict planning for one inspected Part

This offline Python 3.10+ experiment has no Bridge entry point, file loader,
device access, encoder or approval path. Run from the repository root.

```sh
python3 -B -m unittest -v experiments.expression_audit.test_conflicts
python3 -B - <<'PY'
from experiments.expression_audit.test_conflicts import sample, proposal, encode, CAT, PAT, SK
from experiments.expression_audit.conflicts import audit
raw = sample()
print(audit(raw, encode(proposal(raw, CAT, PAT, SK))))
PY
```

The synthetic example protects enabled Part row 1 and Common row 32.
The separate key pressure slot 1 is unknown. There is no evidence it is free.

## Evidence boundary

At published 7eae3c0, [the inspector](../../synth_intelligence/inspect_performance.py)
checks the ordered layout, Bulk 1.2.0 and stored fields for four layouts
(1, 2 or 8 Parts). It reports the enabled ordinary rows 1–32 separately
for Common and each inspected Part. Names, mixer values, Keyboard Control,
mute and AWM2/FM-X engine families do not identify controller sources or
destinations. No AN-X inspection. Neither a disabled row nor a missing
Key Controller Set report establishes vacancy. The layout digest identifies
structure only. EE hashes the entire selected snapshot like bridge.py's
editor inspection response. Replaying an old snapshot with its old plan
cannot establish the current keyboard state.

[Yamaha MONTAGE M Data List H0](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf#page=198)
pp. 198–203 and 207 distinguish ordinary aftertouch and assignable
knobs from key-specific destinations. Page 244 lists four Key Controller
Sets. [DX](../expression_designer/README.md) supplies the destination
subset and pressure rules. Super Knob intent proposes a link to a Common
assignable knob, a Common row targeting a Part assignable knob, then a
Part row targeting an ordinary destination. Link state, curves, polarity,
selectors and routing remain unknown. See the [control preflight](../../docs/SOUND_DESIGN.md#required-control-preflight)
for inherited Ribbon Grid and Scene risks. The [Dusk Glass EP](../../README.md)
Super Knob pad swell with the EP retained was a player observation for the
specific 25,541-byte draft. That size is outside the inspector layouts.
It gives no pressure evidence and is never applied to another sound.

## Contract

1. Call `inventory(snapshot, part)` on immutable native bytes and a one-based
   Part. Keep that exact projection. Bind intent to its sha256, part and
   engine when proposing it. Do not refresh those fields on a stale draft.
2. Call `audit(current_snapshot, request_bytes)` with independently selected
   current bytes. The UTF-8 JSON object (8192 bytes maximum) contains
   `schema` = `ee-conflicts/1`, `inventory` and `intent`. Intent requires
   `sha256`, `part`, `engine`, `routes` and `preserve`. The inspector runs again.
   Invalid, partial, stale and duplicate inputs raise ValueError.
3. Supply 1–8 routes. Use DX pressure rows or an ordinary `super_knob`
   row with additional `common_slot` (1–32), `common_knob` and `part_knob`
   (1–8). Proposed Part slots use DX’s 1–4 subset for each namespace.
   Shared slots, targets and reused knobs are conservatively refused.
4. Preserve lists are mandatory. Use `targets` for DX target names,
   `common_slots` and `part_slots` for inherited ordinary rows 1–32,
   `key_slots` for 1–4 and `common_knobs` and `part_knobs` for 1–8.
   These caller declarations can only add vetoes. Empty lists mean no
   extra observations. A reserved destination blocks both namespaces.

Both results block action. `blocked_conflict` names inspector-enabled rows
and declared reservations that collide. `blocked_incomplete` means no
explicit collision was found in partial evidence. Neither grants a free
slot, verifies a route or predicts response. Preserve all existing routes.
A future trial needs independent destination and link inspection, controller
and Scene review, headroom checks and separate player authorization.
