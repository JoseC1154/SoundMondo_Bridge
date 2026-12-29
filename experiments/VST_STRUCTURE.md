<!-- FILE: experiments/VST_STRUCTURE.md -->
# Read-only preset geometry

This offline diagnostic answers whether two byte strings fit the same
observed wrapper profile and how a separately supplied opaque sequence
moved. It has no file reader, writer, plugin, web route or export path.

Run from the repository root with Python 3.10 or later.

```sh
python3 -B -m unittest experiments.test_vst_structure test_ax_op1
```

For immutable bytes already in memory, use the following calls.

```python
from experiments import vst_structure as v

layout = v.inspect(preset)
difference = v.compare(first, second, anchor=independent_sequence)
component_layout = v.component(comp)
component_difference = v.compare_components(comp_a, comp_b)
```

Omit the anchor for geometry alone. The optional sequence must contain at
least 16 bytes and occur exactly once inside each declared DPFM payload.
Overlapping repeats count. The search excludes wrapper and trailer bytes.
Anchor positions are always zero-based relative to the payload. The other
offsets in inspect are file-relative and those in component are relative
to Comp. Deltas are second minus first. No report returns payloads,
class IDs, filenames or hashes. Even a unique match establishes only byte
identity in these two samples. It cannot establish parameter semantics.

## Scope of validation

The [fixed revision parser](ax_op1.py) and [AX measurements](AX_OP1.md)
establish the following local constraints. This strict subset may refuse
valid presets from other hosts. The 1 MiB cap is an inspection budget.

- Require a 48-byte VST3 version 1 header, a 32-character hex class field
  and a little-endian directory pointer. Compared class fields must match.
  Hex syntax cannot authenticate the plugin.
- Require a terminal 68-byte List with exactly Comp, empty Cont and
  152-byte Info, in that order, contiguous from byte 48. Reject gaps,
  overlaps, duplicates, unexpected chunks, reordered entries and tails.
- At Comp offset 72 require DPFM and a little-endian 32-bit nonzero
  payload size. Require UIDT at the declared end and exactly 80 bytes
  from that marker through the end of Comp. The prefix, payload, UIDT
  region and Info contents remain opaque. No internal checksum, Yamaha
  field, dependency, identity or playability is validated.
- Known exact preset hashes additionally pass through the existing fixed
  validator. The existing source and output locks are unchanged. Never
  use geometry or sequence matches as authorization for an edit.

## Why a replacement needs a new qualification

The supplied aggregate observations describe 25,448 to 22,320 file bytes,
25,180 to 22,052 Comp bytes, 25,020 to 21,892 DPFM bytes and a List move
from 25,380 to 22,252. Each contracts by 3,128. The reported 1,219-byte
region moved from 23,929 to 20,799, a shift of −3,130. That leaves two
additional trailing bytes relative to the region. This arithmetic cannot
locate OP1 safely. Never reuse byte 24,251 or apply a global displacement.
The observations came from the project handoff. Tests use unrelated
synthetic patterns and different region lengths and positions.

Before proposing assembly, separately capture the untouched pad and the
original host, then the state immediately after replacement alone. Keep
subsequent tone, routing, label, controller and Super Knob edits in
independent snapshots. Repeat unchanged saves to identify unstable fields.
Require independent donor and host inventories, exact boundaries and proof
of every relocation, encoding, length, integrity field and dependency.
Block unexplained differences. Require a reversible, strictly enumerated
diff, preserved unrelated state, separate private output and authorized
reload with independent state readback. Verify the retained EP, pad,
controller sweep and audio separately. A successful GUI recall alone
cannot qualify a programmatic writer. No rebuild helper is included.
