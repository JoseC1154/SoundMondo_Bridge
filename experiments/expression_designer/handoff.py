# FILE: experiments/expression_designer/handoff.py
"""Local M6 pressure review. No device, sound export or assignment path."""
import argparse
import hashlib
import json
import os
import re
import stat
import sys

from experiments.expression_audit import conflicts as ee
from synth_intelligence.inspect_performance import LAYOUTS
from . import pressure as dx

VERSION = "pressure-handoff/1"
LIMIT = 32768
SHAPES = dict(direction=("increase", "decrease"), curve=("linear", "early", "late"),
              depth=("subtle", "moderate", "strong"))
RESERVE = ("targets", "part_slots", "common_slots", "key_slots", "part_knobs", "common_knobs")


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def start(snapshot, instrument, part):
    ee.require(type(instrument) is str and re.fullmatch("[A-Za-z0-9_-]{1,32}", instrument),
               "use a short instrument alias")
    return dict(schema=VERSION, model="MONTAGE M6", instrument=instrument,
                inventory=ee.inventory(snapshot, part), preserve={k: [] for k in RESERVE}, routes=[])


def shape(value):
    dx.fields(value, "direction curve depth")
    for field, choices in SHAPES.items():
        ee.require(value[field] in choices, "unknown gesture shape")
    return value


def report(snapshot, instrument, part, raw):
    req = ee.decode(raw)
    current = start(snapshot, instrument, part)
    dx.fields(req, " ".join(current))
    for key in ("schema", "model", "instrument", "inventory"):
        ee.require(encode(req[key]) == encode(current[key]), "profile or inventory changed")
    inv = current["inventory"]
    engine = inv["engine"]
    routes = req["routes"]
    ee.require(type(routes) is list and 1 <= len(routes) <= 8, "expected one to eight choices")
    matrix = dx.matrix()
    if any(type(r) is dict and r.get("source") == "external_poly" and
           type(r.get("target")) is str and r["target"] in dx.PART for r in routes):
        # A PAT-only unavailable request cannot go through EE's route validator.
        keep = req["preserve"]
        dx.fields(keep, " ".join(RESERVE))
        allowed = dx.PART | dx.ENGINES[engine]
        for field, maximum in zip(RESERVE, (len(allowed), 32, 32, 4, 8, 8)):
            items = keep[field]
            ee.require(type(items) is list and len(items) <= maximum, "invalid reservation")
            for item in items:
                if field == "targets":
                    ee.require(type(item) is str and item in allowed, "invalid target")
                else:
                    ee.bounded(item, maximum)
            ee.require(len(set(items)) == len(items), "duplicate reservation")
    seen, results = set(), []
    for r in routes:
        dx.fields(r, "source target slot suggestion override")
        source, target, slot = r["source"], r["target"], r["slot"]
        ee.require(type(source) is str and source in dx.SOURCES, "unsupported pressure source")
        table = dx.SOURCES[source]
        ee.bounded(slot, dx.LIMITS[table])
        spec = next((d for d in matrix["destinations"] if d["engine"] == engine
                     and d["target"] == target and d["table"] == table), None)
        ee.require(spec is not None, "destination outside inspected engine")
        ee.require((table, slot) not in seen and target not in seen, "duplicate position or target")
        seen.update(((table, slot), target))
        effective = shape(r["suggestion"])
        if r["override"] is not None:
            effective = shape(r["override"])
        ordinary = table == "ordinary"
        # EE can only audit documented proposals. For a null PAT destination,
        # audit preservation separately and retain an explicit unavailable row.
        intent = dict(sha256=inv["sha256"], part=part, engine=engine, preserve=req["preserve"],
                      routes=[dict(source=source, table=table, target=target, slot=slot, id=spec["id"])])
        if spec["id"] is None:
            # No substitute route.
            conflicts = []
            for field, value in (("key_slots", slot), ("targets", target)):
                if value in req["preserve"][field]:
                    conflicts.append(dict(field=field, value=value, reasons=["declared_preserve"]))
        else:
            audit = ee.audit(snapshot, encode(dict(schema=ee.SCHEMA, inventory=inv, intent=intent)))
            conflicts = audit["conflicts"]
        occupancy = "enabled" if ordinary and slot in inv["part_enabled"] else "unknown"
        status = ("unavailable" if spec["id"] is None else
                  "blocked_conflict" if conflicts else "blocked_incomplete")
        mode = "CAT" if ordinary else "PAT"
        label = {"external_channel": "external channel", "external_poly": "external per note",
                 "m6_channel": "M6 channel"}[source]
        summary = (f"Part {part} ({engine}) · {label} {mode} · "
                   f"{'row' if ordinary else 'key set'} {slot} · {effective['direction']} "
                   f"{target.replace('_', ' ')} ({effective['depth']}, {effective['curve']}) · "
                   f"{'manual' if r['override'] is not None else 'suggested'} · "
                   f"{status.replace('_', ' ')}")
        if occupancy == "enabled":
            summary += " · existing Part assignment enabled"
        if any("declared_preserve" in c["reasons"] for c in conflicts):
            summary += " · reserved by player"
        if spec["id"] is None:
            summary += " · no direct per-note destination listed"
        results.append(dict(**spec, part=part, source=source, slot=slot, mode=mode,
                            occupancy=occupancy, effective=effective, conflicts=conflicts,
                            status=status, summary=summary))
    body = dict(request=req, review=results, matrix=matrix["schema"], revision=matrix["revision"],
                reference=matrix["source"], scope="Planning only. No assignment or response verified.",
                physical_identity="unknown", key_inventory="unknown", response="untested",
                assignment_proven=False, midi_authorized=False, write_authorized=False, sync_authorized=False,
                gain_authorized=False, receipt=None)
    return encode(dict(schema=VERSION, body=body, sha256=hashlib.sha256(encode(body)).hexdigest()))


def review(snapshot, instrument, part, raw, packet):
    ee.require(type(packet) is bytes and len(packet) <= LIMIT, "invalid report size")
    expected = report(snapshot, instrument, part, raw)
    ee.require(packet in (expected, expected+b"\n"), "changed or stale report")
    body = json.loads(expected)["body"]
    return "\n".join([f"MONTAGE M6 · {instrument} (declared) · {body['scope']}", *(r["summary"] for r in body["review"]),
                      "Check inherited targets, key sets, Scenes and receive switches. No slot proven free."])


def read(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(fd)
        ee.require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= limit, "invalid input file")
        data = f.read(limit+1)
        ee.require(len(data) == info.st_size, "file length changed")
        return data


def main():
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("mode", choices=["start", "pack", "review"])
    p.add_argument("snapshot")
    p.add_argument("instrument")
    p.add_argument("part", type=int)
    p.add_argument("--packet")
    a = p.parse_args()
    try:
        ee.require((a.mode == "review") == (a.packet is not None), "review requires --packet")
        args = (read(a.snapshot, max(LAYOUTS)), a.instrument, a.part)
        if a.mode == "start":
            print(encode(start(*args)).decode())
        else:
            raw = sys.stdin.buffer.read(ee.LIMIT+1)
            print(report(*args, raw).decode() if a.mode == "pack" else
                  review(*args, raw, read(a.packet, LIMIT)))
    except (ValueError, OSError, RecursionError, OverflowError):
        p.error("Invalid, incompatible or stale inputs. Check the snapshot, instrument, Part and choices.")


if __name__ == "__main__":
    main()
