# FILE: synth_intelligence/soft_attack.py
"""Offline single-Part MODX AWM2 recipe. Never emits native data or authorizes Sync."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import stat

from legacy_awm2_compatibility import source_schema
from legacy_awm2_generic_trial import candidate, SIZES
from legacy_awm2_third_audit import audit_assignments
from legacy_m6_awm2 import amplitude
from legacy_sync_probe import parse_dump

BRIEF = "soften the keyboard attack"
ATTACK = 0x2D
STEP = 4


def digest(data):
    return sha256(data).hexdigest()


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _conversion(source, forge, glide):
    _check(type(forge) is bytes and len(forge) == SIZES[1], "Expected single-Part Forge record")
    # Existing independent compatibility gate. Its native result stays in memory.
    native = parse_dump(candidate(source, forge), 13)
    _check(native[bytes.fromhex("06000100")][0] == glide and
           not native[bytes.fromhex("10000100")][10], "Converted glide mismatch")
    return native


def _routes(rows, native):
    counts = audit_assignments(rows, native, (0,))
    routes = []
    for scope, first, second in (("part", "380000", "381000"), ("common", "305100", "305200")):
        table = rows[bytes.fromhex(first)] + rows[bytes.fromhex(second)]
        for i in range(16):
            row = table[9*i:9*i+9]
            destination = row[1]*128 + row[2]
            if destination:
                routes.append(dict(scope=scope, slot=i+1, source_id=row[0],
                                   destination=destination, ratio_raw=row[8],
                                   curve=row[4], polarity=row[7]))
    return counts, routes


def _draft(source, forge, authorized_sha256, brief, *, reviewed_controls=False,
           common_portamento_off=False):
    _check(type(reviewed_controls) is bool and type(common_portamento_off) is bool,
           "Explicit boolean options required")
    _check(type(source) is bytes and len(source) == SIZES[0], "Expected single-Part MODX source")
    _check(type(authorized_sha256) is str and authorized_sha256 == digest(source),
           "Explicit authorized source digest required")
    _check(type(brief) is str and brief.strip().lower() == BRIEF, "Unsupported description")
    rows = parse_dump(source, 7)
    source_schema(rows, (0,))
    common, part = rows[bytes.fromhex("304000")], rows[bytes.fromhex("310000")]
    glide = common[0x3A]
    _check(glide == int(common_portamento_off), "Common glide requires explicit off option only when on")
    _check(part[22:25] == bytes((1, 1, 0)) and not part[49] and not part[0x3F],
           "Require enabled, unmuted keyboard Part, Main L&R and Part glide off")
    _check(common[56] and part[36] and part[28:32] == bytes((1, 127, 0, 127)),
           "Require nonzero master and Part levels and full Part velocity and note ranges")
    native = _conversion(source, forge, glide)
    counts, routes = _routes(rows, native)
    _check(not any(r["scope"] == "part" and r["destination"] == 74 for r in routes),
           "Direct Element AEG Attack Time assignment conflicts with recipe")
    _check(not routes or reviewed_controls, "Review inherited controller effects first")
    changes, elements, warnings = [], [], []
    if glide:
        changes.append(dict(field="Common Portamento Switch", address="304000", payload_offset=0x3A,
                            old=1, new=0, native_address="06000100", native_offset=0,
                            intent="Disable Common glide explicitly for normal keyboard playing"))
    for i in range(8):
        key = bytes((0x41, 16*i, 0))
        element = rows[key]
        if not element[0]:
            continue
        before = element[ATTACK]
        _check(element[:2] == bytes((1, 0)) and not any(element[18:20])
               and element[0x32] < element[0x33] and before <= 24,
               "Require immediate, rising, short preset-wave attacks")
        _check(element[13] <= element[14] and 1 <= element[15] <= element[16],
               "Invalid Element keyboard or velocity range")
        mask = element[27]*16384 + element[28]*128 + element[29]
        enabled = [r for r in routes if r["scope"] == "part" and mask & (1 << (r["slot"]-1))]
        level_slots = [r["slot"] for r in enabled if r["destination"] == 59 and r["ratio_raw"] != 64]
        _check(element[40] or level_slots, "Quiet Element needs reviewed non-neutral Level routing")
        if not element[40]:
            warnings.append(f"Element {i+1} starts at zero level. Confirm response to Part slots {level_slots}.")
        target = bytes((0x20, 2, i, 0))
        _check(native[target][8:10] == amplitude(element)[8:10] == bytes([0, before]),
               "AEG translation mismatch")
        elements.append(dict(element=i+1, level=element[40], notes=list(element[13:15]),
                             velocities=list(element[15:17]), level_slots=level_slots,
                             initial=element[50], attack_level=element[51],
                             release_time=element[49]))
        changes.append(dict(field="AEG Attack Time", element=i+1, address=key.hex(),
                            payload_offset=ATTACK, old=before, new=before+STEP,
                            native_address=target.hex(), native_offset=9))
    _check(any(e["level"] for e in elements), "Require an enabled Element with nonzero level")

    # One payload edit per changed packet. Positions follow parsed wire order.
    expected = dict(rows)
    out = bytearray(source)
    offset = 0
    edits = {bytes.fromhex(c["address"]): c for c in changes}
    for address, payload in rows.items():
        if address in edits:
            change = edits[address]
            pos = offset + 11 + change["payload_offset"]
            checksum = offset + 11 + len(payload)
            _check(out[pos] == change["old"], "Source byte mismatch")
            out[pos] = change["new"]
            out[checksum] = -sum(out[offset+7:checksum]) % 128
            expected[address] = bytes(out[offset+11:checksum])
            target = bytes.fromhex(change["native_address"])
            row = bytearray(native[target])
            row[change["native_offset"]] = change["new"]
            native[target] = bytes(row)
        offset += len(payload) + 13
    draft = bytes(out)
    _check(list(parse_dump(draft, 7).items()) == list(expected.items()), "Unexpected source diff")
    diff = [dict(offset=i, old=a, new=b) for i, (a,b) in enumerate(zip(source, draft)) if a != b]
    _check(len(diff) == 2*len(changes), "Unexpected changed byte count")
    report = dict(schema="soft-attack/2", brief=BRIEF, format="MODX AWM2 source",
                  source_sha256=digest(source), draft_sha256=digest(draft), forge_sha256=digest(forge),
                  conversion_provenance="caller-supplied Forge v1.74 record, compatibility checked",
                  intent="Round the initial edge while retaining the original gain and velocity response",
                  gain_changes=[], warnings=warnings, packets=len(rows),
                  authorization="caller-declared", part=1, elements=elements, changes=changes,
                  byte_diff=diff, master=common[56], part_volume=part[36],
                  notes=list(part[30:32]), velocities=list(part[28:30]), portamento=False,
                  controllers=dict(assignment_counts=counts, direct_attack=False, routes=routes, programmed_changes=[],
                                   review="caller-declared" if reviewed_controls else "no enabled rows",
                                   suggested="Check attack modulation, quiet layers, rest positions, pedals, ribbon, switches and labels before audition."),
                  draft_conversion="pending", sync_authorized=False,
                  unverified=["controller behavior", "loudness", "attack timing in ms", "hardware recall"])
    return draft, report, native


def design(source, forge, authorized_sha256, brief, **options):
    """Return an immutable legacy draft and reversible byte manifest."""
    return _draft(source, forge, authorized_sha256, brief, **options)[:2]


def verify(source, forge, authorized_sha256, brief, draft, draft_forge, **options):
    expected, report, native = _draft(source, forge, authorized_sha256, brief, **options)
    _check(type(draft) is bytes and draft == expected, "Wrong draft")
    _check(draft_forge != forge, "A fresh draft conversion is required")
    converted = _conversion(draft, draft_forge, 0)
    _check(list(native.items()) == list(converted.items()), "Unexpected native conversion diff")
    return dict(report, draft_conversion="ordered native payloads checked",
                draft_forge_sha256=digest(draft_forge))


def _read(path, size):
    info = path.lstat()
    _check(stat.S_ISREG(info.st_mode) and info.st_size == size, "Unexpected input file")
    with path.open("rb") as stream:
        data = stream.read(size+1)
    _check(len(data) == size, "Input changed size")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("source", type=Path)
    parser.add_argument("forge", type=Path)
    parser.add_argument("--authorized-sha256", required=True)
    parser.add_argument("--brief", required=True)
    parser.add_argument("--reviewed-controls", action="store_true",
                        help="Declare all inherited control effects intentional, including quiet layers")
    parser.add_argument("--common-portamento-off", action="store_true",
                        help="Explicitly disable an enabled Common Portamento switch")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--new-directory", type=Path)
    mode.add_argument("--verify", nargs=2, type=Path, metavar=("DRAFT", "DRAFT_FORGE"))
    args = parser.parse_args()
    try:
        inputs = (_read(args.source, SIZES[0]), _read(args.forge, SIZES[1]),
                  args.authorized_sha256, args.brief)
        options = dict(reviewed_controls=args.reviewed_controls,
                       common_portamento_off=args.common_portamento_off)
        if args.verify:
            report = verify(*inputs, _read(args.verify[0], SIZES[0]), _read(args.verify[1], SIZES[1]), **options)
        else:
            draft, report = design(*inputs, **options)
            args.new_directory.mkdir(mode=0o700)
            with (args.new_directory / "manifest.json").open("x", encoding="utf8") as stream:
                json.dump(report, stream, indent=2)
            with (args.new_directory / "soft-attack-draft.syx").open("xb") as stream:
                stream.write(draft)
    except (OSError, ValueError, KeyError, IndexError, OverflowError):
        parser.error("Check authorized source, eligibility, conversion records and unused output directory.")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
