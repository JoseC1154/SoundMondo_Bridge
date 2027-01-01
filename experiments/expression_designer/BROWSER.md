<!-- FILE: experiments/expression_designer/BROWSER.md -->
# Keep a pressure idea for rehearsal

In Designer → Expression Designer, choose an engine, held pressure source,
destination and proposed slot. Pick a short instrument alias and Part.
The initial idea is a subtle linear increase. Changing direction, curve or
depth saves a manual shape alongside the suggestion. **Use suggested shape**
clears that override. **Download sketch JSON** keeps a single idea.
**Save printable sketch** makes a plain-text sheet for your own print dialog.

The sketch uses `pressure-sketch/1`, with the [DX](README.md) vocabulary
and [GF](HANDOFF.md) gesture fields. It carries the guided exercise's
ordinary row 1 reservation. This example knows nothing about your own
occupied rows. Channel pressure (CAT) is shared. External poly pressure
(PAT) is per note. The two slot lists are independent. Missing direct
destinations remain unavailable. No shape is a numerical synth setting.

## Reopen locally

1. Set the same alias, Part and engine. Use **Open read-only JSON** with
   the original compact file, up to 32 KiB. Reformatting invalidates the
   file. A rejected or cancelled selection preserves the previous review.
2. For a `pressure-handoff/1` CLI report, first enter the lowercase SHA-256
   independently obtained from the current native snapshot. Only AWM2
   and FM-X reports supported by GF are in scope. The page recomputes
   the descriptions, conflicts and packet hash using the submitted inventory.
   A matching declaration cannot establish the true inventory, actor or
   instrument. Only the separate CLI review rechecks the actual snapshot
   and independent current intent. The page has no access to Home's inspection.
3. Compare the untrusted review with your own gesture. Nothing is copied
   into your controls. **Save printable review** records the displayed
   interpretation. **Close review** or changing identity clears the view.
   Keep the original JSON for the complete reservations and snapshot hash.

All work is local. No device action, permission, pressure-response evidence
or sound export follows from either format. Test with
`node --test test_expression_plan.cjs` from the repository root using Node
24 and Python 3. The simulated DOM tests exercise the real scripts and
synthetic native snapshots. They cannot establish browser layout or playback.
