"""Read-only inspection and reversible Part-volume drafts for eligible MODX AWM2.

The server never opens MIDI. All validation uses the existing independent
candidate builder; a draft must differ in precisely the requested volumes,
both in checksummed legacy packets and in the converted native payload.
"""
from hashlib import sha256
from legacy_awm2_generic_trial import candidate, parts_for_sizes
from legacy_sync_probe import parse_dump, native_name

SOURCE_VOLUME = 0x24
NATIVE_VOLUME = 0x11


def _hash(data):
    return sha256(data).hexdigest()


def _source_address(part):
    return bytes((0x31, part, 0))


def _native_address(part):
    return bytes((0x10+part, 0, 2, 0))


def _inspect(original, forge):
    count = parts_for_sizes(len(original), len(forge))
    old = candidate(original, forge)
    source = parse_dump(original, 7)
    modern = parse_dump(old, 13)
    parts = []
    for i in range(count):
        row = source[_source_address(i)]
        vol = row[SOURCE_VOLUME]
        if modern[_native_address(i)][NATIVE_VOLUME-1:NATIVE_VOLUME+1] != bytes((0, vol)):
            raise ValueError("Part volume mapping differs from the original.")
        parts.append({"part": i+1, "name": native_name(row[:20]).rstrip(b"\0").decode("ascii"), "volume": vol})
    return {"title": native_name(source[bytes.fromhex("304000")][:20]).rstrip(b"\0").decode("ascii"),
            "source_sha256": _hash(original), "candidate_sha256": _hash(old),
            "parts": parts}, source, old


def inspect(original, forge):
    return _inspect(original, forge)[0]


def edit(original, forge, levels):
    meta, source, old = _inspect(original, forge)
    if len(levels) != len(meta["parts"]) or any(v > 127 for v in levels):
        raise ValueError("Provide one valid 0–127 volume for each Part.")
    # Preserve original frame sequence, header bytes and every unedited packet.
    replacements = {_source_address(i): v for i, v in enumerate(levels)}
    output = bytearray()
    start = 0
    while start < len(original):
        stop = original.index(0xf7, start)+1
        packet = bytearray(original[start:stop])
        a = bytes(packet[8:11])
        if a in replacements:
            new_volume = replacements[a]
            packet[11+SOURCE_VOLUME] = new_volume
            packet[-2] = -sum(packet[7:-2]) % 128
        output.extend(packet)
        start = stop
    draft = bytes(output)
    expected = dict(source)
    for a, volume in replacements.items():
        row = bytearray(expected[a])
        row[SOURCE_VOLUME] = volume
        expected[a] = bytes(row)
    if parse_dump(draft, 7) != expected or len(draft) != len(original):
        raise ValueError("Unexpected modification of source data.")
    return draft


def verify(original, forge, draft_forge, levels):
    meta, _, old = _inspect(original, forge)
    draft = edit(original, forge, levels)
    new = candidate(draft, draft_forge)
    old_rows, new_rows = parse_dump(old, 13), parse_dump(new, 13)
    expected = dict(old_rows)
    changes = []
    for i, vol in enumerate(levels):
        a = _native_address(i)
        row = bytearray(expected[a])
        if row[NATIVE_VOLUME] != vol:
            changes.append({"part": i+1, "from": row[NATIVE_VOLUME], "to": vol})
        row[NATIVE_VOLUME] = vol
        expected[a] = bytes(row)
    if list(old_rows) != list(new_rows) or expected != new_rows or len(new) != len(old):
        raise ValueError("Draft conversion changed fields other than requested Part volumes.")
    return {"source_sha256": meta["source_sha256"], "draft_sha256": _hash(draft),
            "candidate_sha256": _hash(new), "changes": changes, "packets": len(new_rows)}
