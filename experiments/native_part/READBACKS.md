<!-- FILE: experiments/native_part/READBACKS.md -->
# Comparing ESP transfer readbacks offline

**Status** — diagnostic only. No actual Velvet Relay or Dusk native pair has
been qualified here. This tool reads two private files and prints a private
JSON report. It never generates a sound, opens MIDI or authorizes delivery.

## Evidence boundaries

The [Yamaha ESP 3.0.1 manual](https://data.yamaha.com/files/download/other_assets/0/2232310/ESP_manual_En_v301_D0.pdf)
pp. 4, 7 and 18 describes Data Transfer with Port 4 IN and OUT, the Edit
Buffer selection, the arrow toward the instrument and the overwrite risk.
Page 17 describes DAW Edit buffer recall. Store is a separate persistence
operation, excluded here. The manual describes selecting a Performance via
Category Search. Verify that the exact recalled draft is actually the current
transfer source. If that requires storing, changing sounds or guessing, stop.
A VST3 preset file is not a native Performance dump.

[Bridge](../../README.md#midi-and-private-sounds) uses a unique MONTAGE M
Port 1 pair and Device Number 1. In [midi_preview.js](../../midi_preview.js)
Read current sound requests the temporary Performance, checks packets and
requires a shared inventory for detected Parts. Its manual receipt explicitly
leaves engine completeness open. Passive listening on Port 1 is not a tap on
Port 4. [Forge readback](../../legacy_forge_readback.py) covers a legacy
AWM2 intermediate and cannot prove these mixed or FM-X ESP mappings.
No conversion or fingerprint admission is added.

The [Yamaha MONTAGE M Data List H0](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf)
pp. 219–221 describes bulk families. Offsets below are hexadecimal payload
offsets, with two seven-bit bytes high first unless specified. The reader
uses the [existing native parser](../../legacy_sync_probe.py) for model 0D,
Device Number 1, byte counts, seven-bit packing, checksum, unique addresses
and empty Performance boundaries. It retains every payload byte, including
padding. Reordering changes the ordered inventory and may preserve keyed
equality. Neither test establishes hardware origin.

- [Velvet Relay](../../designer_velvet.js) compares Classic 80s DX7 EP to
  its separate reviewed draft. Part 1 FM-X algorithm at 30 00 00 00 +3C
  uses raw plus one (p.251), expected 13. OP7 Level at 30 02 06 00 +30
  (p.252) should go from 80 to 72. Part Reverb Send at 10 00 02 00 +14
  (p.240) should go from 12 to 21. This cannot establish HD Hall type.
  Check that independently on both devices. Review all collateral differences,
  including any other bytes in those same two rows.
- [Dusk](../DUSK_GLASS.md) compares the **warm** CFX + FM EP host to the
  canonical Dusk Glass EP. Check Part 2 algorithm 67 and OP1 Level 64
  (31 02 00 00 +30) retained. Part 1 normal AWM2 family, Volume 36,
  Reverb Send 54 and Variation Send 0 are partial observations (+10/+14/+16).
  Keyboard control and mute are reported in that order per Part using
  [the verified switch mapping](../../docs/MONTAGE_PARAMETERS.md).
  Part Controller Box 10 05 bb 00 (p.246, Control List pp.198–199)
  gives switch, source, destination and ratio at +00/+02/+04/+10.
  Look for enabled 8 → 55 with depth +12 (raw minus 128) and absence
  of enabled 9 → 51. Examine all rows for competing assignments.
  This cannot prove pad identity, links, curve, effective gain or Scene 1
  behavior. Separately verify Dark Atmo Pad, EP present at rest and a pad
  swell without losing EP through the Super Knob range.

The VST3 fingerprints in those recipe files identify the DAW inputs only.
Never supply them as readback hashes or translate preset byte positions.
[Native donor evidence](audit.py) identifies the 29,171-byte 429-packet
CFX + FM EP and the 82,025-byte 1,191-packet Velvet **Grand** reference.
The latter and [its revisions](../../synth_intelligence/controller_preflight.py)
are different sounds from Velvet Relay. An ordered shape match alone does
not identify a sound. These comparisons use repository metadata only.

## Later supervised session

1. Obtain separate permission for both temporary overwrites. Check the
   compatible firmware and ESP version, one physical keyboard, low monitoring
   level, and no concurrent automation, MIDI echo or other writers. The
   existing state must already be recoverable from a known saved selection.
   Record that selection and controller positions. If there are unsaved edits,
   uncertain dependencies or no verified restoration path, stop. A downloaded
   snapshot alone does not provide a supported restore path.
2. With ESP transfer idle, take a preflight Bridge read on Port 1. Use
   **Read current sound → wait for read complete → Download capture .syx**.
   Record the SHA-256 privately. Keep each file separate.
3. For each approved original and draft, independently verify the local
   preset identity and active Performance. Release Bridge MIDI access during
   transfer. In ESP select **Edit Buffer** only with Port 4 IN and OUT.
   Verify direction and obtain operator confirmation before sending. Never
   select User, Library, Backup, Sync or Store. Wait for completion without
   interrupting power or closing ESP. Stop on any error or uncertain state.
4. Without touching controls, make two fresh Port 1 reads as in step 2,
   recording hashes, roles, versions and order locally. Compare repeats first.
   Investigate any differing bytes, missing or extra packets or unknown layouts
   before interpreting the pair. Only after capturing, verify roles, effects
   and response by ear under supervision. Restore the previously saved
   selection and controller positions and compare a fresh read to preflight.
   Stop on divergence. Never try replaying an unqualified dump.

## CLI and interpretation

Run on POSIX from the repository root. Use independently recorded lowercase
SHA-256 values and private regular files. Choose velvet, dusk or inventory.

```sh
python3 -B -m experiments.native_part.readbacks original.syx draft.syx \
  --case velvet --original-sha256 "$ORIGINAL_SHA" --draft-sha256 "$DRAFT_SHA"
python3 -B -m unittest experiments.native_part.test_readbacks
```

A zero exit means report generated only. Invalid framing or identity exits 2.
Limits are 1 MB and 4,096 frames per input. Missing and extra compare draft
against original. Each side also reports missing required rows, unexpected
sizes and unknown addresses relative to the selected subset. Inventory mode
uses only a one-Part AWM2 comparison subset and never interprets fields.
Shared Common checks follow Bridge's minimum subset. Dusk requires at least
eight normal Elements with five rows each and checks additional rows through
the highest observed index. FM-X requires all 18 engine rows. Unsupported
versions, unknown addresses or structural gaps withhold semantic observations.
An entirely absent trailing group may be undetectable. Partial checks never
override inventory differences. Changed blocks report lengths, a count of
differing shared positions and up to 16 offsets. No opaque values are emitted.
Never infer unsupported firmware, completeness, audibility or export readiness.
