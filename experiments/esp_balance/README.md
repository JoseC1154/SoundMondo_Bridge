<!-- FILE: experiments/esp_balance/README.md -->
# Experimental direct ESP library balance

Local Designer and a separate Python 3.10+ CLI for POSIX systems. No browser path API, Forge
conversion, network, automatic gain, import, hardware or MIDI. Use an
authorized, previously auditioned original library. Never substitute a
prior draft as the original. These are caller declarations. There is no
persistent history, proof of origin or proof that a file will play.

## Local Designer

1. Choose **Change an existing Performance** in Designer. In **Adjust an
   ESP library by request or manually**, select the authorized original .Y2L and confirm you have
   auditioned it. This panel is independent of the single-Part request
   and MODX .syx panel. Hosted previews keep it hidden.
2. Choose **Inspect library**. Review the Part levels, checked receive
   switches, controller slots and warnings. Any blocker withholds the
   role controls. Unknown layouts cannot use another approval path here.
3. Assign a role to every Part. Choose **Manual reductions** to enter each
   reduction, or **Describe a volume change** for the requests below. Reference-only Parts are locked at
   zero reduction. Any role they share must also stay at zero. Check the
   Common sidechain words, keep dormant arps off and listen for the
   listed controller effects in a manual ESP trial. Choose **Review ESP balance**
   or **Review requested changes**.
   Inspect the before/after levels, warnings and exact byte changes.
4. To request a separate trial, acknowledge the risks and click
   **Download separate ESP draft (.Y2L)**. Keep the original. The embedded
   name and IDs remain unchanged. Use a private folder and isolated ESP
   session. Browser download location, permissions and file conflicts
   follow browser settings. Only the CLI enforces the POSIX checks below.

### Describe a volume change

Confirm the roles after typing. The browser accepts a single English request
of up to 160 printable ASCII characters. Case and repeated spaces do not
matter. A final period is optional.

- “Make the supporting pads a little quieter, keep the piano as it is”
  reduces every **support pad** by 4 raw steps. The piano clause requires
  a **lead keys** role and can be omitted. You identify the piano yourself.
- “Lower parts 2 and 4 by four volume steps” targets those two Parts only.
  Join Part numbers with “and”. For one Part, try “Lower part 2 by 1 volume
  step”. Use digits or English words for amounts from one to sixteen.

The browser rejects extra instructions, unavailable Parts, repeated numbers
and incomplete role groups. It never guesses from Part names. Keep at least
one unchanged role. Manual reduction values are ignored in request mode.
A step is a stored Part Volume increment. The audible difference depends on
the Performance and controllers. Listen before adopting a draft.

Only the structured roles and reductions travel with the source to the local
Bridge. Request text stays in the page. Changing the wording, roles or mode
clears the displayed approval. Leaving Designer requires a new inspection.
The server's one-use ticket binds the source and structured proposal.

The local Bridge accepts bounded bytes and JSON on /api/esp-balance.
It accepts no path and never invokes the CLI. Each stage rereads the
selected file. Download repeats the structural review with the same source, roles
and digest, then returns the checked bytes. The browser independently
checks the expected offsets and digest before requesting a download.
Changing inputs invalidates the displayed approval. Each ticket may be
redeemed once within five minutes. The in-memory cache holds at most
64 ticket/digest pairs and deadlines. Restarting the Bridge or eviction
requires another review. This protects consistency, not source provenance
or authentication of a human by the server. No automatic library change.

Run the browser and endpoint tests with the same synthetic test environment
described below via `python3 -B -m unittest experiments.esp_balance.test_web`.

## CLI review before saving

Run from the checkout. Keep reports private because they contain names,
digests and exact changes. Inspection needs no role assignments.

```sh
python3 -B -m experiments.esp_balance.cli "$ORIGINAL"
```

Exit 1 means the inspection found blockers. Exit 2 means an unsupported
input or failed action. No unsupported source gets a reduced fallback.
Choose one role and whole raw reduction per Part, in order. For example,
for a three-Part original with two support layers use

```sh
python3 -B -m experiments.esp_balance.cli "$ORIGINAL" \
  --auditioned-layers lead-keys:0 support-pad:4 support-pad:4
```

This is still read-only. Review all levels, controller routes, warnings,
absolute byte offsets and hashes. One role must stay at zero and another
must decrease by 1–16 steps. The final value must be positive. Available
roles are lead-keys, secondary-keys, support-pad, strings, accent, bass,
texture and lead. Same role means same reduction. Alternatively use
`--intent FILE` with the [original-only role-blend/2 contract](../role_blend/README.md),
both SHA fields bound to the same original and every Part selected.

For a separate ESP-only trial, repeat the reviewed request with its
review_sha256. This binds the full original, roles, warnings and resulting
draft, including the unchanged name and internal IDs. Use a new absolute
filename in a private directory you own (0700). For example

```sh
python3 -B -m experiments.esp_balance.cli "$ORIGINAL" \
  --auditioned-layers lead-keys:0 support-pad:4 support-pad:4 \
  --acknowledge-reviewed-risks "$REVIEW_SHA256" \
  --experimental-esp-copy "$PRIVATE_DIRECTORY/Balance trial.Y2L"
```

Use a trusted local filesystem without shared ACLs or cloud synchronization.
All output directory components are opened relative to pinned descriptors
without following symlinks. Ancestors must belong to root or the caller,
with no group or other writes except sticky directories. Output creation
is exclusive with mode 0600. The tool rereads the open file and verifies
path identity. This is not an atomic publication protocol or containment
of other processes with the same credentials. On interruption or a race
a partial private file may remain. Do not use it. Check the final digest.

## Manual review of unchanged references

The existing inspection and review calls keep their signatures and schema.
Inspection adds `reference_only_parts` (one-based), `arp_master`,
`motion_master` and per-Part `sidechain_a`, `sidechain_b`, `arp_switch`,
`arp_play_only` and `arp_slots` (eight numbers). Empty blockers allow role
review only. Set **zero reduction** on every listed reference regardless of
role name. If all Parts qualify only as references, no trim is possible.
The CLI still requires explicit manual acknowledgement of the new review
digest before saving. Integrations must show all warnings, keep these Parts
fixed, and recheck the digest against a fresh review before releasing bytes.
The Python review returns an in-memory draft for validation. A digest binds
the decision to the review but cannot authenticate human intent.

One stored preset arp per reference is allowed in any slot (1–10239,
zero elsewhere, all bank extras zero). Both Common masters must be off,
Part Arp Switch on, Play Only off and both insertion sidechains off (127).
**Keep the arp master off.** Enabling it later can activate a stored pattern.
Unrecognized numbers, multiple occupied slots and sidechain inputs block.
These checks address stored configuration only.

The following additional Part assignments also require zero reduction.
Each row is independently limited to the exact target tuple. Ratios are
raw values centered at 128. Existing preset bank, curve 0–17, parameter,
slot, duplicate and Common link checks still apply.

| Source ID | Destination ID | Polarity | Raw ratio | Manual check |
|---|---|---:|---:|---|
| 8 Knob 1 | 34 Insert B Parameter 10 | 1 | 192 | Identify effect type and parameter behavior |
| 9 Knob 2 | 51 Variation Send | 1 | 192 | Shared wet balance |
| 6 Ribbon | 86 Element Resonance | 1 | 144 | Tone and peaks |
| 6 Ribbon | 60 Element Level | 1 | 112 | Amplitude reduction |
| 17 Assignable Switch 2 | 78 Element AEG Release | 0 | 118 | Release and overlapping notes |

Check these controls individually and in combination. Stop if Insert B
behavior or the source assignments are unclear. Shared effects can change
the audible blend even with byte-identical references. No automatic gain,
acoustic independence or playback verification follows from inspection.

Evidence comes from the [MONTAGE M Data List H0](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf)
pp. 198–200, 230, 240–243 and 246, pinned Forge v1.74
`SHARED_PART_TARGET`, `writeSharedControlAssignRow`, `writeSharedMGenerationArpState`
and `writeSharedPresetArpSlotsToPartBlock`, and the independent switch and
word readers. The narrower Yamaha preset ceiling applies even where Forge
recognizes higher numbers.

## Common sidechain gate

Inspection also reports `common_sidechains` for every package. All four
little-endian words must equal 127, even for bypassed effects or unchanged
references. Any other value blocks review. The report and warnings enter
the digest, so obtain a new review before any manual export.

| Key | Yamaha 06 00 02 offset (hex) | Indexed Common byte (decimal) |
|---|---|---:|
| variation | 36 | 116 |
| insertion_a | 3E | 124 |
| insertion_b | 40 | 126 |
| master | 42 | 128 |

This is a structural off-pattern check for the supported 5.1.2 layout.
H0 pp. 230–231 give the contiguous two-byte fields and off values.
Forge v1.74 `writeLegacyPerformanceMasterSwitches` lines 1568–1576
places Reverb return/pan and Variation return/pan/send at Common
112/114 and 118/120/122. Each anchor gives the same base of 62.
The [independent field map](../../legacy_forge_readback.py) agrees.
The only intervening word is Variation Side Chain. Immediately after
the send come three sidechain words, then Master Effect envelope defaults
64/16/7. The regression checks five distinct synthetic anchors, all four
off words and the following nine defaults through +146 on 2–8 Parts.

Forge's legacy writer leaves the selector group at template defaults.
Its output cannot prove the original instrument or a pre-conversion
source had inactive sidechains. The check relies on the grouped off
pattern and does not infer an active routing or write any selector.

## Evidence and exclusions

* The [indexed validator](../../synth_intelligence/attack_library.py)
  checks the 5.1.2 single-Performance package, exact fixed sections,
  active mask, index and record. The [independent readers](../../legacy_forge_readback.py)
  check pure AWM2 engine sizes, links, preset oscillators, switch and mix
  fields. Additional checks cover contiguous internal active Parts 1–8,
  Part chain markers, keyboard control, mute and positive Part Volume.
  Conservative idle switch and grid patterns are from pinned Forge v1.74
  synthetic outputs. Unrecognized patterns block even potentially valid
  files. Untouched opaque bytes are preserved, not semantically certified.
* Only the low bytes of little-endian Part Volume words at record offsets
  6701 + 5765 × zero-based slot + 130 may differ. The entire package is
  compared, re-inspected and reversed in memory. No rewriting of names,
  controller routes, effects, metadata or source. No device conversion.
* [Yamaha MODX Data List D0](https://data.yamaha.com/files/download/other_assets/2/1192592/modx_en_dl_d0.pdf),
  Control List pp. 178–181 and the [audited target translations](../../legacy_awm2_third_audit.py)
  ground the narrow route set. Scope 0 is Common. Knobs 2/3 may feed
  Part Knobs 1/2 respectively only with matching Cutoff destinations.
  Part Mod Wheel may target Element Level or Cutoff, Knobs 1/2 Cutoff,
  Aftertouch Element LFO pitch depth. The five additional reference-only
  cases above never qualify for reductions. IDs in reports are target IDs.
  Part Volume, other destinations, extra slots, duplicates, unknown sources,
  unresolved links and unapproved curves block. Receive flags for FC1/2,
  Volume/Expression, wheel and sustain come from the Forge shared Part writer.
  They describe stored switches only. Inspect pedals and external expression
  even when no controller assignment appears. Scene recall, motion master,
  arp master, Part motion lanes, insertion sidechains and LFO depths are
  screened. This does not model all signal paths or certify acoustic gain.
* The coordinator reported one separate exact CJ ESP test with recalled
  levels 65/89/81/89 → 65/85/81/85 and unchanged observed sends and Super
  Knob 666. Wet held RMS was −26.243 and −25.866 dBFS on repeats and
  −27.390 dBFS on the variant. The −1.335 dB difference from the mean is
  descriptive only. The reference extension was tested with synthetic packages
  only. No file-specific exception or M6 claim.

Use isolated ESP sessions with backups and hardware disconnected. Stop on
replacement prompts. Compare quiet and loud notes solo and together,
vary wheel, knobs, pressure, pedals and Scenes, and verify recall. Check
for disappearing layers, changed effects and clipping before relying on it.

## Synthetic regression

Set PAIR_FORGE_HTML to the existing checksum-pinned Forge and CHROMIUM_PATH
to local Chromium. Run `python3 -B -m unittest experiments.esp_balance.test_study -v`.
Only tests run the converter. They use synthetic 2–8 Part packages.
