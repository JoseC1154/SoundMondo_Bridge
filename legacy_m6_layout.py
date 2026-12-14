# SoundMondo Bridge | offline native layout diagnostics | source signature: smbridge-legacy-m6-layout-v1
"""Source-only fields plus separate readback coverage; never assembles or sends MIDI."""
from collections import Counter

from legacy_sync_probe import at

# Yamaha MODX Data List, 30 40 00; MONTAGE M Data List, 06 00 02 00.
_COMMON = (
    ("volume", 0x38, 0x06), ("pan", 0x1F, 0x08),
    ("aeg_attack", 0x21, 0x0A), ("aeg_decay", 0x22, 0x0C),
    ("aeg_sustain", 0x23, 0x0E), ("aeg_release", 0x24, 0x10),
    ("feg_attack", 0x25, 0x12), ("feg_decay", 0x26, 0x14),
    ("feg_release", 0x28, 0x16), ("feg_depth", 0x29, 0x18),
    ("cutoff", 0x2A, 0x1A), ("resonance", 0x2B, 0x1C),
    ("portamento_time", 0x39, 0x20), ("unit_multiply", 0x5D, 0x28),
)

# 31 0p 00 -> 1p 00 02 00 and 1p 00 03 00. Keep wrapped ranges
# intact: on these instruments a low limit above high can be meaningful.
_MIX = (
    ("main_category", 0x14, 0), ("sub_category", 0x15, 2),
    ("velocity_low", 0x1C, 4), ("velocity_high", 0x1D, 6),
    ("note_low", 0x1E, 8), ("note_high", 0x1F, 10),
    ("velocity_depth", 0x22, 12), ("velocity_offset", 0x23, 14),
    ("volume", 0x24, 16), ("pan", 0x25, 18),
    ("reverb_send", 0x29, 20), ("variation_send", 0x2A, 22), ("dry_level", 0x2C, 24),
)
_PITCH = (
    ("pitch_bend_upper", 0x20, 0), ("pitch_bend_lower", 0x21, 2),
    ("note_shift", 0x2D, 6), ("insertion_routing", 0x3B, 0x14),
)


def _switch(data, offset):
    value = at(data, offset, 1)
    if value not in (b"\x00", b"\x01"):
        raise ValueError("Invalid legacy switch.")
    return value


def candidate_fields(classic, slots):
    """Return named offset/payload candidates derived only from the legacy source."""
    fields = []

    def add(group, address, name, dst, value):
        fields.append((group, address, name, dst, value))

    def words(group, address, data, schema):
        for name, src, dst in schema:
            add(group, address, name, dst, b"\0" + at(data, src, 1))

    perf = classic.get(bytes.fromhex("304000"), b"")
    common = bytes.fromhex("06000200")
    words("performance_common", common, perf, _COMMON)
    for name, src, dst in (
        ("tempo", 0x2C, 0x1E),
        ("swing", 0x5B, 0x26),
    ):
        add("performance_common", common, name, dst, at(perf, src, 2))
    add("performance_common", common, "selected_scene", 0x2A,
        b"\0" + at(classic.get(bytes.fromhex("304c00"), b""), 0, 1))
    add("arpeggio", bytes.fromhex("06000100"), "global_switch", 9,
        _switch(classic.get(bytes.fromhex("304700"), b""), 3))

    for slot in slots:
        part = classic.get(bytes((0x31, slot, 0)), b"")
        addr = lambda zone: bytes((0x10 + slot, 0, zone, 0))
        words("part_mix", addr(2), part, _MIX)
        words("part_pitch_effect", addr(3), part, _PITCH)
        hi, lo = at(part, 0x27, 2)
        if hi > 15 or lo > 15:
            raise ValueError("Invalid legacy nibble-encoded detune.")
        add("part_pitch_effect", addr(3), "detune", 4, bytes(divmod(hi * 16 + lo, 128)))
        for name, src, dst in (("enabled", 0x16, 0), ("keyboard_control", 0x17, 2),
                               ("mute", 0x18, 3), ("mono_poly", 0x36, 9)):
            add("part_switch", addr(1), name, dst, _switch(part, src))
        add("arpeggio", addr(1), "part_switch", 0x47,
            _switch(classic.get(bytes((0x31, 0x60 | slot, 0)), b""), 0))
    return fields


def inspect_layout(classic, modern, slots, generated_addresses):
    evidence, differences, compared = {}, [], Counter()
    for group, address, name, offset, expected in candidate_fields(classic, slots):
        observed = at(modern.get(address, b""), offset, len(expected))
        compared[group] += 1
        evidence.setdefault((group, name), []).append((expected, observed))
        if expected != observed:
            differences.append({"field": name, "address": address.hex(), "offset": offset,
                                "source_derived": int.from_bytes(expected, "big"),
                                "reference": int.from_bytes(observed, "big")})
    counts = Counter()
    for address in modern:
        block = address[0]
        if address in generated_addresses:
            group = "isolated_packets_generated"
        elif block in (4, 5):
            group = "whole_performance_framing_not_generated"
        elif block == 0:
            group = "format_metadata_not_generated"
        elif block == 6:
            group = "performance_common_not_generated"
        elif 0x10 <= block <= 0x1F:
            group = ("active_part_not_generated" if block - 0x10 in slots
                     else "other_part_unresolved_not_safe_to_omit")
        elif 0x20 <= block <= 0x2F:
            group = ("active_part_awm2_not_generated" if block - 0x20 in slots
                     else "other_part_awm2_unresolved_not_safe_to_omit")
        else:
            group = "other_engine_or_unknown_not_generated"
        counts[group] += 1
    global_arp = evidence["arpeggio", "global_switch"][0]
    part_arp = evidence.get(("arpeggio", "part_switch"), [])
    return {
        "fields_checked": dict(compared), "fields_matched": sum(compared.values()) - len(differences),
        "field_differences": differences, "reference_coverage": dict(counts),
        # This is only the state in the two dumps. It says nothing about what
        # happens after toggling Arp, restoring scenes, or activating Parts.
        "source_active_parts_with_arp_enabled": sum(
            global_arp[0] == b"\1" and values[0] == b"\1" for values in part_arp),
        "reference_corresponding_parts_with_arp_enabled": sum(
            global_arp[1] == b"\1" and values[1] == b"\1" for values in part_arp),
        "safe_to_send": False,
    }
