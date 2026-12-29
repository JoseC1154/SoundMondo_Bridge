# FILE: synth_intelligence/attack_library.py
"""Only the pinned Forge v1.74 contiguous legacy AWM2 export.

Evidence: rebuildContiguousPerfYsfc, makeEntrData, finalizePerformanceArtifact
and makeDpfm in the SHA-pinned writer (bridge.FORGE_SHA). No template bytes
are bundled. The unchanged header, gap and ancillary chunks are hash pinned.
"""
from hashlib import sha256
from struct import pack

from legacy_sync_probe import native_name

HEADER = "66a422a5e3e148b5a6755bbecb5101face4accaa5db48ad309481b79780940ba"
GAP = "ac3dbe444c5d42a6fba179cb324a1553977b5fdf15099a55a98eb04ccb7f2c3b"
FIXED = {
    b"ESYS": "86b4b54533924d50bb9f49cb08bf500453cb29cc5d2d713c070d8025098f9fa0",
    b"EFVT": "4ae483354daee7c2d9661afb8a0dd1d5122e16f95cd11bcf03be346169868b70",
    b"DSYS": "967dbf85723d7df5968048bb8b93001307f2a31a3bf34be45a157b6ac6407681",
    b"DFVT": "91527a62835f68c9d67bdd1170f4be20b5d8df92b2dbea0487e6d5a301f78fc9",
}
# Six chunk headers, two record headers, fixed Entr fields + delimiters,
# one DPFM and four pinned payloads. Only two 1–20 byte names vary in size.
AUXILIARY = {b"ESYS": (46, 1), b"EFVT": (163, 3), b"DSYS": (1094, 1), b"DFVT": (22219, 3)}
BASE = 64 + 48 + 241 + 6*8 + 2*12 + 27 + 6 + 14969 + sum(n for n, _ in AUXILIARY.values())
SIZES = range(BASE+2, BASE+41)


def _require(ok):
    if not ok:
        raise ValueError("Invalid contiguous AWM2 library")


def validate(data, record):
    """Check every byte, including the Entr index and the Data it references."""
    _require(len(data) in SIZES and len(record) == 14969)
    return _container(data, record, 1)


def validate_balance(data, record, count):
    """Only after the independent role-blend gate verifies this exact record."""
    from legacy_awm2_generic_trial import forge_size
    _require(type(count) is int and 2 <= count <= 8 and len(record) == forge_size(count))
    _require(len(data) - len(record) + 14969 in SIZES)
    return _container(data, record, count)


def _container(data, record, count):
    _require(sha256(data[:64]).hexdigest() == HEADER)
    _require(data[:11] == b"YAMAHA-YSFC" and data[16:21] == b"5.1.2")
    directory = int.from_bytes(data[32:36], "big")
    gap = int.from_bytes(data[48:52], "big")
    _require(directory == 48 and gap == 241)
    cursor = 64 + directory + gap
    _require(sha256(data[64+directory:cursor]).hexdigest() == GAP)
    sections = {}
    for i, tag in enumerate((b"EPFM", b"ESYS", b"EFVT", b"DPFM", b"DSYS", b"DFVT")):
        pos = 64 + 8*i
        _require(data[pos:pos+8] == tag + pack(">I", cursor))
        _require(cursor+8 <= len(data) and data[cursor:cursor+4] == tag)
        end = cursor + 8 + int.from_bytes(data[cursor+4:cursor+8], "big")
        _require(end <= len(data))
        if tag in AUXILIARY:
            length, entries = AUXILIARY[tag]
            _require(end-cursor == 8+length and data[cursor+8:cursor+12] == pack(">I", entries))
            _require(sha256(data[cursor:end]).hexdigest() == FIXED[tag])
        else:
            sections[tag] = data[cursor+8:end]
        cursor = end
    _require(cursor == len(data))

    # The single Entr must index the first Data payload (relative byte 12)
    # with the exact length, ID, engine, Part mask, counter and search text.
    perf = native_name(record[4:24]).rstrip(b"\0").strip()
    part = native_name(record[6705:6725]).rstrip(b"\0").strip()
    _require(perf and part)
    counter = int.from_bytes(data[60:64], "big")
    entry = (pack(">IIII", len(record), 12, 0x00400000, 1)
             + bytes([2 if count == 1 else 0, 0, (1 << count)-1]) + pack(">II", 0, counter-1)
             + b"256:" + part + b":" + perf + b"\0")
    _require(sections[b"EPFM"] == pack(">I4sI", 1, b"Entr", len(entry)) + entry)
    _require(sections[b"DPFM"] == pack(">I4sI", 1, b"Data", len(record)) + record)
    return sha256(data).hexdigest()
