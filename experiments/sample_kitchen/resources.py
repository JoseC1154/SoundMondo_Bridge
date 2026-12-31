# FILE: experiments/sample_kitchen/resources.py
"""Offline arithmetic for a proposed sample map. No file or device access."""
import argparse
import json
import math
import sys

SCHEMA = "sk-resources/1"
PROFILES = {"one": (1, 1), "nine": (3, 3), "15x3": (15, 3),
            "30x6": (30, 6), "88x12": (88, 12)}
# Yamaha MONTAGE M v3.00 Operation Manual p.600 and ESP v3.0.1 p.8.
HARDWARE = dict(preset_awm2=128, user_awm2=128, fm_x=128, an_x=16)
ESP = dict(awm2=128, fm_x=128, an_x=16)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def integer(value, lo, hi):
    require(type(value) is int and lo <= value <= hi, f"expected integer {lo}..{hi}")
    return value


def fields(obj, names):
    require(type(obj) is dict and obj.keys() == set(names.split()), "unexpected fields")


def bands(centers, lo, hi):
    cuts = [lo] + [(a+b)//2+1 for a, b in zip(centers, centers[1:])] + [hi+1]
    return [[v, cuts[i], cuts[i+1]-1] for i, v in enumerate(centers)]


def template(name):
    roots, velocities = PROFILES[name]
    if name == "one":
        keys, strikes = [[60, 60, 60]], [80]
    elif name == "nine":
        keys, strikes = bands([48, 60, 72], 48, 72), [40, 80, 120]
    else:
        keys = bands([21+round(i*87/(roots-1)) for i in range(roots)], 21, 108)
        strikes = [16+round(i*104/(velocities-1)) for i in range(velocities)]
    return dict(schema=SCHEMA, keys=keys, velocities=bands(strikes, 1, 127),
                key_span=[keys[0][1], keys[-1][2]], round_robin=1, pedals=1,
                articulations=1, pressures=1, channels=1, rate=44100, bits=16,
                copies=0, timing_ms=dict(pre=100, hold=1100, release=700, post=100,
                                         overhead=500),
                banks_per_group=roots*velocities,
                sounding=dict(held=1, sustained=0, releasing=0),
                layers=dict(preset_awm2=0, user_awm2=1, fm_x=0, an_x=0),
                budgets=dict(pcm_bytes=None, session_ms=None, key_banks=None,
                             banks_per_waveform=None, waveforms=None))


def coverage(rows, lo, hi):
    require(type(rows) is list and 1 <= len(rows) <= hi-lo+1, "invalid bands")
    hits = [0]*(hi-lo+1)
    previous = lo-1
    for row in rows:
        require(type(row) is list and len(row) == 3, "expected center, low, high")
        center, low, high = (integer(v, lo, hi) for v in row)
        require(previous < center and low <= center <= high, "unordered or misplaced center")
        previous = center
        for i in range(low, high+1):
            hits[i-lo] += 1
    return dict(gaps=[lo+i for i, n in enumerate(hits) if not n],
                overlaps=[lo+i for i, n in enumerate(hits) if n > 1], maximum=max(hits))


def pool(demand, ceilings):
    return {k: dict(demand=v, ceiling=ceilings[k], exceeded=v > ceilings[k])
            for k, v in demand.items()}


def estimate(plan):
    fields(plan, " ".join(template("one")))
    require(plan["schema"] == SCHEMA, "unsupported schema")
    span = plan["key_span"]
    require(type(span) is list and len(span) == 2, "invalid key span")
    lo, hi = (integer(n, 1, 127) for n in span)
    keys = coverage(plan["keys"], lo, hi)
    velocities = coverage(plan["velocities"], 1, 127)
    cells = len(plan["keys"])*len(plan["velocities"])
    variants = math.prod(integer(plan[k], 1, limit) for k, limit in
                         (("round_robin", 16), ("pedals", 2),
                          ("articulations", 16), ("pressures", 16)))
    count = cells*variants
    require(count <= 1000000, "plan exceeds prototype bound")
    timing = plan["timing_ms"]
    fields(timing, "pre hold release post overhead")
    for k, v in timing.items():
        integer(v, int(k == "hold"), 60000)
    duration = sum(timing.values())-timing["overhead"]
    rate = integer(plan["rate"], 44100, 48000)
    bits = integer(plan["bits"], 16, 32)
    require(rate in (44100, 48000) and bits in (16, 24, 32), "unsupported PCM")
    frames = (duration*rate+999)//1000
    original = count*frames*integer(plan["channels"], 1, 2)*(bits//8)
    derived = original*integer(plan["copies"], 0, 16)
    size = integer(plan["banks_per_group"], 1, cells)
    groups = (cells+size-1)//size
    demand = dict(pcm_bytes=original+derived, session_ms=count*sum(timing.values()),
                  key_banks=count, banks_per_waveform=size, waveforms=variants*groups)
    budgets = plan["budgets"]
    fields(budgets, " ".join(demand))
    stops = []
    for k, v in demand.items():
        if budgets[k] is None:
            stops.append("unknown budget: "+k)
        elif v > integer(budgets[k], 0, 2**53-1):
            stops.append("over budget: "+k)
    for label, axis in (("keys", keys), ("velocities", velocities)):
        for issue in ("gaps", "overlaps"):
            if axis[issue]:
                stops.append(label+" "+issue)
    sounding, layers = plan["sounding"], plan["layers"]
    fields(sounding, "held sustained releasing")
    fields(layers, " ".join(HARDWARE))
    notes = sum(integer(n, 0, 512) for n in sounding.values())
    require(notes > 0 and layers["user_awm2"] != 0, "include the sampled layer and a sounding note")
    voices = {k: notes*integer(v, 0, 128) for k, v in layers.items()}
    voices["user_awm2"] *= keys["maximum"]*velocities["maximum"]
    shared = dict(awm2=voices["preset_awm2"]+voices["user_awm2"],
                  fm_x=voices["fm_x"], an_x=voices["an_x"])
    pools = dict(montage_m_3_00=pool(voices, HARDWARE), esp_3_0_1_montage_m=pool(shared, ESP))
    for target, pools_for_target in pools.items():
        for engine, values in pools_for_target.items():
            if values["exceeded"]:
                stops.append(target+" exceeds "+engine)
    return dict(schema="sk-estimate/1", plan=plan, samples=count, variant_sets=variants,
                frames_each=frames, total_capture_frames=count*frames,
                capture_ms_each=duration, capture_ms_total=count*duration,
                overhead_ms_total=count*timing["overhead"],
                original_pcm_bytes=original, derived_pcm_bytes=derived, requirements=demand,
                partition=dict(groups_per_variant=groups, last_group_banks=cells-(groups-1)*size),
                key_coverage=keys, velocity_coverage=velocities, voices=pools,
                budget_or_mapping_stops=stops, target_status="blocked_unverified",
                unknown=["device ceilings for Key Banks and Waveforms", "free memory and slots",
                         "container overhead and compression", "variant switching and round robin",
                         "actual voice use and host settings"],
                capture_authorized=False, export_authorized=False)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate field")
    return result


def parse(raw):
    require(type(raw) is bytes and len(raw) <= 16384, "expected at most 16 KiB")
    try:
        plan = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise ValueError("invalid JSON or duplicate field") from None
    return estimate(plan)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("mode", choices=["estimate", "template", "profile"])
    parser.add_argument("name", nargs="?", choices=PROFILES)
    args = parser.parse_args()
    try:
        if args.mode == "estimate":
            require(args.name is None, "estimate reads a plan from stdin")
            output = parse(sys.stdin.buffer.read(16385))
        else:
            require(args.name is not None, "choose a profile")
            output = template(args.name)
            if args.mode == "profile":
                output = estimate(output)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(output, sort_keys=True, allow_nan=False))
