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


def compare(blob, capture):
    packets = element_candidates(blob, oscillator=True)
    for slot in range(blob[6695]):
        part = at(blob, _COMMON + slot * _PART, _PART)
        for index in range(32):
            addr = bytes((0x10 + slot, 5, index, 0))
            packets[addr] = _bulk_packet(addr, _controller(part, index))
    modern = parse_dump(capture, 0x0D)
    expected = {}
    cursor = 0
    for address in modern:
        end = capture.index(b"\xf7", cursor) + 1
        expected[address] = capture[cursor:end]
        cursor = end
    by_family = {}
    for address, payload in packets.items():
        family = "part_controller" if address[0] < 0x20 else address[1]
        stats = by_family.setdefault(family, Counter(checked=0, matched=0, missing=0))
        stats["checked"] += 1
        stats["matched"] += expected.get(address) == payload
        stats["missing"] += address not in expected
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
        "safe_to_send": False,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("forge_dpfm", type=Path)
    ap.add_argument("m6_capture", type=Path)
    args = ap.parse_args()
    try:
        result = compare(read_bounded(args.forge_dpfm), read_bounded(args.m6_capture))
    except (ValueError, OSError) as exc:
        ap.exit(1, f"Input rejected: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
