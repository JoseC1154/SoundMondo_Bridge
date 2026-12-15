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

from legacy_m6_blocks import _bulk_packet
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


def _part_knob_name(part, index):
    # Yamaha p. 246 and Forge writeLegacyPartAssignableKnobNames.
    name = at(part, 1348 + index * 21, 16)
    if any(v and not 32 <= v <= 126 for v in name):
        raise ValueError("Invalid Part assignable knob name.")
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
            packets[addr] = _bulk_packet(addr, _part_knob_name(part, index))
        for lane in range(4):
            for family, payload in zip((6, 7), _part_motion_lane(part, lane), strict=True):
                addr = bytes((head, family, lane << 4, 0))
                packets[addr] = _bulk_packet(addr, payload)
            for seq in range(8):
                addr = bytes((head, 8, (lane << 4) | seq, 0))
                packets[addr] = _bulk_packet(addr, _part_motion_sequence(part, lane, seq))
    return packets


def compare(blob, capture, original=None):
    packets = element_candidates(blob, oscillator=True)
    packets.update(part_candidates(blob))
    modern = parse_dump(capture, 0x0D)
    expected = {}
    cursor = 0
    for address in modern:
        end = capture.index(b"\xf7", cursor) + 1
        expected[address] = capture[cursor:end]
        cursor = end
    by_family = {}
    for address, payload in packets.items():
        part_families = {4: "part_knob_name", 5: "part_controller", 6: "part_motion_switches",
                         7: "part_motion_lane", 8: "part_motion_sequence"}
        family = part_families[address[1]] if address[0] < 0x20 else address[1]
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
    ungenerated = Counter(_packet_family(addr) for addr in modern if addr not in packets)
    policy = arpeggio_policy(parse_dump(original, 0x07), blob, modern) if original is not None else None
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
        "arpeggio_three_way": policy,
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
