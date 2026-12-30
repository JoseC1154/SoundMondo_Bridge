# FILE: experiments/native_part/readbacks.py
"""Compare two independently pinned native reads. No MIDI, conversion or output file."""
import argparse
from hashlib import sha256
import json
import os
import stat

from legacy_m6_envelope import VERSION, VERSION_120, awm2_schema
from legacy_sync_probe import parse_dump
from synth_intelligence.controller_preflight import REVISIONS
from synth_intelligence.inspect_performance import LAYOUTS
from .audit import DONOR, PROFILES

LIMIT = 1_000_000
CASES = ("inventory", "velvet", "dusk")


def _inventory(rows):
    return sha256(b"".join(k + len(rows[k]).to_bytes(2, "big") for k in rows)).hexdigest()


def _schema(case, rows):
    # Bridge commonLayout requires the shared subset. Two observed optional
    # Common rows vary. Keep differences visible even for optional rows.
    slots = 2 if case == "dusk" else 1
    sizes = dict(awm2_schema(slots))
    required = {k for k in sizes if k[0] < 32} - {bytes.fromhex(x) for x in ("06000900", "06090000")}
    if case != "inventory":
        top = 48 + slots - 1
        fm = {bytes((top, 0, i, 0)): n for i, n in enumerate((82, 70))}
        for row, length in ((1, 39), (2, 76)):
            fm.update({bytes((top, row, op, 0)): length for op in range(8)})
        sizes = {k: n for k, n in sizes.items() if k[0] < 32 or (case == "dusk" and k[0] == 32)}
        sizes.update(fm)
        required.update(fm)
        if case == "dusk":
            required.update(k for k in sizes if k[0] == 32)
            # Data List p.219. Require five rows per additional Element.
            indices = [k[2] for k in rows if k[0] == 32 and k[1] < 5 and k[3] == 0]
            for index in range(8, max(indices, default=7)+1):
                for row in range(5):
                    key = bytes((32, row, index, 0))
                    sizes[key] = sizes[bytes((32, row, 0, 0))]
                    required.add(key)
    return sizes, required


def _capture(data, pin, case):
    if type(data) is not bytes or not 0 < len(data) <= LIMIT or data.count(b"\xf7") > 4096:
        raise ValueError("Capture outside inspection bounds")
    identity = sha256(data).hexdigest()
    if identity != pin:
        raise ValueError("Capture SHA-256 differs from recorded identity")
    rows = parse_dump(data, 13)
    if len(rows) <= 2:
        raise ValueError("No Performance data")
    if any(not rows[k] for k in list(rows)[1:-1]):
        raise ValueError("Empty interior packet")
    sizes, required = _schema(case, rows)
    ordered = _inventory(rows)
    profile = LAYOUTS.get(len(data))
    known = REVISIONS.get(identity)
    if identity == DONOR:
        known = "CFX + FM EP"
    if identity in PROFILES and PROFILES[identity] != (len(data), len(rows), ordered):
        raise ValueError("Pinned source inventory mismatch")
    info = dict(sha256=identity, bytes=len(data), packets=len(rows), ordered_inventory=ordered,
                keyed_inventory=_inventory(dict(sorted(rows.items()))),
                known_native=known, observed_layout=bool(profile and ordered == profile[1]),
                version_120=rows.get(VERSION) == VERSION_120,
                missing_required=sorted(k.hex() for k in required - rows.keys()),
                unknown_blocks=sorted(k.hex() for k in rows.keys() - sizes.keys()),
                wrong_sizes={k.hex(): [sizes[k], len(rows[k])] for k in sorted(rows.keys() & sizes.keys())
                             if len(rows[k]) != sizes[k]})
    if case == "inventory":
        info["scope"] = "Shared Common and first Part plus eight-Element AWM2 comparison subset only"
    return rows, info


def _observe(rows, info, case):
    if case == "inventory" or not info["version_120"] or info["missing_required"] or info["wrong_sizes"]:
        return None
    if info["unknown_blocks"]:
        return None

    def word(address, offset):
        row = rows[bytes.fromhex(address)]
        return row[offset] * 128 + row[offset+1]

    engine = "30" if case == "velvet" else "31"
    algorithm = word(engine+"000000", 60) + 1
    op = word(engine+("020600" if case == "velvet" else "020000"), 48)
    send = word("10000200", 20)
    if algorithm > 88 or op > 99 or send > 127:
        return None
    if case == "velvet":
        return dict(part1_algorithm=algorithm, op7_level=op, part1_reverb_send=send)
    volume, variation = word("10000200", 16), word("10000200", 22)
    if max(volume, variation) > 127:
        return None
    routes = []
    for slot in range(32):
        key = f"1005{slot:02x}00"
        switch, source, dest = (word(key, i) for i in (0, 2, 4))
        if switch > 1 or (switch and (source > 39 or not 1 <= dest <= 413)):
            return None
        if switch:
            ratio = word(key, 16)
            if ratio > 255:
                return None
            routes.append(dict(row=slot+1, source=source, destination=dest, depth=ratio-128))
    switches = [list(rows[bytes((top, 0, 1, 0))][2:4]) for top in (16, 17)]
    if any(v > 1 for pair in switches for v in pair):
        return None
    return dict(keyboard_and_mute=switches, part2_algorithm=algorithm, op1_level=op, part1_volume=volume,
                part1_reverb_send=send, part1_variation_send=variation, part1_enabled=routes,
                assign1_volume=any((r["source"], r["destination"]) == (8, 55) for r in routes),
                assign2_variation=any((r["source"], r["destination"]) == (9, 51) for r in routes))


def compare(original, draft, *, original_sha256, draft_sha256, case="inventory"):
    if case not in CASES:
        raise ValueError("Unknown comparison")
    a, left = _capture(original, original_sha256, case)
    b, right = _capture(draft, draft_sha256, case)
    changed = {}
    for k in sorted(a.keys() & b.keys()):
        if a[k] == b[k]:
            continue
        offsets = [i for i, (x, y) in enumerate(zip(a[k], b[k])) if x != y]
        changed[k.hex()] = dict(lengths=[len(a[k]), len(b[k])], differing_shared_bytes=len(offsets),
                                first_offsets=offsets[:16])
    x, y = _observe(a, left, case), _observe(b, right, case)
    checks = {}
    if x and y and case == "velvet":
        checks = dict(algorithm_13=x["part1_algorithm"] == y["part1_algorithm"] == 13,
                      op7=(x["op7_level"], y["op7_level"]) == (80, 72),
                      reverb_send=(x["part1_reverb_send"], y["part1_reverb_send"]) == (12, 21))
    elif x and y and case == "dusk":
        checks = dict(algorithm_67=x["part2_algorithm"] == y["part2_algorithm"] == 67,
                      retained_warm_op1=x["op1_level"] == y["op1_level"] == 64,
                      pad_mix=(y["part1_volume"], y["part1_reverb_send"], y["part1_variation_send"]) == (36, 54, 0),
                      assign1_volume_plus12=any((r["source"], r["destination"], r["depth"]) == (8, 55, 12)
                                                for r in y["part1_enabled"]),
                      assign2_variation_absent=not y["assign2_variation"])
    outside = None
    if case == "velvet":
        expected = {"30020600": 49, "10000200": 21}
        outside = [key for key, diff in changed.items()
                   if key not in expected or diff["lengths"][0] != diff["lengths"][1]
                   or diff["first_offsets"] != [expected[key]]]
    return dict(schema="native-pair/1", outside_velvet_fields=outside, case=case, original=left, draft=right,
                identical_bytes=original == draft, identical_keyed_payloads=a == b,
                same_order=list(a) == list(b), missing=sorted(k.hex() for k in a.keys()-b.keys()),
                extra=sorted(k.hex() for k in b.keys()-a.keys()), changed=changed,
                original_fields=x, draft_fields=y, partial_checks=checks,
                unverified=["capture provenance", "inventory completeness", "other payload semantics",
                            "effect type", "pad identity", "Common links and Super Knob behavior", "sound"],
                hardware_qualified=False, export_authorized=False)


def _read(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or not 0 < st.st_size <= LIMIT:
            raise ValueError("Expected bounded regular file")
        data = f.read(LIMIT+1)
        if len(data) != st.st_size:
            raise ValueError("Size changed")
        return data


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("original")
    parser.add_argument("draft")
    parser.add_argument("--original-sha256", required=True)
    parser.add_argument("--draft-sha256", required=True)
    parser.add_argument("--case", choices=CASES, default="inventory")
    args = parser.parse_args()
    try:
        report = compare(_read(args.original), _read(args.draft), original_sha256=args.original_sha256,
                         draft_sha256=args.draft_sha256, case=args.case)
    except (ValueError, OSError) as exc:
        parser.error(str(exc) if isinstance(exc, ValueError) else "Cannot read capture")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
