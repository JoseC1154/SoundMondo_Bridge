# SoundMondo Bridge | offline native envelope audit | source signature: smbridge-legacy-envelope-v1
"""Audit this eight-element AWM2 wire layout; never assemble or transmit a dump."""
from legacy_sync_probe import PROFILES, parse_dump

_, HEADER, FOOTER = PROFILES[0x0D]
VERSION = bytes.fromhex("00007f00")
VERSION_120 = bytes.fromhex("000100020000")


def _family(top, row, indices, size):
    return [(bytes((top, row, i, 0)), size) for i in indices]


def _core(top, lengths):
    return [(bytes((top, 0, i, 0)), length) for i, length in lengths]


def _motion(top):
    return [item for row, size, seqs in ((6, 4, 1), (7, 20, 1), (8, 102, 8))
            for item in _family(top, row, (16 * lane + seq for lane in range(4)
                                            for seq in range(seqs)), size)]


def common_schema():
    # Yamaha MONTAGE M bulk table plus observed 18-byte Controller Box,
    # confirmed independently in both native Firmware/Soundmondo dumps.
    core = (20, 29, 86, 86, 52, 52, 14, 52, 52, 68, 34, 52, 12, 90, 42, 14)
    return [(HEADER, 0), (VERSION, 6)] + _core(6, [*enumerate(core), (18, 20)]) + [
        item for row, count, size in ((1, 8, 102), (2, 8, 19), (3, 8, 44), (4, 8, 16), (5, 32, 18))
        for item in _family(6, row, range(count), size)] + _motion(6) + _family(6, 9, [0], 8)


def awm2_schema(slots):
    if not 1 <= slots <= 8:
        raise ValueError("Only the diagnostic 1–8 slot AWM2 envelope is covered.")
    schema = common_schema()
    for top in range(0x10, 0x10 + slots):
        core = (20, 81, 94, 62, 52, 52, 100, 68, 26, 64)
        schema.extend(_core(top, enumerate(core)))
        schema.extend(_family(top, 3, range(8), 80))
        schema.extend(_family(top, 4, range(8), 16))
        schema.extend(_family(top, 5, range(32), 18))
        schema.extend(_motion(top))
    for top in range(0x20, 0x20 + slots):
        for row, size in enumerate((43, 40, 54, 48, 108)):
            schema.extend(_family(top, row, range(8), size))
    return schema + [(FOOTER, 0)]


def _has_prefix(blocks, schema):
    return list((addr, len(data)) for addr, data in blocks.items())[:len(schema)] == schema


def common_envelope_report(raw):
    blocks = parse_dump(raw, 0x0D)
    return {"matches_common_order_and_sizes": _has_prefix(blocks, common_schema()),
            "version_is_1_2_0": blocks.get(VERSION) == VERSION_120,
            "packet_count": len(blocks)}


def audit_awm2_envelope(blocks, slots, candidate_packets):
    """Readback order is an independent structural check, not a source of bytes."""
    schema = awm2_schema(slots)
    missing = [addr.hex() for addr, _ in schema if addr not in candidate_packets]
    sizes = dict(schema)
    incompatible = []
    for address, frame in candidate_packets.items():
        if (address not in sizes or len(frame) != sizes[address] + 14
                or frame[8:12] != address):
            incompatible.append(address.hex())
    return {
        "readback_matches_order_and_sizes": len(blocks) == len(schema) and _has_prefix(blocks, schema),
        "readback_version_is_1_2_0": blocks.get(VERSION) == VERSION_120,
        "candidate_missing_addresses": missing,
        "candidate_incompatible_addresses": incompatible,
        # Reserved flag words differ between valid dumps. Never use the
        # readback as filler or assume that a shape match permits sending.
        "performance_flag_other_words_nonzero": any(blocks.get(bytes.fromhex("06090000"), b"")[2:]),
        "safe_to_send": False,
    }
