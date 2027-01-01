# FILE: synth_intelligence/editor_snapshot.py
"""Read-only Editor extension for three exact native sources, separate from EE."""
from hashlib import sha256

from legacy_m6_envelope import VERSION, VERSION_120, awm2_schema
from legacy_sync_probe import parse_dump
from .inspect_performance import DATA_LIST, LAYOUTS, _channel, _level, inspect_capture

# README, native Designer and native_part/READBACKS.md. The full digest fixes
# ordering and every opaque byte. Size alone never selects an engine or title.
PINS = {
    "4fed25b9643a690a49b51a1e22e57a2f6a35a6a8d22c209f8cb60f23089d6a9a": "factory",
    "c3b4a81dc1d275df2e27409762a496b6fc9ee1f3e977519abcae5dc9ecebff12": "relay",
    "5547e454c3ae686d1de0c7ff65cf5ea8669cb024d08cad7a5d38b4755b2741f4": "dusk",
}
EDITOR_SIZES = frozenset(LAYOUTS) | {15942, 25541}


def _inventory(slot):
    # Same Common, 98 shared rows per Part and optional AWM2 as the
    # readback comparison. Here both Common rows are mandatory.
    sizes = {addr: n for addr, n in awm2_schema(slot)
             if addr[0] < 32 or (slot == 2 and addr[0] == 32)}
    for row, lengths in enumerate(([82, 70], [39] * 8, [76] * 8)):
        for index, size in enumerate(lengths):
            sizes[bytes((47 + slot, row, index, 0))] = size
    return sizes


def inspect_editor(data):
    if type(data) is not bytes or len(data) not in EDITOR_SIZES:
        raise ValueError("Unsupported Editor snapshot")
    if len(data) in LAYOUTS:
        return inspect_capture(data)
    identity = sha256(data).hexdigest()
    profile = PINS.get(identity)
    if not profile:
        raise ValueError("Unknown Editor source")
    dusk = profile == "dusk"
    slot = 2 if dusk else 1
    blocks = parse_dump(data, 13)
    if (blocks.get(VERSION) != VERSION_120 or
            {k: len(v) for k, v in blocks.items()} != _inventory(slot)):
        raise ValueError("Unrecognized engine inventory or version")
    common = _channel(blocks, 6)
    parts = [_channel(blocks, 16 + i) for i in range(slot)]
    # Data List H0, FM-X algorithm and selected Operator Level words.
    op = 1 if dusk else 7
    algorithm = 1 + _level(blocks[bytes((47 + slot, 0, 0, 0))], 60)
    level = _level(blocks[bytes((47 + slot, 2, op - 1, 0))], 48)
    pad = parts[0]
    expected = {"factory": (13, 80, 12), "relay": (13, 72, 21), "dusk": (67, 64, 54)}
    if (common["name"] != ("Dusk Glass EP" if dusk else "Classic 80's DX7 EP") or
            (algorithm, level, pad["reverb_send"]) != expected[profile] or
            (dusk and (pad["volume"] != 36 or pad["variation_send"] != 0 or
                       any(p["mute"] or not p["keyboard_control"] for p in parts)))):
        raise ValueError("Contradictory stored fields")
    parts[-1]["fm"] = dict(algorithm=algorithm, operator=op, level=level)
    ordered = sha256(b"".join(k + len(v).to_bytes(2, "big") for k, v in blocks.items()))
    return dict(schema="performance-inspection/1", model="MONTAGE M", common=common, parts=parts,
                evidence=dict(kind="stored-fields", bulk_version="1.2.0", source=DATA_LIST,
                              profile=profile, source_sha256=identity, packets=len(blocks),
                              ordered_layout_sha256=ordered.hexdigest()),
                unknown=["device_firmware", "controller_intent", "effective_routing",
                         "audibility", "uninspected_payload_validity"], sync_authorized=False)
