#!/usr/bin/env python3
# SoundMondo Bridge | offline M6 block encoder | source signature: smbridge-legacy-m6-blocks-v2
"""Generate and independently compare selected native M6 Performance packets.

This builds isolated packets in memory for testing, never edits a capture,
produces a sendable Performance, or opens a MIDI port.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from legacy_m6_layout import inspect_layout
from legacy_m6_awm2 import amplitude, filter_fields, forge_v174_breakpoint_comparison, forge_v174_filter_comparison, pitch
from legacy_sync_probe import at, native_name, parse_dump, read_bounded, read_forge_wave_map

# Source lengths and destination block addresses are defined in the Yamaha
# Data Lists. Only observed effect types with exact readback are enabled.
_GLOBAL_EFFECTS = {
    0x41: (71, 7, {0x0102}),  # Reverb
    0x42: (72, 8, {0x0310}),  # Variation
    0x43: (68, 4, {0x0000}),  # A/D insertion A
    0x44: (68, 5, {0x0000}),  # A/D insertion B
    0x46: (72, 11, {0x0820}),  # Master effect
}
_PART_EFFECT_TYPES = {0x0D30, 0x0410, 0x0D00, 0x0112, 0x0810}


def _bulk_packet(address: bytes, payload: bytes) -> bytes:
    if len(address) != 4 or not payload or any(b > 127 for b in address + payload):
        raise ValueError("Invalid M6 block or non-MIDI data.")
    body = b"\x0d" + address + payload
    if len(body) > 16383:
        raise ValueError("M6 block exceeds the byte count.")
    return (b"\xf0\x43\x00\x7f\x1c" + bytes(divmod(len(body), 128))
            + body + bytes((-sum(body) % 128, 0xF7)))


def _effect_block(data: bytes, length: int, allowed: set[int]) -> bytes:
    if len(data) != length:
        raise ValueError("Unexpected legacy effect block length.")
    if int.from_bytes(data[:2], "big") not in allowed:
        raise ValueError("No verified mapping for this effect type.")
    # Preserve the 24 parameters. Expand the 7-bit preset index to 14 bits.
    # Legacy routing, side chain and extra effect controls live separately
    # on M6; they are intentionally not folded into this effect packet.
    return data[:2] + b"\x00" + data[2:51]


def _part_flags(classic: dict[bytes, bytes]) -> list[int]:
    flags = []
    for slot in range(16):
        part = classic.get(bytes((0x31, slot, 0)))
        if part is None:
            continue
        flag = at(part, 22, 1)
        if flag not in (b"\0", b"\1"):
            raise ValueError("Invalid Part enabled flag.")
        if flag == b"\1":
            flags.append(slot)
    if not flags:
        raise ValueError("Missing active Part.")
    return flags


def _oscillator(data: bytes, wave_map: dict[int, int]) -> bytes:
    if len(data) != 103 or data[0] != 1 or data[1] != 0:
        raise ValueError("Expected an enabled AWM2 element with a preset waveform.")
    mapped = wave_map.get(data[3] * 128 + data[4])
    if mapped is None or not 1 <= mapped <= 7620:
        raise ValueError("No verified native preset waveform mapping.")
    if (data[2] > 7 or data[8] == 0 or data[12] > 7 or not data[15]
            or not data[16] or data[23] > 2 or not 5 <= data[37] <= 21):
        raise ValueError("Invalid legacy oscillator field.")
    # MONTAGE M Data List, 2p 01 ee 00. Receive Note Off, Key Assign,
    # Alternate Group and Output Select are protocol-fixed, not defaults
    # inferred from the reference capture.
    around_delay = (*data[8:19], data[23], 0, data[37])
    return (bytes((0, 0, 0, data[2], *divmod(mapped, 128), 0, 1, 0, 1, 0, 0))
            + bytes(b for value in around_delay for b in (0, value)))


def _encode_blocks(classic: dict[bytes, bytes], wave_map: dict[int, int] | None) -> dict[bytes, bytes]:
    blocks = {b"\x06\x00\x00\x00": native_name(at(classic.get(b"\x30\x40\x00", b""), 0, 20))}
    for source_zone, (length, target_zone, allowed) in _GLOBAL_EFFECTS.items():
        data = classic.get(bytes((0x30, source_zone, 0)), b"")
        blocks[bytes((6, 0, target_zone, 0))] = _effect_block(data, length, allowed)
    for slot in _part_flags(classic):
        section = 0x10 + slot
        part = classic[bytes((0x31, slot, 0))]
        blocks[bytes((section, 0, 0, 0))] = native_name(at(part, 0, 20))
        for source_family, target_zone in ((0x20, 4), (0x30, 5)):
            data = classic.get(bytes((0x31, source_family | slot, 0)), b"")
            blocks[bytes((section, 0, target_zone, 0))] = _effect_block(data, 68, _PART_EFFECT_TYPES)
        if wave_map is not None:
            for element in range(8):
                osc = classic.get(bytes((0x41, element << 4 | slot, 0)))
                if osc is None:
                    continue
                enabled = at(osc, 0, 1)
                if enabled == b"\0":
                    continue
                address = bytes((0x20 + slot, 1, element, 0))
                blocks[address] = _oscillator(osc, wave_map)
                blocks[bytes((0x20 + slot, 3, element, 0))] = pitch(osc)
    return {address: _bulk_packet(address, payload) for address, payload in blocks.items()}


def _scene_fields(classic: dict[bytes, bytes], modern: dict[bytes, bytes]) -> list[bool]:
    # Compare independently documented selectors and the eight common switches.
    # Do not infer ranges, mixing values, controllers or M-only defaults.
    scene = classic.get(b"\x30\x4c\x00", b"")
    if len(scene) != 128:
        raise ValueError("Unexpected legacy scene block length.")
    matches = []
    for n in range(8):
        start = n * 16 + 1
        select = at(scene, start, 2)
        flags = at(scene, start + 2, 8)
        if any(x > 7 for x in select) or any(x > 1 for x in flags):
            raise ValueError("Invalid legacy scene value.")
        target_flags = at(modern.get(bytes((6, 2, n, 0)), b""), 0, 8)
        target_select = at(modern.get(bytes((6, 3, n, 0)), b""), 0, 4)
        matches.extend(x == y for x, y in zip(flags, target_flags))
        matches.extend((bytes((0, select[0])) == target_select[:2],
                        bytes((0, select[1])) == target_select[2:]))
    return matches


def _candidate_fields(classic: dict[bytes, bytes], modern: dict[bytes, bytes],
                      include_awm2: bool) -> dict:
    result = {"amplitude_exact_blocks": 0, "filter_exact_shared_fields_blocks": 0,
              "checked_elements": 0, "forge_amplitude_matches": 0,
              "forge_filter_shared_matches": 0, "amplitude_mismatch_offsets": Counter(),
              "filter_mismatch_offsets": Counter(), "filter_unmapped_bytes_per_block": set(),
              "effect_routing_matched": 0, "effect_routing_checked": 0}
    for slot in _part_flags(classic):
        master = classic[bytes((0x31, slot, 0))]
        routing = modern.get(bytes((0x10 + slot, 0, 3, 0)), b"")
        for source, offset, destination in ((master, 0x3B, 0x14),
                (classic[bytes((0x31, 0x20 | slot, 0))], 0x43, 0x3A),
                (classic[bytes((0x31, 0x30 | slot, 0))], 0x43, 0x3C)):
            result["effect_routing_checked"] += 1
            result["effect_routing_matched"] += (b"\0" + at(source, offset, 1) ==
                                                 routing[destination:destination + 2])
        if not include_awm2:
            continue
        for e in range(8):
            address = bytes((0x41, e << 4 | slot, 0))
            block = classic.get(address)
            if block is None or at(block, 0, 1) == b"\0":
                continue
            result["checked_elements"] += 1
            modern_amp = modern.get(bytes((0x20 + slot, 2, e, 0)), b"")
            modern_filter = modern.get(bytes((0x20 + slot, 4, e, 0)), b"")
            amp = amplitude(block)
            filt = filter_fields(classic.get(bytes((0x42, address[1], 0)), b""))
            if len(modern_amp) != len(amp) or len(modern_filter) < len(filt):
                raise ValueError("Incomplete native AWM2 element reference.")
            for field, candidate, reference in (("amplitude", amp, modern_amp),
                                                ("filter", filt, modern_filter)):
                different = [f"{idx:02x}" for idx in range(0, len(candidate), 2)
                             if candidate[idx:idx + 2] != reference[idx:idx + 2]]
                result[field + "_mismatch_offsets"].update(different)
                exact_key = ("amplitude_exact_blocks" if field == "amplitude"
                             else "filter_exact_shared_fields_blocks")
                result[exact_key] += not different
            result["forge_amplitude_matches"] += (forge_v174_breakpoint_comparison(amp, 0x22) ==
                                                  modern_amp)
            result["forge_filter_shared_matches"] += (forge_v174_filter_comparison(classic[bytes((0x42, address[1], 0))]) ==
                                                      modern_filter[:len(filt)])
            result["filter_unmapped_bytes_per_block"].add(len(modern_filter) - len(filt))
    result["filter_unmapped_bytes_per_block"] = sorted(result["filter_unmapped_bytes_per_block"])
    return result


def compare_generated(source: bytes, target: bytes, wave_map: dict[int, int] | None = None, *, layout: bool = False) -> dict:
    classic = parse_dump(source, 0x07)
    generated = _encode_blocks(classic, wave_map)
    modern = parse_dump(target, 0x0D)
    # The parser verifies the fixture framing and rejects duplicate addresses
    # before comparison. Compare against exact wire bytes, not source-shaped data.
    cursor = 0
    matches = {}
    for address in modern:
        end = target.index(b"\xf7", cursor) + 1
        if address in generated:
            matches[address.hex()] = generated[address] == target[cursor:end]
        cursor = end
    for address in generated:
        matches.setdefault(address.hex(), False)
    scenes = _scene_fields(classic, modern)
    arp_src = at(classic.get(b"\x30\x47\x00", b""), 3, 1)
    arp_dst = at(modern.get(b"\x06\x00\x01\x00", b""), 9, 1)
    if any(x not in (0, 1) for x in arp_src + arp_dst):
        raise ValueError("Invalid Performance arpeggio master flag.")
    evidence = _candidate_fields(classic, modern, wave_map is not None)
    uncovered = set(modern) - set(generated)
    blockers = ["no complete target edit buffer"]
    if uncovered:
        blockers.append("native reference addresses not generated")
    if not all(matches.values()):
        blockers.append("generated packets do not all match")
    if not all(scenes):
        blockers.append("scene fields differ")
    if arp_src != arp_dst:
        blockers.append("arpeggio master behavior differs")
    if evidence["amplitude_mismatch_offsets"] or evidence["filter_mismatch_offsets"]:
        blockers.append("element field differences unresolved")
    if not evidence["checked_elements"]:
        blockers.append("no AWM2 elements verified")
    if any(evidence["filter_unmapped_bytes_per_block"]):
        blockers.append("M-only/undocumented filter bytes not mapped")
    if evidence["effect_routing_matched"] != evidence["effect_routing_checked"]:
        blockers.append("routing fields absent or different")
    return {"generated_packets": len(generated), "exact_wire_matches": sum(matches.values()),
            "mismatched_packets": [hexaddr for hexaddr, ok in matches.items() if not ok],
            "reference_packets": len(modern), "scene_fields_checked": len(scenes),
            "matched_scene_fields": sum(scenes), "arpeggio_master_match": arp_src == arp_dst,
            "candidate_fields": evidence,
            "reference_addresses_not_generated": len(uncovered),
            "reference_group_counts_not_generated": dict(sorted(Counter(
                f"{address[0]:02x}" for address in uncovered).items())),
            "readiness_blockers": blockers, "ready_for_midi": False,
            **({"layout": inspect_layout(classic, modern, _part_flags(classic), set(generated))}
               if layout else {})}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modx", type=Path)
    parser.add_argument("montage_m", type=Path)
    parser.add_argument("--forge-waveform-map", type=Path)
    parser.add_argument("--layout", action="store_true", help="Compare recurring Performance and Part fields.")
    args = parser.parse_args()
    try:
        wave_map = read_forge_wave_map(args.forge_waveform_map) if args.forge_waveform_map else None
        report = compare_generated(read_bounded(args.modx), read_bounded(args.montage_m), wave_map, layout=args.layout)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Capture rejected: {exc}\n")
    print(json.dumps(report, indent=2))
    return 2 if (report["mismatched_packets"] or
                 report["scene_fields_checked"] != report["matched_scene_fields"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
