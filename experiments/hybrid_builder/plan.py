# FILE: experiments/hybrid_builder/plan.py
"""FN. Bounded hybrid design sketches, with no sound or device access."""
import argparse
from hashlib import sha256
import json
import re
import sys
from itertools import combinations, product

from experiments.expression_designer import pressure as dx
from experiments.sample_kitchen import resources as eb

SCHEMA = "hybrid-sketch/1"
# Source, engine and cost assumptions are separate from playable Part evidence.
RELAY = "c3b4a81dc1d275df2e27409762a496b6fc9ee1f3e977519abcae5dc9ecebff12"
# pool, provenance, hypothetical simultaneous voice cost, pressure target
SOURCES = {
    "grand piano": ("preset_awm2", "factory_pending", 4, "element_cutoff"),
    "fm keys": ("fm_x", "factory_pending", 1, "operator_output"),
    "velvet relay": ("fm_x", "reviewed_native_reference", 1, "operator_output"),
    "my sample": ("user_awm2", "original_pending", 1, "element_level"),
    "air pad": ("an_x", "design_only", 1, "filter_cutoff"),
    "library strings": ("user_awm2", "library_pending", 2, "element_level"),
    "soft strings": ("preset_awm2", "factory_pending", 2, "element_level"),
    "bass": ("preset_awm2", "independent_reserved", 1, None),
}
ENGINES = {"preset_awm2":"AWM2", "user_awm2":"AWM2", "fm_x":"FM-X", "an_x":"AN-X"}
EXAMPLES = {
    "worship": "Layer grand piano with velvet relay on firm strikes with my sample with air pad and reserve muted bass",
    "ambient": "Layer my sample on soft strikes with fm keys on firm strikes with air pad with library strings",
}
require = eb.require


def brief(text):
    require(type(text) is str and len(text) <= 256 and text.isascii(), "Use a short English brief")
    line = " ".join(text.lower().split())
    suffix = " and reserve muted bass"
    bass = line.endswith(suffix)
    line = line.removesuffix(suffix)
    require(line.startswith("layer "), "Begin with Layer")
    layers = []
    for i, phrase in enumerate(line[6:].split(" with "), 1):
        band = [1, 127]
        for ending, zone in ((" on soft strikes", [1, 79]), (" on firm strikes", [80, 127])):
            if phrase.endswith(ending):
                phrase, band = phrase.removesuffix(ending), zone
                break
        require(phrase in SOURCES and phrase != "bass", "Unknown layer or constraint. See examples.")
        layers.append(layer(i, phrase, band))
    if bass:
        layers.append(layer(8, "bass", [1, 127]))
    request = dict(schema=SCHEMA, sounding=dict(held=6, sustained=3, releasing=2), parts=layers)
    review(request)
    return request


def layer(slot, source, band):
    _, _, cost, target = SOURCES[source]
    return dict(slot=slot, name=source.title(), source=source, permission_for=None,
                notes=[21, 108], velocities=band, cost=cost, muted=source == "bass",
                keyboard_control=source != "bass",
                pressure=dict(source="m6_channel", target=target) if target else None)


def suggestion(engine, request):
    if request is None:
        return dict(status="none")
    eb.fields(request, "source target")
    source, target = request["source"], request["target"]
    require(type(source) is str and source in (*dx.SOURCES, "m6_poly") and
            type(target) is str and target in dx.PART | dx.ENGINES[engine], "unknown pressure request")
    table = dx.SOURCES.get(source)
    row = next((r for r in dx.matrix()["destinations"] if r["engine"] == engine and
                r["target"] == target and r["table"] == table), None)
    if not row or row["evidence"] != "documented":
        return dict(status="unavailable")
    # DX requires a position to check vocabulary. No slot is allocated here.
    dx.check(json.dumps(dict(schema=dx.VERSION, engine=engine, routes=[
        dict(source=source, target=target, slot=1, table=table, id=row["id"])])).encode())
    return dict(status="documented_only", table=table, page=row["page"], assignment="unverified")


def overlap(a, b):
    return all(max(a[k][0], b[k][0]) <= min(a[k][1], b[k][1]) for k in ("notes", "velocities"))


def demand(layers, count):
    # Maximum cost occurs at some pair of lower endpoints. Compute the shared
    # ESP pool at each point, before maxima, even for alternate velocity zones.
    hw = dict.fromkeys(eb.HARDWARE, 0)
    esp = dict.fromkeys(eb.ESP, 0)
    for n, v in product({p["notes"][0] for p in layers}, {p["velocities"][0] for p in layers}):
        costs = dict.fromkeys(hw, 0)
        for p in layers:
            if p["notes"][0] <= n <= p["notes"][1] and p["velocities"][0] <= v <= p["velocities"][1]:
                costs[p["pool"]] += p["cost"]*count
        for key, cost in costs.items():
            hw[key] = max(hw[key], cost)
        for key in esp:
            value = costs["preset_awm2"] + costs["user_awm2"] if key == "awm2" else costs[key]
            esp[key] = max(esp[key], value)
    return dict(montage_m_3_00=eb.pool(hw, eb.HARDWARE), esp_3_0_1=eb.pool(esp, eb.ESP))


def review(req):
    eb.fields(req, "schema sounding parts")
    require(req["schema"] == SCHEMA, "unknown plan version")
    eb.fields(req["sounding"], "held sustained releasing")
    count = sum(eb.integer(v, 0, 512) for v in req["sounding"].values())
    require(count > 0, "specify sounding notes")
    parts = req["parts"]
    require(type(parts) is list and 2 <= len(parts) <= 8, "expected 2 to 8 Parts")
    slots, names, rows, warnings = set(), set(), [], []
    memory = 0
    for item in parts:
        eb.fields(item, "slot name source permission_for notes velocities cost muted keyboard_control pressure")
        slot = eb.integer(item["slot"], 1, 8)
        name, src = item["name"], item["source"]
        require(type(name) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 -]{0,23}", name)
                and name == " ".join(name.split()), "invalid Part name")
        require(slot not in slots and name.lower() not in names, "duplicate slot or name")
        slots.add(slot)
        names.add(name.lower())
        require(type(src) is str and src in SOURCES, "unknown source")
        require(item["permission_for"] in (None, src), "permission must name the requested source")
        bass = slot == 8
        require((src == "bass") == bass and item["muted"] is bass and
                item["keyboard_control"] is (not bass) and (not bass or item["pressure"] is None),
                "reserve Part 8 for independent muted bass only")
        for field in ("notes", "velocities"):
            zone = item[field]
            require(type(zone) is list and len(zone) == 2 and
                    eb.integer(zone[0], int(field == "velocities"), 127) <= eb.integer(zone[1], 0, 127), "invalid range")
        pool, provenance, _, _ = SOURCES[src]
        engine = ENGINES[pool]
        expression = suggestion(engine, item["pressure"])
        eb.integer(item["cost"], 1, 128)
        row = dict(item, pool=pool, engine=engine, dependency=provenance,
                   expression=expression, source_verified=False, playable=False)
        if not item["permission_for"]:
            warnings.append(f"Part {slot} needs permission for {src}.")
        if src == "my sample":
            profile = eb.template("15x3")
            lo, hi = profile["key_span"]
            require(lo <= item["notes"][0] <= item["notes"][1] <= hi, "outside assumed sample map")
            row["pcm_bytes"] = eb.estimate(profile)["original_pcm_bytes"]
            memory += row["pcm_bytes"]
            warnings.append(f"Part {slot} needs original takes and a verified Waveform map.")
        if src == "library strings":
            warnings.append(f"Part {slot} depends on an unidentified Library and unknown sample memory.")
        if src == "velvet relay":
            row["reference_sha256"] = RELAY
            warnings.append(f"Part {slot} references a reviewed whole Performance. Part reuse is unverified.")
        if expression["status"] == "unavailable":
            warnings.append(f"Part {slot} cannot use that pressure source or destination in this matrix.")
        rows.append(row)
    active = [p for p in rows if not p["muted"]]
    require(len(active) >= 2, "need two active layers")
    collisions = [[a["slot"], b["slot"]] for a, b in combinations(active, 2) if overlap(a,b)]
    if collisions:
        warnings.append("Overlapping Parts may mask each other. Check headroom and shared controllers.")
    channel_slots = [str(p["slot"]) for p in active if p["pressure"] and
                     p["expression"].get("table") == "ordinary"]
    if len(channel_slots) > 1:
        warnings.append("Channel pressure could move Parts " + ", ".join(channel_slots) +
                        " together. Choose which should respond before routing.")
    pools = demand(active, count)
    for model, groups in pools.items():
        for key, info in groups.items():
            if info["exceeded"]:
                warnings.append(f"{model} exceeds the {key} voice estimate.")
    warnings.extend(["Verify permissions, source identity, existing slots, routing, Scenes and controller conflicts.",
                     "Actual memory, Key Bank limits, polyphony and playable assembly are unknown."])
    return dict(status="plan_only", playable=False, write_authorized=False, export_authorized=False,
                midi_authorized=False, gain_authorized=False, capture_authorized=False,
                plan_sha256=sha256(json.dumps(req, sort_keys=True).encode()).hexdigest(),
                sounding=req["sounding"], parts=rows, overlapping_slots=collisions,
                original_pcm_bytes_scenario=memory, device_memory_bytes=None, voices=pools, warnings=warnings)


def parse(raw):
    require(type(raw) is bytes and len(raw) <= 16384, "expected up to 16 KiB")
    try:
        return review(json.loads(raw.decode("utf8"), object_pairs_hook=eb.unique))
    except (UnicodeError, RecursionError):
        raise ValueError("invalid JSON") from None


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("action", choices=("example", "brief", "review", "preview"))
    parser.add_argument("text", nargs="?")
    args = parser.parse_args()
    try:
        if args.action == "example":
            require(args.text in EXAMPLES, "choose worship or ambient")
            result = brief(EXAMPLES[args.text])
        elif args.action == "brief":
            result = brief(args.text)
        else:
            require(args.text is None, "supply plan JSON on stdin")
            result = parse(sys.stdin.buffer.read(16385))
            if args.action == "preview":
                from .preview import render
                print(render(result))
                return
        print(json.dumps(result, sort_keys=True, indent=2))
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
