<!-- FILE: experiments/role_blend/README.md -->
# Relative balance for an existing MODX Performance

Keep the lead keys fixed and bring selected support layers down together.
The review and CLI keep the proposal in memory. Only a separate local
Designer export button requests a download. All Parts and their
shared Common must already belong to the same Performance.

## Local Designer

1. Open Designer in the local Bridge and choose **Change an existing
   Performance**. Scroll to **Review layer balance**. This experimental
   action uses the files and roles in its own panel. The single-Part text
   request above it remains independent.
2. Select the authorized original MODX AWM2 .syx file. Optionally select
   a current volume-only revision of the same Performance. Confirm the
   baseline and choose **Check layers** to read Part names and levels.
3. Assign every Part a role, keep one role at zero reduction and set a
   positive reduction for another. Choose **Review layer balance**.
   Check the listening warnings and expand the evidence for exact hashes,
   byte changes and the revision chain. Changing roles or amounts clears
   the report. Changing files also clears all role selections and consent.

4. After reviewing the proposed values and listening warnings, use
   **Experimental draft export** to download a separate MODX .syx or
   MONTAGE M .Y2L. Keep the original file. The embedded name stays unchanged.
   The browser suggests a separate filename containing the draft digest prefix.
   Neither ESP nor M6 playback has been tested.

Each explicit export rereads the files, compares the displayed review and
intent, and requests a fresh library from the same sandboxed Forge frame.
The local /api/layer-balance-export route repeats the complete review and
returns JSON binding it to the full library digest. The CLI and review
receipt alone remain report-only. Both downloads require package validation.
A failure invalidates that review. No automatic Library or device action runs.

The pinned Forge v1.74 makeEntrData and rebuildContiguousPerfYsfc functions
use the same single-Performance library geometry as the attack recipe. For
contiguous 2–8 Parts the Entr bytes at decimal offsets 16–18 are zero followed
by the big-endian two-byte active mask (2 raised to the Part count minus one).
The [validator](../../synth_intelligence/attack_library.py) requires this
mask, the exact indexed record, names, header, gap, ancillary sections and
end of file. Its separate single-Part entry point retains the original limits.
The tests compare synthetic downloads for every supported count and reject
altered records, metadata, masks, trailing data, stale roles and revoked consent.

The browser reads the selected files again before review. It uses the
Bridge's sandboxed checksum-pinned Forge frame and existing local mixer
inspect and draft endpoints. The temporary draft stays in memory for
conversion. Review creates no download, Library entry, Sync or Store action.
The bounded same-origin /api/layer-balance route receives an intent, source
bytes and browser-converted records. It independently reconstructs the
expected edits and validates the records using the same checks as the CLI.
It returns JSON only. No server file path, converter URL or executable is
accepted. A direct caller supplying records cannot prove their provenance.
Only the CLI launches its own offline Chromium instance.

The browser check uses synthetic inputs only. Run both suites with the
environment variables below and
`python3 -B -m unittest experiments.role_blend.test_blend experiments.role_blend.test_review`.


## Try a CLI revision

Choose an authorized original MODX AWM2 source that you already know plays.
Set `authorized_playable_sha256` to the exact source SHA-256 in a local
UTF-8 request of at most 4096 bytes. This is a caller declaration.
For a Performance with at least three Parts, one example is

```json
{
  "schema": "role-blend/2",
  "authorized_playable_sha256": "<original SHA-256>",
  "current_sha256": "<same original SHA-256 for a first revision>",
  "groups": [
    {"role":"lead-keys","parts":[1],"reduce":0},
    {"role":"support-pad","parts":[2,3],"reduce":8}
  ]
}
```

Assign each selected Part once. Available roles are lead-keys, secondary-keys,
lead, support-pad, strings, bass, accent and texture. A role groups one or
more Parts under the same explicit reduction. No role implies a preset level
or inferred instrument. The example preserves the raw level difference
between Parts 2 and 3. Other Parts remain unchanged. Use at least one fixed
reference role and one reduced role. The experimental limit is 0–16 integer
Part Volume steps per group with a minimum final value of 1. Each Part
also has a **cumulative limit of 16 steps** from its declared original,
including reference and unselected Parts, even after changing roles.

**Listening is required for every result.** The report flags proposed raw
values 1–16 for extra attention, including 17 → 1. This review band uses the
recipe's step budget for visibility. It has no calibrated acoustic meaning.
Higher numbers also cannot establish audibility or balance.

With Playwright, local Chromium and the checksum-pinned Forge v1.74 HTML
available, set CHROMIUM_PATH and PAIR_FORGE_HTML locally and run from repo root

```sh
python3 -B -m experiments.role_blend.blend source.syx intent.json --forge-html "$PAIR_FORGE_HTML"
python3 -B -m unittest experiments.role_blend.test_blend
```

## Keep the original across revisions

For independent variations, edit the returned intent and keep both hashes
equal to the same original. For an existing draft available separately,
keep the original file and its authorized_playable_sha256 unchanged, set
current_sha256 to the draft digest (check against the earlier receipt),
and pass the draft with `--current`. Reductions apply to current values.

```sh
python3 -B -m experiments.role_blend.blend source.syx intent.json --current revision.syx --forge-html "$PAIR_FORGE_HTML"
```

The mixer must reproduce that revision byte for byte from the original
using only nonboosting Part levels. Both conversion deltas are checked.
For example, 78 → 70 → 62 passes at exactly 16 steps. 78 → 62 → 54 fails
at 24. The report records original, current and proposed levels, prior and
cumulative reductions and the three digests. Reverse legacy_delta first,
then lineage.prior_legacy_delta to recover the original.

The tool has no persistent history. It verifies the supplied files and
net reductions from the declared original. It cannot detect a draft
redeclared as an unrelated new original, prove intermediate history or
authenticate a previous run. Version 1 requests lack the current digest
and must be updated before use.

The CLI can leave Parts unselected. The Designer review requires a role
for every Part, including those held at their current values.
Keep reports local because they include source fingerprints and byte deltas.

## What is checked

* Each of 2–8 contiguous Parts must pass the existing MODX AWM2 gate.
  The stricter experiment also screens unselected Parts. It requires
  keyboard control, no mute or glide, Main L&R with dry signal, default
  velocity mapping, full note and velocity coverage by enabled preset
  Elements with positive level and AEG attack level. Splits, delayed
  starts, velocity crossfades and XA are outside scope. See the
  [MODX Data List](https://data.yamaha.com/files/download/other_assets/2/1192592/modx_en_dl_d0.pdf)
  tables 31 0p 00 and 41 ep 00.
* Common and Part controller destinations, sidechains, nonzero Part LFO depths,
  active Scene recall, arp, motion and unexpected native Ribbon Grid routes
  block the experiment. At MODX 31 4p 00, supported LFO destinations at
  decimal offsets 11, 14 and 17 may remain configured at zero depth.
  Any nonzero depth at 12, 15 or 18 blocks. The existing candidate gate
  still rejects unknown destinations and checks the native mapping.
  [volume_route](../../synth_intelligence/volume_route.py)
  flags one manually decoded maximum-start pattern. A negative result there
  cannot clear arbitrary assignments, so even a mapped Volume route blocks
  this recipe at any start or depth. External expression, physical controls,
  effects response, envelope behavior and acoustic balance remain unverified.
* The offline host adapts the AD test harness for up to 72,880 DPFM bytes.
  Fresh original and draft conversions pass the independent candidate gate.
  [sound_designer](../../sound_designer.py) performs the edit and checks
  every ordered native payload. The report verifies the complete DPFM delta
  at Part offset 130 (little endian), legacy Part offset 0x24 plus packet
  checksum, and native 1p 00 02 00 offset 0x11. All other bytes of the
  source and DPFM must stay fixed. The zero-based legacy_delta lists the
  exact old/new bytes and the experiment checks restoration of the original.
  No reusable patch loader or native transfer is provided.

Only synthetic parameter data was tested. Passing structural checks does
not establish playability, quality, safety of a live setup or audibility.
