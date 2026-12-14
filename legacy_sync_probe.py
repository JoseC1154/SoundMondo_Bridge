#!/usr/bin/env python3
# SoundMondo Bridge | offline legacy mapping probe | source signature: smbridge-legacy-probe-v1
"""Compare documented MODX fields with MONTAGE M edit-buffer readback.

This does not build a full sound, modify files, or open MIDI ports. It predicts
selected wire-field values and checks them against a separately captured result.
"""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re

MAX_BYTES = 5_000_000
PROFILES = {
    0x07: (3, bytes.fromhex("0e 25 00"), bytes.fromhex("0f 25 00")),
    0x0D: (4, bytes.fromhex("04 04 00 00"), bytes.fromhex("05 04 00 00")),
}


def parse_dump(data: bytes, model: int) -> dict[bytes, bytes]:
    width, header, footer = PROFILES[model]
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Missing or oversized SysEx capture.")
    packets = {}
    cursor = 0
    while cursor < len(data):
        end = data.find(b"\xf7", cursor)
        if end < 0:
            raise ValueError("Unterminated SysEx packet.")
        packet = data[cursor:end + 1]
        if (len(packet) < 10 + width or packet[:5] != b"\xf0\x43\x00\x7f\x1c"
                or packet[7] != model or any(x > 127 for x in packet[1:-1])):
            raise ValueError("Not a Device Number 1 bulk dump for the requested model.")
        if packet[5] * 128 + packet[6] != len(packet) - 9 or sum(packet[7:-1]) % 128:
            raise ValueError("Packet length or checksum does not match.")
        address = packet[8:8 + width]
        if address in packets:
            raise ValueError("Repeated address in capture.")
        packets[address] = packet[8 + width:-2]
        cursor = end + 1
    if next(iter(packets)) != header or next(reversed(packets)) != footer:
        raise ValueError("Expected one Performance edit buffer with header and footer.")
    if packets[header] or packets[footer]:
        raise ValueError("Unexpected payload in the edit-buffer boundary.")
    return packets


def at(data: bytes, start: int, width: int) -> bytes:
    result = data[start:start + width]
    if len(result) != width:
        raise ValueError("A documented field is missing or truncated.")
    return result


def native_name(source: bytes) -> bytes:
    title = source.split(b"\x00", 1)[0].rstrip(b" ")
    if not title or any(not 32 <= x <= 126 for x in title):
        raise ValueError("Expected a printable Yamaha Performance or Part title.")
    return title.ljust(20, b"\x00")


def read_forge_wave_map(path: Path) -> dict[int, int]:
    # External mapping only: do not vendor Forge data or accept unknown versions.
    with path.open("rb") as f:
        raw = f.read(6_000_001)
    if sha256(raw).hexdigest() != "3688031013cb65faed9f23fd6f500f76ad8bf6c91a039d7c1fc58b9d70560325":
        raise ValueError("Unknown Forge waveform map version.")
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    result = {}
    for row in rows:
        if (row["source_model"] == "MODX" and row["target_model"] == "MODX M"
                and row["auto_apply"] == "True" and row["target_waveform_id"].isdigit()):
            src = int(row["source_waveform_id"])
            if src in result:
                raise ValueError("Ambiguous Forge waveform map.")
            result[src] = int(row["target_waveform_id"])
    return result


def compare(source_raw: bytes, target_raw: bytes, wave_map: dict[int, int] | None = None) -> dict:
    classic = parse_dump(source_raw, 0x07)
    modern = parse_dump(target_raw, 0x0D)
    fields = []
    unresolved_waveforms = []

    def test(field, expected, address, offset=0):
        if address not in modern:
            raise ValueError("Missing native block for " + field)
        found = at(modern[address], offset, len(expected))
        fields.append({"field": field, "address": address.hex(" "), "offset": offset,
                       "match": found == expected})

    common = classic.get(bytes.fromhex("30 40 00"), b"")
    title = native_name(at(common, 0, 20))
    test("Performance title", title, bytes.fromhex("06 00 00 00"))
    for field, src_offset, dst_offset in [("Master volume", 56, 6), ("Master pan", 31, 8)]:
        test(field, b"\x00" + at(common, src_offset, 1), bytes.fromhex("06 00 02 00"), dst_offset)

    active_parts = []
    for slot in range(16):
        data = classic.get(bytes((0x31, slot, 0)))
        if data is None:
            continue
        enabled = at(data, 22, 1)
        if enabled not in (b"\x00", b"\x01"):
            raise ValueError("Invalid Part enabled flag.")
        if enabled == b"\x00":
            continue
        active_parts.append(slot + 1)
        label = f"Part {slot + 1} "
        section = 0x10 + slot
        test(label + "name", native_name(at(data, 0, 20)), bytes((section, 0, 0, 0)))
        test(label + "enabled", enabled, bytes((section, 0, 1, 0)))
        kbd = at(data, 23, 1)
        if kbd not in (b"\x00", b"\x01"):
            raise ValueError("Invalid Part keyboard control flag.")
        test(label + "keyboard control", kbd, bytes((section, 0, 1, 0)), 2)
        for field, src_offset, dst_offset in [("volume", 36, 16), ("pan", 37, 18)]:
            test(label + field, b"\x00" + at(data, src_offset, 1),
                 bytes((section, 0, 2, 0)), dst_offset)
        # Native insertion packets use a two-byte preset number and store
        # the side-chain choice separately in Part pitch/effect settings.
        pitch_effect = bytes((section, 0, 3, 0))
        if any(bytes((0x31, family | slot, 0)) in classic for family in (0x20, 0x30)):
            test(label + "insertion routing", b"\x00" + at(data, 0x3B, 1), pitch_effect, 0x14)
        for letter, family, target_zone, side in [("A", 0x20, 4, 0x3A), ("B", 0x30, 5, 0x3C)]:
            insertion = classic.get(bytes((0x31, family | slot, 0)))
            if insertion is None:
                continue
            dest = bytes((section, 0, target_zone, 0))
            test(label + f"insertion {letter} effect type", at(insertion, 0, 2), dest)
            test(label + f"insertion {letter} effect preset", b"\x00" + at(insertion, 2, 1), dest, 2)
            for parameter in range(24):
                test(label + f"insertion {letter} parameter {parameter + 1}",
                     at(insertion, 3 + parameter * 2, 2), dest, 4 + parameter * 2)
            test(label + f"insertion {letter} side chain", b"\x00" + at(insertion, 0x43, 1),
                 pitch_effect, side)
        # Legacy AWM2 packs Element and Part indexes into one address byte.
        # MONTAGE M separates per-Element amplitude and pitch into two blocks.
        for element in range(8):
            voice_element = classic.get(bytes((0x41, (element << 4) | slot, 0)))
            if voice_element is None:
                continue
            label_element = label + f"Element {element + 1} "
            if wave_map is not None and at(voice_element, 0, 1) == b"\x01":
                hi, lo = at(voice_element, 3, 2)
                source_wave = hi * 128 + lo
                mapped = wave_map.get(source_wave) if at(voice_element, 1, 1) == b"\x00" else None
                if mapped is None or not 0 <= mapped < 16384:
                    unresolved_waveforms.append({"part": slot + 1, "element": element + 1})
                else:
                    oscillator = bytes((0x20 + slot, 1, element, 0))
                    test(label_element + "waveform preset bank", b"\x00\x00", oscillator)
                    test(label_element + "waveform id", bytes(divmod(mapped, 128)), oscillator, 4)
            for field, source_offset, block, target_offset in [
                ("level", 40, 2, 0), ("coarse tune", 73, 3, 0), ("fine tune", 74, 3, 2)
            ]:
                test(label_element + field, b"\x00" + at(voice_element, source_offset, 1),
                     bytes((0x20 + slot, block, element, 0)), target_offset)
    if not active_parts:
        raise ValueError("No enabled MODX Parts found.")
    legacy_arp = classic.get(bytes.fromhex("30 47 00"))
    arp_matches = (at(legacy_arp, 3, 1) == at(modern.get(bytes.fromhex("06 00 01 00"), b""), 9, 1)
                   if legacy_arp else None)
    return {
        "title": title.rstrip(b"\0").decode("ascii"),
        "source_packets": len(classic), "target_packets": len(modern),
        "source_active_parts": active_parts, "matched_fields": sum(row["match"] for row in fields),
        "field_count": len(fields), "fields": fields,
        "native_address_groups": dict(Counter(f"{address[0]:02x}" for address in modern)),
        "arpeggio_master_match": arp_matches,
        "waveform_mapping_checked": wave_map is not None,
        "unresolved_waveforms": unresolved_waveforms,
        "full_conversion_verified": False,
    }


def read_bounded(path: Path) -> bytes:
    with path.open("rb") as f:
        return f.read(MAX_BYTES + 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("modx", type=Path)
    ap.add_argument("montage_m", type=Path)
    ap.add_argument("--forge-waveform-map", type=Path)
    args = ap.parse_args()
    try:
        wave_map = read_forge_wave_map(args.forge_waveform_map) if args.forge_waveform_map else None
        report = compare(read_bounded(args.modx), read_bounded(args.montage_m), wave_map)
    except (OSError, ValueError) as exc:
        ap.exit(1, f"Capture rejected: {exc}\n")
    print(json.dumps(report, indent=2))
    return 0 if report["matched_fields"] == report["field_count"] and not report["unresolved_waveforms"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
