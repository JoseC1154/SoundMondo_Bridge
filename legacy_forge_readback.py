#!/usr/bin/env python3
# SoundMondo Bridge | Forge DPFM diagnostic | source signature: smbridge-forge-readback-v1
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
# invert only the explicit state and contiguous native numerical rows.
_COMMON, _PART, _ENGINE, _EL_ELEMENT = 6701, 5765, 2503, 313
_LINK, _HEAD = bytes.fromhex("0000000800"), bytes.fromhex("00002b")
_ROWS = {0: (0, 43), 2: (91, 54), 3: (149, 48), 4: (201, 108)}


def _switch(value):
    if value not in (0, 1):
        raise ValueError("Invalid switch in Forge intermediate.")
    return value


def _from_element(element, family):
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


def element_candidates(blob):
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
            for family in _ROWS:
                address = bytes((0x20 + part, family, index, 0))
                packets[address] = _bulk_packet(address, _from_element(element, family))
    return packets


def compare(blob, capture):
    packets = element_candidates(blob)
    modern = parse_dump(capture, 0x0D)
    expected = {}
    cursor = 0
    for address in modern:
        end = capture.index(b"\xf7", cursor) + 1
        expected[address] = capture[cursor:end]
        cursor = end
    by_family = {}
    for address, payload in packets.items():
        stats = by_family.setdefault(address[1], Counter(checked=0, matched=0, missing=0))
        stats["checked"] += 1
        stats["matched"] += expected.get(address) == payload
        stats["missing"] += address not in expected
    global_arp = _switch(blob[38])
    capture_global = _switch(at(modern.get(bytes.fromhex("06000100"), b""), 9, 1)[0])
    part_names_matched, part_arp_mismatches = 0, []
    for slot in range(blob[6695]):
        record = _COMMON + _PART * slot
        part_names_matched += (native_name(at(blob, record + 4, 20)) ==
                               modern.get(bytes((0x10 + slot, 0, 0, 0))))
        arp = _switch(blob[record + 100])
        readback = _switch(at(modern.get(bytes((0x10 + slot, 0, 1, 0)), b""), 0x47, 1)[0])
        if arp != readback:
            part_arp_mismatches.append(slot + 1)
    return {
        "isolated_wire_packets": by_family, "part_names_matched": part_names_matched,
        "part_names_checked": blob[6695], "forge_global_arp": global_arp,
        "capture_global_arp": capture_global,
        "part_arp_mismatch_slots": part_arp_mismatches, "safe_to_send": False,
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
