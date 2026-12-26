#!/usr/bin/env python3
# SoundMondo Bridge | Forge DPFM diagnostic | source signature: smbridge-forge-readback-v2
"""Compare Forge v1.74's pure legacy AWM2 intermediate to native M6 data.

Input is the DPFM Performance record, not an arbitrary Y2L. This offline
diagnostic does not open MIDI, write a dump, or enable a Sync button.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from legacy_m6_blocks import _bulk_packet, _encode_blocks
from legacy_m6_envelope import audit_awm2_envelope
from legacy_sync_probe import at, native_name, parse_dump, read_bounded

# Layout described by Forge v1.74 at buildLegacyAwm2Y2L and
# writeMgenAwm2Element. The latter documents MIDI-to-container offsets;
# invert only explicit field mappings and protocol-fixed oscillator values.
_COMMON, _PART, _ENGINE, _EL_ELEMENT = 6701, 5765, 2503, 313
_LINK, _HEAD = bytes.fromhex("0000000800"), bytes.fromhex("00002b")
_ROWS = {0: (0, 43), 2: (91, 54), 3: (149, 48), 4: (201, 108)}


def _switch(value):
    if value not in (0, 1):
        raise ValueError("Invalid switch in Forge intermediate.")
    return value


def _word(data, offset, maximum=16383):
    value = int.from_bytes(at(data, offset, 2), "little")
    if value > maximum:
        raise ValueError("Unexpected field width in Forge AWM2 intermediate.")
    return bytes(divmod(value, 128))


def _oscillator(element):
    # Only preset waveforms. Forge sets the 01 marker at +53; the
    # user/library slot byte at +47 must remain zero.
    if at(element, 47, 1) != b"\0" or at(element, 53, 1) != b"\1":
        raise ValueError("Cannot encode a non-preset oscillator.")
    group = at(element, 55, 1)[0]
    wave = _word(element, 51, 7620)
    if not 1 <= group <= 8 or wave == b"\0\0":
        raise ValueError("Invalid Forge preset waveform or element group.")
    # Yamaha's normal AWM2 oscillator row fixes receive note-off on, key
    # assign multi, alternate group off, and output stereo. Group is zero-based.
    limits = {67: 7, 73:127, 75:127, 81:2, 85:21}
    for offset, low in ((73, 1), (75, 1), (85, 5)):
        if int.from_bytes(at(element, offset, 2), "little") < low:
            raise ValueError("Invalid Forge oscillator range.")
    body = bytes((0, 0, 0, group - 1)) + wave + bytes((0, 1, 0, 1, 0, 0))
    return body + b"".join(_word(element, i, limits.get(i, 127))
                           for i in range(59, 86, 2))


def _controller(part, index):
    # writeSharedControlAssignRow: nine 16-bit fields at +1 of each
    # 22-byte record. Native depth and DPFM depth are both centered at 128.
    offset = 1519 + index * 22 + 1
    return b"".join(_word(part, offset + i * 2, 1 if i == 0 else 16383)
                    for i in range(9))


def _knob_name(record, base, index):
    # Yamaha pp. 235, 246; Forge writeLegacy{Common,Part}AssignableKnobNames.
    name = at(record, base + index * 21, 16)
    if any(v and not 32 <= v <= 126 for v in name):
        raise ValueError("Invalid assignable knob name.")
    return name


def _part_motion_lane(part, lane):
    # Forge writeLegacyMotionLaneCore and Yamaha p. 246.
    # Invert persisted LE cells, including M-only initialized lane parameters.
    offset = 2228 + lane * 884
    switches = bytes(_switch(v) for v in at(part, offset, 4))
    settings = b"".join(_word(part, offset + 8 + i * 2, 127) for i in range(10))
    return switches, settings


def _part_motion_sequence(part, lane, seq):
    # The 102-byte semantic row is inside a 106-byte stride. The
    # two modern controls (grid, loop start) come from the Forge output.
    offset = 2228 + lane * 884 + 36 + seq * 106
    for index in (0x4E, 0x5A):
        if _word(part, offset + index) != bytes(2):
            raise ValueError("Cannot encode a non-preset Motion Sequence curve.")
    if _word(part, offset + 0x0C) != bytes(2):
        raise ValueError("Unexpected reserved Motion Sequence field.")
    limits = {4: 15, 6: 1, 8: 7, 10: 15, 0x56: 1, 0x58: 1, 0x62: 1, 0x64: 1}
    limits.update((i, 3) for i in range(0x2E, 0x4E, 2))
    return b"".join(_word(part, offset + i, limits.get(i, 127)) for i in range(0, 102, 2))


def _from_element(element, family):
    if family == 1:
        return _oscillator(element)
    offset, size = _ROWS[family]
    row = at(element, offset, size)
    if family == 0:
        return bytes(_switch(v) for v in row)
    # The file uses little-endian values; the wire uses big-endian u14.
    result = bytearray()
    for i in range(0, size, 2):
        value = int.from_bytes(row[i:i+2], "little")
        if family == 4 and i in (2, 10, 106):
            maximum = 1023
        else:
            maximum = 255
        if value > maximum:
            raise ValueError("Unexpected field width in Forge AWM2 intermediate.")
        result.extend(divmod(value, 128))
    return bytes(result)


def element_candidates(blob, *, oscillator=False):
    if len(blob) < _COMMON or blob[:4] != b"\0\0\0\x15" or blob[6700] != 0:
        raise ValueError("Expected a pure legacy AWM2 Forge Performance record.")
    slots = blob[6695]
    required = _COMMON + _PART * slots + (_ENGINE + len(_LINK)) * slots - len(_LINK)
    if not 1 <= slots <= 16 or len(blob) != required:
        raise ValueError("Unexpected exact Forge AWM2 record length.")
    cursor = _COMMON + _PART * slots
    packets = {}
    for part in range(slots):
        if part:
            if at(blob, cursor, len(_LINK)) != _LINK:
                raise ValueError("Unexpected Forge AWM2 engine link.")
            cursor += len(_LINK)
        engine = at(blob, cursor, _ENGINE)
        if engine[:3] != _HEAD:
            raise ValueError("Unexpected Forge engine header.")
        cursor += _ENGINE
        for index in range(8):
            start = 3 + index * _EL_ELEMENT
            element = engine[start:start + _EL_ELEMENT]
            for family in (*_ROWS, 1) if oscillator else _ROWS:
                address = bytes((0x20 + part, family, index, 0))
                packets[address] = _bulk_packet(address, _from_element(element, family))
    return packets



# Each pair is an explicit (Forge record offset, native payload offset).
# Values are read from the intermediate only, never filled from the capture.
_GLOBAL_SWITCH = ((30, 1), (31, 2), (34, 5), (35, 6), (37, 8), (38, 9), (39, 10))
_GLOBAL_WORD = ((68, 6, 127), (70, 8, 127), (92, 30, 300), (104, 42, 7),
                (112, 50, 127), (114, 52, 127), (118, 56, 127), (120, 58, 127),
                (122, 60, 127)) + tuple((72 + k * 2, 10 + k * 2, 127) for k in range(10))
_PART_SWITCH = ((31, 2), (33, 4), (34, 5), (37, 8), (38, 9),
                (40, 11), (41, 12), *tuple((i, i - 29) for i in range(43, 63)))
_PART_MIX = tuple((114 + i * 2, i * 2, limit) for i, limit in enumerate(
    (16, 7, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127)))
_PART_ROUTING = ((212, 0, 127), (214, 2, 127), (216, 4, 255), (218, 6, 127),
                 (270, 58, 127), (272, 60, 127))


def common_part_fields(blob):
    """Independent field candidates, not complete packets or a send list."""
    out = []
    def switches(group, addr, base, schema):
        for src, dst in schema:
            out.append((group, addr, dst, bytes((_switch(at(blob, base + src, 1)[0]),))))
    def words(group, addr, base, schema):
        for src, dst, limit in schema:
            out.append((group, addr, dst, _word(blob, base + src, limit)))

    switches("performance_switch", bytes.fromhex("06000100"), 0, _GLOBAL_SWITCH)
    words("performance_mix", bytes.fromhex("06000200"), 0, _GLOBAL_WORD)
    for scene in range(8):
        base = 1710 + scene * 71
        switches("scene_common_switch", bytes((6, 2, scene, 0)), base,
                 ((-2, 0), (-1, 1), *tuple((i, i + 2) for i in range(7)), (15, 17)))
        words("scene_common_select", bytes((6, 3, scene, 0)), base,
              ((21, 0, 7), (23, 2, 7), (25, 4, 1023)))
    for slot in range(at(blob, 6695, 1)[0]):
        base = _COMMON + slot * _PART
        head = 0x10 + slot
        switches("part_switch", bytes((head, 0, 1, 0)), base, _PART_SWITCH)
        words("part_mix", bytes((head, 0, 2, 0)), base, _PART_MIX)
        words("part_pitch_routing", bytes((head, 0, 3, 0)), base, _PART_ROUTING)
        # Non-overlapping remainder of explicit SHARED_SCENE_WRITER_FIELDS
        # (the first nine mix words already have a separate check).
        for scene in range(8):
            words("part_scene_extra", bytes((head, 3, scene, 0)), base + 674 + scene * 84,
                  ((-2, 0, 1), (18, 20, 127), (20, 22, 127), (22, 24, 127), (44, 46, 1),
                   (46, 48, 248), (48, 50, 10), (50, 52, 200), (52, 54, 200)))

    return out


def arpeggio_policy(legacy, forge, native):
    """Compare master/Part switches separately; a matching audible OFF isn't equivalence."""
    original_master = _switch(at(legacy.get(bytes.fromhex("304700"), b""), 3, 1)[0])
    scene_source = legacy.get(bytes.fromhex("304c00"), b"")
    memorize = [_switch(at(scene_source, 5 + scene * 16, 1)[0]) for scene in range(8)]
    rows = []
    for slot in range(at(forge, 6695, 1)[0]):
        part = legacy.get(bytes((0x31, slot, 0)), b"")
        if not part or not _switch(at(part, 0x16, 1)[0]):
            continue
        orig = legacy.get(bytes((0x31, 0x60 | slot, 0)), b"")
        observed = native.get(bytes((0x10 + slot, 0, 1, 0)), b"")
        rows.append({"part": slot + 1, "source": _switch(at(orig, 0, 1)[0]),
                     "forge": _switch(at(forge, _COMMON + slot * _PART + 100, 1)[0]),
                     "readback": _switch(at(observed, 0x47, 1)[0])})
    masters = {"source": original_master, "forge": _switch(forge[38]),
               "readback": _switch(at(native.get(bytes.fromhex("06000100"), b""), 9, 1)[0])}
    return {"masters": masters, "active_parts": rows, "scene_memorize": memorize,
            "effectively_enabled": {version: [r["part"] for r in rows if r[version] and master]
                                    for version, master in masters.items()},
            "status": "unresolved_do_not_send" if (len(set(masters.values())) != 1 or
                      any(len({r[k] for k in masters}) != 1 for r in rows)) else
                      "switches_match_other_arp_data_not_verified"}


def _packet_family(address):
    top, family, _, _ = address
    if top in (4, 5):
        return "performance_framing"
    if top == 0:
        return "format_metadata"
    if top == 6:
        return "performance_common_or_scene"
    if 0x10 <= top <= 0x1f:
        return "part_family_%02x" % family
    if 0x20 <= top <= 0x2f:
        return "awm2_element_family_%02x" % family
    return "other_address_family"


def part_candidates(blob):
    """Generate isolated Part packets from documented record offsets."""
    packets = {}
    for slot in range(blob[6695]):
        part = at(blob, _COMMON + slot * _PART, _PART)
        head = 0x10 + slot
        for index in range(32):
            addr = bytes((head, 5, index, 0))
            packets[addr] = _bulk_packet(addr, _controller(part, index))
        for index in range(8):
            addr = bytes((head, 4, index, 0))
            packets[addr] = _bulk_packet(addr, _knob_name(part, 1348, index))
        for lane in range(4):
            for family, payload in zip((6, 7), _part_motion_lane(part, lane), strict=True):
                addr = bytes((head, family, lane << 4, 0))
                packets[addr] = _bulk_packet(addr, payload)
            for seq in range(8):
                addr = bytes((head, 8, (lane << 4) | seq, 0))
                packets[addr] = _bulk_packet(addr, _part_motion_sequence(part, lane, seq))
    return packets



# Native bulk parameter tables, Yamaha MONTAGE M Data List pp. 240–245.
# Forge serializes these rows as contiguous LE words. The byte ranges below
# are in the *record*, not in MIDI. Do not copy them directly to the wire.
# The Scene row starts with its mute cell at rel 672, ahead of mix at 674.
_SCENE_LIMITS = (
    1, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127,
    1023, 127, 127, 1023, 255, 448, 255, 255, 511, 255,
    1, 248, 10, 200, 200, 255, 114, 255, 127, 127, 127, 127, 127,
    112, 127, 127, 111,
)
_MIX_LIMITS = (
    16, 7, *([127] * 12), 16, 7, 127, *([127] * 11),
    *([1023] * 8), 248, 255, 114, 255, 127, 3, 1, 128, 16, 16, 15,
)
_PITCH_EQ_LIMITS = (
    88, 88, 255, 112, 127, 1, 3, 12, 11, 7, 2, 127, 127,
    182, 96, 241, 96, 31, 255, 96, 5, 244, 88, 120, 5, 244, 88, 120,
    127, 127, 127,
)


def _native_words(record, offset, limits):
    return b"".join(_word(record, offset + i * 2, limit)
                    for i, limit in enumerate(limits))


def _part_scene(record, slot, scene):
    offset = 672 + 84 * scene
    row = _native_words(record, offset, _SCENE_LIMITS)
    # Model-only fields absent in legacy must remain the documented AWM2
    # initialization for the FM-X and AN-X absolute-envelope cells.
    if row[0x1A:0x2E] != bytes.fromhex("077f000a0068077f0000020000000120037f0120"):
        raise ValueError("Unexpected FM-X or AN-X Scene state in legacy AWM2.")
    if slot >= 8 and row[0x2F]:
        raise ValueError("Keyboard Control must be off in Scene Parts 9–16.")
    return row


def _performance_controller(record, index):
    offset = 2452 + index * 22
    row = _native_words(record, offset, (1, 39, 393, 0, 31, 127, 127, 1, 255))
    if row[1] and (not (8 <= row[3] <= 15 or 18 <= row[3] <= 39) or row[4:6] == bytes(2)):
        raise ValueError("Unsupported Common controller assignment.")
    # Docs show the 18-byte table including Ratio; this native readback
    # uses that form even though some bulk summary tables list 16 bytes.
    return row


def state_candidates(blob):
    """Independently encode additional isolated state rows, never a send list."""
    result = {bytes.fromhex("06000000"): native_name(at(blob, 4, 20))}
    for i in range(8):
        result[bytes((6, 4, i, 0))] = _knob_name(blob, 2280, i)
    for i in range(32):
        result[bytes((6, 5, i, 0))] = _performance_controller(blob, i)
    for slot in range(blob[6695]):
        part = at(blob, _COMMON + _PART * slot, _PART)
        head = 0x10 + slot
        result[bytes((head, 0, 0, 0))] = native_name(at(part, 4, 20))
        result[bytes((head, 0, 2, 0))] = _native_words(part, 114, _MIX_LIMITS)
        result[bytes((head, 0, 3, 0))] = _native_words(part, 212, _PITCH_EQ_LIMITS)
        for scene in range(8):
            result[bytes((head, 3, scene, 0))] = _part_scene(part, slot, scene)
    return {addr: _bulk_packet(addr, data) for addr, data in result.items()}



# Yamaha MONTAGE M Data List pp. 235–245; these are DPFM rows, not
# hardware-write instructions. Keep global/Part switches observable even
# where they differ; a complete packet comparison isn't a send approval.
_SCENE_COMMON_LIMITS = (7, 7, 1023, 0, *([127] * 10), 248, 9, *([228] * 2), 255, 114, 255, 255)
_ARP_PART_LIMITS = (2, 10, 127, 127, 127, 127, 4, 1, 1, 7, 100, 200, 200,
                    127, 67, 74, 1, 127, *([228] * 16), *([10239] * 8), *([0] * 8))


def _extended_state_candidates(blob):
    out = {bytes.fromhex("06000100"): bytes(_switch(v) for v in at(blob, 29, 29))}
    for scene in range(8):
        start = 1708 + scene * 71
        out[bytes((6, 2, scene, 0))] = bytes(_switch(v) for v in at(blob, start, 19))
        out[bytes((6, 3, scene, 0))] = _native_words(blob, start + 23, _SCENE_COMMON_LIMITS)
    for slot in range(blob[6695]):
        part = at(blob, _COMMON + _PART * slot, _PART)
        head = 0x10 + slot
        switches = bytes(_switch(v) for v in at(part, 29, 81))
        if switches[1] or switches[0x43] or switches[0x50]:
            raise ValueError("Unsupported external Part, reserved switch or extended AWM2 elements.")
        out[bytes((head, 0, 1, 0))] = switches
        out[bytes((head, 0, 6, 0))] = _native_words(part, 394, _ARP_PART_LIMITS)
        # Forge writeLegacyPartLfoWaveSpeed. Phase, waveform, speed, tempo
        # and LFO settings through Random Speed; the switches live separately.
        out[bytes((head, 0, 7, 0))] = _native_words(part, 498, (5, 12, 63, 24, *([127] * 4),
            2, 69, 127, 69, 127, 69, 127, 15, 1, *([127] * 17)))
        zone = _native_words(part, 570, (15, 127, 67, 75, *([127] * 9)))
        if zone[3] not in (*range(16), 127):
            raise ValueError("Unsupported internal MIDI channel.")
        out[bytes((head, 0, 8, 0))] = zone
        out[bytes((head, 0, 9, 0))] = _native_words(part, 600, (1, 58, 0, 17, 127, 127, 1, 255) * 4)
    return {addr: _bulk_packet(addr, data) for addr, data in out.items()}


def original_arp_fields(legacy, forge):
    """Compare behavior-bearing MODX fields with the independent Forge rows."""
    rows = []
    for slot in range(at(forge, 6695, 1)[0]):
        part = legacy.get(bytes((0x31, slot, 0)), b"")
        if not part or not _switch(at(part, 0x16, 1)[0]):
            continue
        source = at(legacy.get(bytes((0x31, 0x60 | slot, 0)), b""), 0, 92)
        base = _COMMON + _PART * slot
        observed = _native_words(forge, base + 394, _ARP_PART_LIMITS)
        differences = []
        def equal(name, dst, value):
            if observed[dst:dst+2] != value:
                differences.append(name)
        names = ("hold", "unit_multiply", "note_low", "note_high", "velocity_low",
                 "velocity_high", "key_mode", "velocity_mode", "change_timing",
                 "quantize_grid", "quantize_strength")
        for i, label in enumerate(names):
            equal(label, i * 2, b"\0" + source[i + 7:i + 8])
        equal("velocity_rate", 0x16, source[0x12:0x14])
        equal("gate_time_rate", 0x18, source[0x14:0x16])
        for dst, src, label in ((0x1A, 0x1C, "accent_velocity"), (0x1C, 0x1E, "octave_range"),
                                (0x1E, 0x1F, "out_octave_shift"), (0x20, 0x20, "trigger_mode"),
                                (0x22, 0x23, "random_sfx_velocity")):
            equal(label, dst, b"\0" + source[src:src+1])
        for i in range(16):
            equal(f"rate_offset_{i + 1}", 0x24 + i * 2, at(source, 0x24 + i * 2, 2))
        for scene in range(8):
            preset = at(source, 0x45 + scene * 3, 2)
            if preset[0] * 128 + preset[1] > 10239:
                # Original MODX User begins at 10240; M uses 12032.
                # Never infer equivalence from equal raw IDs or Forge labels.
                raise ValueError("Original MODX uses a non-preset Arp dependency.")
            equal(f"preset_{scene + 1}", 0x44 + scene * 2, preset)
        for dst, src, label in ((0x48, 3, "play_only"), (0x4A, 6, "loop"),
                                (0x4B, 0x1D, "accent_quantize"), (0x4C, 0x21, "random_sfx"),
                                (0x4D, 0x22, "random_sfx_key_on")):
            if _switch(source[src]) != _switch(forge[base + 29 + dst]):
                differences.append(label)
        rows.append({"part": slot + 1, "different_fields": differences})
    return rows

def _source_arp_candidates(legacy, forge):
    """Generate *isolated*, source-preserving AWM2 Arp rows, not a send sequence.

    The old and new tables document the same value numbering for these
    fields. Use native-width words, but get the values from the source.
    Non-Arp switches stay as in the independently decoded Forge data.
    Neither input is a hardware readback.
    """
    n = at(forge, 6695, 1)[0]
    if not 1 <= n <= 8:
        raise ValueError("Unsupported Forge Part count for the Arp candidate.")
    scenes = at(legacy.get(bytes.fromhex("304c00"), b""), 0, 128)
    if any(_switch(scenes[5 + 16 * i]) for i in range(8)):
        raise ValueError("Arp scene recall is not verified for the source candidate.")
    master = bytearray(_switch(v) for v in at(forge, 29, 29))
    master[9] = _switch(at(legacy.get(bytes.fromhex("304700"), b""), 3, 1)[0])
    out = {bytes.fromhex("06000100"): master}
    active = []
    for slot in range(16):
        state = legacy.get(bytes((0x31, slot, 0)))
        if state is None or not _switch(at(state, 0x16, 1)[0]):
            continue
        if slot >= n or native_name(at(state, 0, 20)) != native_name(at(forge, _COMMON + slot * _PART + 4, 20)):
            raise ValueError("Unsupported source Part layout for the Arp candidate.")
        active.append(slot + 1)
        source = at(legacy.get(bytes((0x31, 0x60 | slot, 0)), b""), 0, 92)
        if _switch(source[4]):
            raise ValueError("Arp fixed drum mapping is not supported for AWM2.")
        base = _COMMON + slot * _PART
        switches = bytearray(_switch(v) for v in at(forge, base + 29, 81))
        for dst, src in ((0x47, 0), (0x48, 3), (0x49, 4), (0x4A, 6),
                         (0x4B, 0x1D), (0x4C, 0x21), (0x4D, 0x22)):
            switches[dst] = _switch(source[src])
        words = [*source[7:18], *[source[i] * 128 + source[i+1] for i in (0x12, 0x14)],
                 *[source[i] for i in (0x1C, 0x1E, 0x1F, 0x20, 0x23)]]
        words += [source[i] * 128 + source[i+1] for i in range(0x24, 0x44, 2)]
        presets = [source[i] * 128 + source[i+1] for i in range(0x45, 0x5C, 3)]
        if any(i > 10239 for i in presets):
            raise ValueError("Original MODX uses a non-preset Arp dependency.")
        words += presets + [0] * 8  # Presets have no library extension.
        minima = {4: 1, 5: 1, 9: 1, 14: 61, 15: 54,
                  **dict.fromkeys(range(18, 34), 28)}
        if any(not minima.get(i, 0) <= v <= hi
               for i, (v, hi) in enumerate(zip(words, _ARP_PART_LIMITS, strict=True))):
            raise ValueError("Original MODX Arp value outside the documented range.")
        head = 0x10 + slot
        out[bytes((head, 0, 1, 0))] = switches
        out[bytes((head, 0, 6, 0))] = bytes(b for v in words for b in divmod(v, 128))
    if not active:
        raise ValueError("No active source Parts to check.")
    return {addr: _bulk_packet(addr, bytes(data)) for addr, data in out.items()}, active


def _source_arp_report(legacy, forge, forge_packets, readback):
    # Compare only after generation. A mismatch with a library-loaded
    # readback is expected where the source and Forge disagree.
    try:
        candidate, active = _source_arp_candidates(legacy, forge)
    except ValueError as exc:
        return {"status": "not_covered", "reason": str(exc)}
    return {"status": "isolated_rows_only", "active_parts": active,
            "encoded": len(candidate),
            "changed_from_forge": [a.hex() for a, p in candidate.items()
                                   if forge_packets.get(a) != p],
            "exact_library_readback": sum(readback.get(a) == p for a, p in candidate.items())}


def _source_motion_record(legacy, index, size):
    row = legacy.get(bytes((0x30, index, 0)), b"")
    if len(row) != size or any(v > 127 for v in row):
        raise ValueError("Missing or malformed legacy Common Motion Sequence row.")
    return row


def _source_motion_words(values):
    return bytes(b for v in values for b in divmod(v, 128))


def _source_common_motion_lane(row, lane=None):
    # MODX data list pp. 199–201; MONTAGE M pp. 235, 238.
    switches = bytes(_switch(row[i]) for i in (0, 1, 2, 7))
    sync, speed, unit, reset, low, high = (*row[3:7], *row[8:10])
    # Legacy sync 3 = Arp (no native equivalent); 4 = Lane 1, native 3
    # only for A/D lanes 2–4. Do not pass numeric enum aliases through.
    if sync == 4 and lane in (1, 2, 3):
        sync = 3
    elif sync > 2:
        raise ValueError("Unsupported legacy Common Motion Sequence sync mode.")
    if unit > 17 or reset > 2 or not 1 <= low <= high <= 127 or any(row[10:]):
        raise ValueError("Unsupported legacy Common Motion Sequence lane field.")
    # M-only delay and fade-in fields initialized to Yamaha's published zero.
    return switches, _source_motion_words((sync, speed, unit, reset, low, high, 0, 0, 0, 0))


def _source_common_motion_sequence(row):
    if row[2] > 15 or row[3] > 1 or any(v > 1 for v in row[20:36]):
        raise ValueError("Invalid legacy Common Motion Sequence step field.")
    for start in (36, 43):
        if row[start] != 0 or row[start + 1] > 17:
            raise ValueError("Non-preset Common Motion Sequence curve is unsupported.")
        if any(v > 1 for v in row[start + 4:start + 7]):
            raise ValueError("Invalid legacy Common Motion Sequence curve switch.")
    # Direction was a curve flag in MODX, native carries it per step.
    types = [ab + 2 * row[42 if ab == 0 else 49] for ab in row[20:36]]
    # Native-only grid and loop start use documented initial values. Keep
    # explicit amplitude/shape switches even when Forge normalized them.
    return _source_motion_words((*row[:4], 3, 0, 0, *row[4:20], *types, *row[36:42], *row[43:49]))


def _source_common_motion_candidates(legacy):
    """Offline source-derived rows and a separate Common switch patch."""
    sk, settings = _source_common_motion_lane(_source_motion_record(legacy, 0x4A, 15))
    out = {bytes.fromhex("06001200"): settings}
    for seq in range(8):
        out[bytes((6, 1, seq, 0))] = _source_common_motion_sequence(
            _source_motion_record(legacy, 0x60 + seq, 50))
    ad = _source_motion_record(legacy, 0x49, 64)
    for lane in range(4):
        idx = lane * 16
        switches, settings = _source_common_motion_lane(ad[idx:idx + 16], lane)
        out[bytes((6, 6, idx, 0))] = switches
        out[bytes((6, 7, idx, 0))] = settings
        for seq in range(8):
            out[bytes((6, 8, idx + seq, 0))] = _source_common_motion_sequence(
                _source_motion_record(legacy, idx + seq, 50))
    master = _switch(_source_motion_record(legacy, 0x48, 6)[0])
    return ({address: _bulk_packet(address, row) for address, row in out.items()},
            {10: master, **dict(zip(range(22, 26), sk, strict=True))})


def _source_common_motion_report(legacy, expected, modern, isolated):
    try:
        packets, switches = _source_common_motion_candidates(legacy)
    except ValueError as exc:
        return {"status": "not_covered", "reason": str(exc)}
    match_count = sum(expected.get(a) == p for a, p in packets.items())
    native_switches = modern.get(bytes.fromhex("06000100"), b"")
    remaining = modern.keys() - isolated.keys() - packets.keys()
    return {"status": "offline_only", "rows": len(packets),
            "matched_library_capture": match_count,
            "switch_fields": len(switches),
            "matched_library_switch_fields": sum(native_switches[i:i + 1] == bytes((v,))
                                                 for i, v in switches.items()),
            "combined_address_count_only": len((isolated.keys() | packets.keys()) & modern.keys()),
            "native_addresses_still_missing": len(remaining),
            "remaining_address_groups": dict(sorted(Counter(map(_packet_family, remaining)).items()))}


def _source_common_core_candidates(legacy, forge, *, audit_without_super_knob=False):
    """Source-preserving isolated Common rows; no buffer assembly or MIDI.

    MODX MIDI Data List pp. 199–204 and MONTAGE M pp. 230–235.
    Unsupported enum conversions fail closed. Published initialization is
    used only for fields absent from the legacy model.
    """
    def record(mid, length):
        return _source_motion_record(legacy, mid, length)

    def bounded(values, ranges):
        if len(values) != len(ranges) or any(not low <= v <= high
                for v, (low, high) in zip(values, ranges)):
            raise ValueError("Unsupported legacy Common core value.")
        return _source_motion_words(values)

    def u14(row, i):
        return row[i] * 128 + row[i + 1]

    def knob(v):
        # Pinned Forge v1.74 legacyKnobValueToModern.
        return v * 8 + (max(0, v - 64) >> 3)

    out = {}
    arp = record(0x47, 13)
    if any(arp[i] for i in (1, 2, 5, 6, 11, 12)):
        raise ValueError("Nonzero reserved legacy Common Arp field.")
    _switch(arp[3])
    out[6] = bounded((arp[0], arp[4], 128, u14(arp, 7), u14(arp, 9), 64, 64),
                     ((0, 7), (0, 7), (28, 228), (28, 228), (28, 228), (58, 70), (44, 84)))

    eq = record(0x45, 21)
    # Forge explicitly maps sixteen EQ words but omits High Shape; retain
    # the documented source value at 0x13 rather than the container trailer.
    out[10] = bounded(tuple(eq[i] for i in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 13, 14, 16, 17, 18, 19)),
        ((52, 76), (4, 40), (1, 120), (0, 1), *((52, 76), (14, 54), (1, 120)) * 3,
         (52, 76), (28, 58), (1, 120), (0, 1)))

    ms = record(0x48, 6)
    _switch(ms[0])
    # The M has a wider offset range. Neutral has an exact semantic
    # equivalent; do not extrapolate scaling of non-neutral offsets.
    if any(ms[i] != 64 for i in (2, 4, 5)):
        raise ValueError("Non-neutral legacy Common motion offset not mapped.")
    out[12] = bounded((ms[1], 128, ms[3], 128, 128, 0),
                      ((0, 7), (1, 255), (14, 114), (1, 255), (1, 255), (0, 4)))

    # Offline diagnostic may inspect independent rows when a Super Knob
    # extension is undocumented. The default, and all live calls, reject it.
    if not audit_without_super_knob:
        sk = record(0x4B, 28)
        if sk[17] > 17 or sk[18] or any(sk[19:]):
            raise ValueError("Unsupported legacy Super Knob LED/sync-part state.")
        values = [knob(sk[0]), 0]
        for k in range(8):
            values.extend((knob(sk[1 + 2*k]), 512, knob(sk[2 + 2*k])))
        # Legacy LED list starts at Type 1 and ends at Off. M starts at Off.
        # Waypoint coordinates and midpoint switch are M-only initialized fields.
        values.extend((0 if sk[17] == 17 else sk[17] + 1,
                       0, 0, 0, 0, 31, 31, 15, 7, 23, 7, 23, 15, 15, 23, 7, 23, 7, 15))
        out[13] = bounded(values, ((0, 1023), (0, 1022), *((0, 1023),) * 24,
                                   (0, 44), (0, 127), (0, 6), *((0, 31),) * 16))

    ad = record(0x4E, 28)
    digital = record(0x4F, 23)
    # Main L/R and Off have identical semantics; USB/assign routing counts
    # differ across models, so do not pass through arbitrary output enums.
    if ad[0x16] not in (0, 125) or digital[0x16] not in (0, 125) or ad[6] > 3:
        raise ValueError("Unsupported legacy A/D or digital output routing.")
    _switch(ad[0x17])
    out[14] = bounded((*ad[:6], ad[0x16], *ad[7:12], u14(ad, 12),
                       *ad[14:17], u14(ad, 17), *ad[19:22], ad[27]),
                      ((0, 3), (0, 127), (1, 127), (0, 127), (0, 127), (1, 2),
                       (0, 125), (0, 127), (16, 112), (0, 19), (0, 15),
                       (0, 5), (48, 244), (40, 88), (1, 120),
                       (0, 5), (48, 244), (40, 88), (1, 120), (40, 88), (0, 127)))
    out[15] = bounded((*digital[:5], digital[7], digital[0x16]),
                      ((0, 3), (0, 127), (1, 127), (0, 127), (0, 127), (0, 127), (0, 125)))

    # Shared explicit source-backed CC and mix cells remain field checks;
    # do not fabricate the rest of the 86-byte 02/03 blocks or rotary FX.
    core = record(0x40, 94)
    fields = {bytes.fromhex("06000300"): {
        **{2*i: _word(forge, 152 + 2*i, 96 if i in (2, 3) else 95)
           for i in (*range(6), *range(7, 16))},
        **{32 + 2*i: _word(forge, 184 + 2*i, 1023) for i in range(8)},
        80: bounded((core[29],), ((0, 1),)),
    }, bytes.fromhex("06000200"): {
        32: _source_motion_words((core[0x39],)),
        38: bounded((u14(core, 0x5b),), ((8, 248),)),
        40: bounded((core[0x5d],), ((0, 9),)),
        **{dst: _word(forge, src, limit) for src, dst, limit in _GLOBAL_WORD},
    }}
    return ({bytes((6, 0, idx, 0)): _bulk_packet(bytes((6, 0, idx, 0)), row)
             for idx, row in out.items()}, fields)


def _source_common_core_report(legacy, forge, expected, modern):
    try:
        packets, fields = _source_common_core_candidates(legacy, forge)
    except ValueError as exc:
        return {"status": "not_covered", "reason": str(exc)}
    return {"status": "offline_only", "encoded_rows": len(packets),
            "exact_library_rows": [a.hex() for a, p in packets.items() if expected.get(a) == p],
            "different_library_rows": [a.hex() for a, p in packets.items() if expected.get(a) != p],
            "partial_fields": {a.hex(): {"checked": len(vals),
                "matched": sum(modern.get(a, b"")[i:i+len(v)] == v for i, v in vals.items())}
                for a, vals in fields.items()},
            "still_unverified": ["full Common 02/03", "rotary 09 initialization",
                                 "inactive insertions", "version/framing/opaque flag writes"]}


def _stats_family(address):
    head, family, section, _ = address
    if head == 6:
        if family == 0:
            return {0: "performance_name", 1: "performance_switch"}.get(section, "performance_effect")
        return {2: "scene_common_switches", 3: "scene_common_parameters",
                4: "performance_knob_name", 5: "performance_controller"}[family]
    if head >= 0x20:
        return family
    if family == 0:
        return {0: "part_name", 1: "part_switches", 2: "part_mix", 3: "part_pitch_eq",
                4: "part_insertion", 5: "part_insertion", 6: "part_arpeggio",
                7: "part_lfo", 8: "part_zone", 9: "part_key_controller"}[section]
    return {3: "part_scene", 4: "part_knob_name", 5: "part_controller",
            6: "part_motion_switches", 7: "part_motion_lane",
            8: "part_motion_sequence"}[family]

def compare(blob, capture, original=None):
    packets = element_candidates(blob, oscillator=True)
    packets.update(part_candidates(blob))
    packets.update(state_candidates(blob))
    packets.update(_extended_state_candidates(blob))
    modern = parse_dump(capture, 0x0D)
    legacy = parse_dump(original, 0x07) if original is not None else None
    source_effects = "not_checked"
    if legacy is not None:
        # Reuse the existing strict original-source effect encoder. These
        # packets were tested in isolation earlier; count them only once.
        try:
            source_blocks = _encode_blocks(legacy, None)
        except ValueError as exc:
            source_effects = f"not_covered: {exc}"
        else:
            for addr in source_blocks.keys() & packets.keys():
                if source_blocks[addr] != packets[addr]:
                    raise ValueError("Original and Forge disagree on a shared title block.")
            packets.update(source_blocks)
            source_effects = "encoded_and_compared"
    expected = {}
    cursor = 0
    for address in modern:
        end = capture.index(b"\xf7", cursor) + 1
        expected[address] = capture[cursor:end]
        cursor = end
    by_family = {}
    for address, payload in packets.items():
        family = _stats_family(address)
        stats = by_family.setdefault(family, Counter(checked=0, matched=0, missing=0))
        stats["checked"] += 1
        stats["matched"] += expected.get(address) == payload
        stats["missing"] += address not in expected
    field_stats = {}
    for group, address, dst, value in common_part_fields(blob):
        row = field_stats.setdefault(group, Counter(checked=0, matched=0, missing=0))
        row["checked"] += 1
        row["missing"] += address not in modern
        row["matched"] += modern.get(address, b"")[dst:dst + len(value)] == value
    uncovered = [addr for addr in modern if addr not in packets]
    ungenerated = Counter(map(_packet_family, uncovered))
    remaining = Counter(
        f"06 {addr[1]:02x} {addr[2]:02x}" if addr[:2] == bytes((6, 0))
        else f"06 {addr[1]:02x} *" if addr[0] == 6
        else f"1p 00 {addr[2]:02x}" if 0x10 <= addr[0] < 0x20 and addr[1] == 0
        else _packet_family(addr)
        for addr in uncovered
    )
    policy = arpeggio_policy(legacy, blob, modern) if legacy is not None else None
    global_arp = _switch(blob[38])
    capture_global = _switch(at(modern.get(bytes.fromhex("06000100"), b""), 9, 1)[0])
    part_names_matched, part_arp_mismatches = 0, []
    sidechains_matched = scene_words_matched = 0
    for slot in range(blob[6695]):
        record = _COMMON + _PART * slot
        part_names_matched += (native_name(at(blob, record + 4, 20)) ==
                               modern.get(bytes((0x10 + slot, 0, 0, 0))))
        routing = modern.get(bytes((0x10 + slot, 0, 3, 0)), b"")
        sidechains_matched += sum(
            _word(blob, record + src, 127) == at(routing, dst, 2)
            for src, dst in ((270, 0x3A), (272, 0x3C)))
        # Only the nine explicit decodeMGenerationSceneMix words,
        # not the whole Scene or an assertion that values are memorized.
        for scene in range(8):
            stored = record + 674 + scene * 84
            native = modern.get(bytes((0x10 + slot, 3, scene, 0)), b"")
            scene_words_matched += sum(
                _word(blob, stored + i * 2) == at(native, 2 + i * 2, 2)
                for i in range(9))
        arp = _switch(blob[record + 100])
        readback = _switch(at(modern.get(bytes((0x10 + slot, 0, 1, 0)), b""), 0x47, 1)[0])
        if arp != readback:
            part_arp_mismatches.append(slot + 1)
    return {
        "isolated_wire_packets": by_family, "part_names_matched": part_names_matched,
        "part_names_checked": blob[6695], "forge_global_arp": global_arp,
        "capture_global_arp": capture_global,
        "part_arp_mismatch_slots": part_arp_mismatches,
        "sidechains_matched": sidechains_matched, "sidechains_checked": blob[6695] * 2,
        "scene_words_matched": scene_words_matched, "scene_words_checked": blob[6695] * 72,
        "common_part_fields": field_stats, "ungenerated_readback_packets": ungenerated,
        "ungenerated_address_groups": dict(sorted(remaining.items())),
        "native_envelope_audit": audit_awm2_envelope(modern, blob[6695], packets) if blob[6695] <= 8 else None,
        "original_source_effect_packets": source_effects,
        "arpeggio_three_way": policy,
        "source_common_core_candidate": _source_common_core_report(legacy, blob, expected, modern)
        if legacy is not None else None,
        "source_common_motion_candidate": _source_common_motion_report(legacy, expected, modern, packets)
        if legacy is not None else None,
        "source_arp_candidate": _source_arp_report(legacy, blob, packets, expected) if legacy is not None else None,
        "source_arp_parameter_comparison": original_arp_fields(legacy, blob) if legacy is not None else None,
        "unverified_for_transmission": [
            "framing/metadata writes and minimum complete temporary-buffer sequence",
            "full Performance/Part/Scene state and initialized slots",
            "arpeggio, motion-sequence and controller behavior",
            "non-preset dependencies and other engines/models",
        ],
        "safe_to_send": False,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("forge_dpfm", type=Path)
    ap.add_argument("m6_capture", type=Path)
    ap.add_argument("--original", type=Path, help="Compare original MODX Arp switches.")
    args = ap.parse_args()
    try:
        result = compare(read_bounded(args.forge_dpfm), read_bounded(args.m6_capture),
                         read_bounded(args.original) if args.original else None)
    except (ValueError, OSError) as exc:
        ap.exit(1, f"Input rejected: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
