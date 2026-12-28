# FILE: synth_intelligence/inspect_performance.py
"""Inspect stored MONTAGE M fields in four observed native layouts, offline."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import stat

from legacy_m6_envelope import VERSION, VERSION_120
from legacy_sync_probe import native_name, parse_dump

# SHA-256 of ordered (four address bytes, two-byte big-endian payload size).
# These are structural profiles, never sound fingerprints or write permissions.
LAYOUTS = {
    17522: (1, "7ff4ce6661ebeed41af97e823546c81404629135dbd3012c56678d85d2fe3e60"),
    29171: (2, "c008fd101291b589338df4c1856cdbff9e5af6802450524e0f2b236bfe27971b"),
    79975: (8, "04694e5ec6d0c635a5bc28be1bade66cc6b6d54e3511fb0afa58fcfbe7199c13"),
    82025: (8, "46c1288f1aaeacceb05d63d3859c43151ab0180e1427100935b99576a4334c84"),
}
DATA_LIST = "https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf"


def _switch(value):
    if value not in (0, 1):
        raise ValueError("Unsupported switch value")
    return bool(value)


def _level(row, offset, minimum=0):
    value = 128 * row[offset] + row[offset + 1]
    if not minimum <= value <= 127:
        raise ValueError("Unsupported mix value")
    return value


def _channel(blocks, top):
    def row(zone):
        return blocks[bytes((top, 0, zone, 0))]

    title = row(0)
    if b"\0" in title.rstrip(b"\0 "):
        raise ValueError("Ambiguous title padding")
    name = native_name(title).rstrip(b"\0").decode("ascii")
    enabled = []
    for i in range(32):
        assignment = blocks[bytes((top, 5, i, 0))]
        if _switch(128 * assignment[0] + assignment[1]):
            enabled.append(i + 1)
    mix = row(2)
    if top == 6:
        return dict(name=name, volume=_level(mix, 6), pan_raw=_level(mix, 8, 1),
                    enabled_controller_rows=enabled)

    switches = row(1)
    slot = top - 16
    # Engine data family only. Do not infer oscillator activity or audible routing.
    families = [label for base, label in ((32, "AWM2"), (48, "FM-X"))
                if bytes((base + slot, 0, 0, 0)) in blocks]
    if len(families) != 1:
        raise ValueError("Missing or ambiguous engine family")
    return dict(part=slot + 1, name=name, engine_family=families[0],
                keyboard_control=_switch(switches[2]), mute=_switch(switches[3]),
                volume=_level(mix, 16), pan_raw=_level(mix, 18, 1),
                reverb_send=_level(mix, 20), variation_send=_level(mix, 22),
                dry_level=_level(mix, 24), enabled_controller_rows=enabled)


def inspect_capture(data):
    """Return only stored field observations. Reject the whole report on mismatch."""
    if type(data) is not bytes or len(data) not in LAYOUTS:
        raise ValueError("Unsupported native capture size or input type")
    slots, expected = LAYOUTS[len(data)]
    blocks = parse_dump(data, 13)
    inventory = sha256()
    for address, payload in blocks.items():
        inventory.update(address + len(payload).to_bytes(2, "big"))
    if inventory.hexdigest() != expected or blocks.get(VERSION) != VERSION_120:
        raise ValueError("Unsupported native layout or version")
    return dict(schema="performance-inspection/1", model="MONTAGE M",
                evidence=dict(kind="stored-fields", bulk_version="1.2.0",
                              ordered_layout_sha256=expected, packets=len(blocks),
                              source=DATA_LIST),
                common=_channel(blocks, 6),
                parts=[_channel(blocks, 16 + p) for p in range(slots)],
                unknown=["device_firmware", "controller_intent", "effective_routing",
                         "audibility", "uninspected_payload_validity"],
                sync_authorized=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    path = parser.parse_args().capture
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size not in LAYOUTS:
            raise ValueError
        with path.open("rb") as stream:
            data = stream.read(info.st_size + 1)
        if len(data) != info.st_size:
            raise ValueError
        result = inspect_capture(data)
    except (OSError, ValueError):
        print(json.dumps(dict(error="Unreadable, unsupported or malformed native capture")))
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
