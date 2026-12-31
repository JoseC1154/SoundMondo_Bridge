# FILE: experiments/expression_designer/pressure.py
"""DX. Validate one proposed M6 Normal Part in memory. No device access."""
import argparse
import json
import sys

VERSION = "dx-pressure/1"
DATA = "https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf"
# Destination name -> ordinary ID, ordinary page, key-specific ID (p. 207).
PART = {"volume": (55, 199, None), "reverb_send": (50, 199, None),
        "variation_send": (51, 199, None)}
ENGINES = {
    "AWM2": {"element_level": (60, 199, 2), "element_pan": (61, 199, 3),
             "element_cutoff": (85, 200, 9), "element_resonance": (86, 200, 10)},
    "FM-X": {"operator_output": (106, 200, 26), "filter_cutoff": (102, 200, 17),
             "filter_resonance": (103, 200, 18), "feedback": (104, 200, 19)},
    "AN-X": {"oscillator_output": (136, 200, 39), "filter_cutoff": (142, 201, 42),
             "filter_resonance": (145, 201, 45)},
}
SOURCES = {"m6_channel": "ordinary", "external_channel": "ordinary",
           "external_poly": "key_specific"}
LIMITS = {"ordinary": 4, "key_specific": 4}  # DX subset, see README


def matrix():
    rows = []
    for engine, targets in ENGINES.items():
        for target, (ordinary, page, key) in (PART | targets).items():
            for table, number, ref in (("ordinary", ordinary, page), ("key_specific", key, 207)):
                rows.append(dict(engine=engine, target=target, table=table, id=number,
                                 page=ref, evidence="unavailable" if number is None else "documented"))
    return dict(schema=VERSION, source=DATA, revision="H0", pages=dict(
        channel_source_2=198, key_sets=244, reception=257), sources=SOURCES.copy(),
        m6_keybed_poly="unavailable", esp_forwarding="unknown", pressure_playback="untested",
        history=dict(evidence="source_specific_verified", source="Dusk Glass EP",
                     observation="Super Knob pad swell with EP retained, README.md at fa13b09",
                     pressure_evidence=False),
        proposal_limits=LIMITS.copy(), destinations=rows)


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def fields(obj, names):
    if type(obj) is not dict or obj.keys() != set(names.split()):
        raise ValueError("unexpected fields")


def check(raw):
    if type(raw) is not bytes or len(raw) > 4096:
        raise ValueError("expected up to 4096 bytes")
    try:
        req = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise ValueError("invalid JSON or duplicate field") from None
    fields(req, "schema engine routes")
    engine, routes = req["engine"], req["routes"]
    if req["schema"] != VERSION or type(engine) is not str or engine not in ENGINES:
        raise ValueError("unknown schema or engine")
    if type(routes) is not list or not 1 <= len(routes) <= sum(LIMITS.values()):
        raise ValueError("expected one to eight intents")
    slots, targets = set(), set()
    for route in routes:
        fields(route, "source table slot target id")
        source, table = route["source"], route["table"]
        target, number, slot = route["target"], route["id"], route["slot"]
        if any(type(v) is not str for v in (source, table, target)) or SOURCES.get(source) != table:
            raise ValueError("unknown pressure source or wrong namespace")
        if type(slot) is not int or not 1 <= slot <= LIMITS[table]:
            raise ValueError("outside proposal slots")
        spec = (PART | ENGINES[engine]).get(target)
        if spec is None:
            raise ValueError("unknown destination for engine")
        expected = spec[2 if table == "key_specific" else 0]
        if expected is None:
            raise ValueError("no direct key-specific destination")
        if type(number) is not int or number != expected:
            raise ValueError("destination ID mismatch")
        if (table, slot) in slots or target in targets:
            raise ValueError("conflicting slot or target")
        slots.add((table, slot))
        targets.add(target)
    return dict(schema=VERSION, status="documented_intent_only", engine=engine, routes=routes,
                pressure_playback="untested", write_authorized=False, gain_authorized=False,
                warning="Check occupied sets, existing routes, receive switches, headroom and "
                        "voice use including sustained layers and release tails before any trial.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("mode", choices=["matrix", "check"])
    try:
        result = matrix() if parser.parse_args().mode == "matrix" else check(sys.stdin.buffer.read(4097))
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(result, allow_nan=False))
