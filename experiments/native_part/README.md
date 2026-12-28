<!-- FILE: experiments/native_part/README.md -->
# FM-X Part relocation evidence

**Hold single-Part assembly.** Six authorized 17,522-byte native single-Part
captures were inspected offline. Each had 263 unique packets including 98
Part Common blocks and 40 AWM2 blocks (eight Elements across five rows).
None contained an FM-X host. The two-Part donor has AWM2 plus FM-X. The
eight-slot reference is an existing structural control, never a single-Part
template. No new Performance, Part stream or audition permission results.

## Reproduce privately

Use Python 3.10+ from the repository root. Set DONOR to the authorized
factory CFX + FM EP capture and REF to the original JC FM Velvet Grand
before Jose Edit. Keep both outside Git. Run these explicitly because the
experiment is outside default test discovery.

```sh
python3 -B -m experiments.native_part.audit "$DONOR" "$REF"
python3 -B -m unittest -v experiments.native_part.test_audit
```

Without the two variables seven fixture tests skip. The CLI requires both
files and prints aggregate JSON only. Wrong files or malformed inputs exit 2.
There is no destination selector, download, network access or MIDI path.

## What the check proves

Both source digests and ordered inventories are fixed. The layout digest is
SHA-256 over each four-byte address followed by its two-byte big-endian
payload length in original order. The 429-packet donor and 1,191-packet
reference must pass framing, packing, device, model, length, checksum,
uniqueness, inventory and whole-file checks.

For these exact files only, Part 2 addresses 11 and 31 hex map to Part 7
addresses 16 and 36 hex, respectively. Only the first address byte and
checksum change. Every relocated packet must reverse byte-for-byte. The
98 shared blocks include eight Scenes, eight names, 32 controllers, zone,
arp, inserts, LFO, key controls and motion data. The 18 FM-X blocks cover
Common, Filter, eight operator controller boxes and eight operators. See
[Yamaha Data List pp. 219–221](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf#page=219).

All 18 engine payloads and 95 shared payloads match. An independent parse
using legacy_sync_probe confirms the three exceptions below. The reference
retains them verbatim alongside all 1,075 unrelated blocks. Replaying the
113 matches in reference order must reproduce the exact existing file.

| Reference address (hex) | Exception (payload offsets in hex) |
|---|---|
| 16 00 00 00 | Part name, 19 differing bytes |
| 16 00 01 00 | Offset 0A differs, preserved without assuming intent |
| 16 00 02 00 | Volume 59 to 67, reverb 12 to 19, variation 0 to 32 at low bytes 11, 15, 17 |

## Dependencies and next capture

Both Parts span notes 0–127 and velocities 1–127. Part insert, Scene,
zone, arp and motion payloads match and the four lane switches are off.
That cannot establish effective behavior. All eight Common Scene rows,
Common reverb, variation and master effect blocks differ. Two enabled
Common assignments in the donor become zero in the reference. Grid mode
changes from continuous to three-step. The historical reference inherits
the old Grid target and starts Part Knob 1 at 1023 with negative Volume
depth. Jose Edit restores 512 and changes operator levels. Neither those
edits nor later Grid cleanup are inputs to this proof.

Obtain a full, untouched MONTAGE M Init Normal (FM-X) edit-buffer capture
with exactly one internal Part in slot 1, plus a fresh repeat read and
firmware identification. For an independent positive control, capture a
separate one-Part Performance made on the instrument with the same donor
FM-X Part in slot 1 and document retained versus reset settings. No Store
is required for readback. Qualify the observed version, slot and engine
inventory, key/velocity ranges, keyboard control, mute, gain, insert and
system routing, pedal and controller links, Grid, Scenes, zones, arp,
motion and external dependencies before proposing a candidate. Unknown
fields, user resources or unresolved routes block assembly. A separate
hardware and listening review would still be required.
