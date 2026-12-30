# FILE: synth_intelligence/semantic_plan.py
# SoundMondo Bridge | source signature: smbridge-cq-semantics-v1
"""MONTAGE M design questions and stored observations only. No patch encoder."""
import json
import sys
from hashlib import sha256

from . import fields, integer, require
from . import planner_contract as bi, timbre_plan
from .inspect_performance import DATA_LIST, inspect_capture
from .controller_preflight import REVISIONS, inspect_capture as controller_check
from experiments.native_part.audit import DONOR

ENGINES = ("AWM2", "FM-X", "AN-X")
# H0, four hex address columns (symbolic), two 7-bit bytes per word.
# Domain is the musical/display index, not a writable wire encoding.
_ROWS = {
    "common": (
        ("super_knob", "06 00 0D 00", 1023, 235),
        ("common_route_enabled", "06 05 bb 00", 1, 238),
        ("reverb_return", "06 00 02 32", 127, 230),
        ("variation_return", "06 00 02 38", 127, 230),
        ("reverb_type", "06 00 07 00", None, 232),
        ("variation_type", "06 00 08 00", None, 233)),
    "part": (
        ("reverb_send", "1p 00 02 14", 127, 240),
        ("variation_send", "1p 00 02 16", 127, 240),
        ("part_route_enabled", "1p 05 bb 00", 1, 246),
        ("part_route_source", "1p 05 bb 02", 39, 246),
        ("part_route_destination", "1p 05 bb 04", 413, 246)),
    "AWM2": (
        ("element_cutoff", "2p 04 ee 02", 1023, 249),
        ("element_attack", "2p 02 ee 08", 127, 248),
        ("element_release", "2p 02 ee 10", 127, 248),
        ("element_pitch_lfo_depth", "2p 04 ee 5C", 127, 250)),
    "FM-X": (
        ("fm_cutoff", "3p 00 01 02", 1023, 251),
        ("algorithm", "3p 00 00 3C", 88, 251),
        ("operator_level", "3p 02 0o 30", 99, 252),
        ("operator_attack", "3p 02 0o 24", 99, 252),
        ("operator_release", "3p 02 0o 2A", 99, 252),
        ("second_pitch_lfo_depth", "3p 00 00 36", 99, 251)),
    "AN-X": (
        ("filter_cutoff", "4p 04 0f 02", 1023, 255),
        ("amp_attack", "4p 00 00 58", 255, 254),
        ("amp_release", "4p 00 00 5E", 255, 254),
        ("pitch_lfo_speed", "4p 00 00 26", 415, 253)),
}
# The native inspector returns enabled row indices, not decoded routing.
_OBSERVED = {"reverb_send", "variation_send", "common_route_enabled", "part_route_enabled"}
_PAIR_ONLY = {"algorithm", "operator_level", "part_route_source", "part_route_destination"}


def vocabulary(engine):
    require(type(engine) is str and engine in ENGINES, "Unsupported engine")
    result = {}
    for group in ("common", "part", engine):
        for key, address, maximum, page in _ROWS[group]:
            minimum = int(key in ("algorithm", "part_route_destination"))
            scope = group
            if group == engine:
                scope = ("element" if "ee" in address else "operator" if "0o" in address
                         else "filter" if "0f" in address else "part")
            result[key] = dict(scope=scope, engine=engine if group == engine else "shared",
                               address_pattern=address, page=page, size_bytes=2,
                               display_range=None if maximum is None else [minimum, maximum],
                               evidence="inspector" if key in _OBSERVED else
                               "specific-pair-diagnostic" if key in _PAIR_ONLY else "manual-only",
                               editable=False)
    return result


def validate_value(engine, parameter, value):
    """Check a single documented index. Never infer route legality from a range."""
    table = vocabulary(engine)
    require(type(parameter) is str and parameter in table, "Parameter unavailable for engine")
    bounds = table[parameter]["display_range"]
    require(bounds is not None, "Effect type requires a separate type table")
    integer(value, *bounds, parameter)


def observe(data, pin, part, engine):
    require(type(data) is bytes and type(pin) is str and pin in (*REVISIONS, DONOR)
            and sha256(data).hexdigest() == pin, "Unsupported source identity")
    report = inspect_capture(data)
    integer(part, 1, len(report["parts"]), "Part")
    row = report["parts"][part-1]
    require(row["engine_family"] == engine, "Wrong source engine")
    for key in ("reverb_send", "variation_send"):
        validate_value(engine, key, row[key])
    risks = None
    if part == 7 and pin in REVISIONS:
        screen = controller_check(data)
        risks = dict(warnings=screen["warnings"], review_required=True,
                     ribbon_cutoff=screen["checks"]["part7.ribbon_cutoff"],
                     knob1_volume=screen["checks"]["part7.knob1_volume"])
    return dict(kind="stored-fields", part=part, engine=engine, controller_screen=risks,
                reverb_send=row["reverb_send"], variation_send=row["variation_send"],
                common_enabled_rows=report["common"]["enabled_controller_rows"],
                part_enabled_rows=row["enabled_controller_rows"], mute=row["mute"],
                keyboard_control=row["keyboard_control"], effective_routing_verified=False)


_ENGINE = {
    "AWM2": (["element_cutoff"], "element_attack", "element_release", "element_pitch_lfo_depth",
             "Check active Normal Elements, waveform, XA, velocity and key zones. Exclude Drum Parts."),
    "FM-X": (["fm_cutoff", "algorithm", "operator_level"], "operator_attack", "operator_release",
             "second_pitch_lfo_depth",
             "Trace carriers, modulators, ratios, feedback and velocity first. Operator level can change both tone and gain."),
    "AN-X": (["filter_cutoff"], "amp_attack", "amp_release", "pitch_lfo_speed",
             "Check oscillator mix and both filter paths. LFO speed alone supplies no pitch depth. No qualified native AN-X profile."),
}


def plan(raw, *, capture=None, pin=None):
    request = bi._parse(raw, 1024)
    fields(request, "schema model brief engine part attack release modulation effects controller", "Design")
    require(request["schema"] == "tone-request/1" and request["model"] == "MONTAGE M", "Unsupported target")
    engine, part = request["engine"], request["part"]
    integer(part, 1, 16, "Part")
    table = vocabulary(engine)
    # Reuse the offline planner's exact Part vocabulary. No outbound preparation.
    intent = bi._proposal(dict(schema="planner-request/1", scope="part",
                               text=request["brief"], model=request["model"]))
    tone = intent["brief"].split(" ", 1)[0]
    require(tone in ("warm", "bright"), "Specify one brightness direction")
    attack, release = request["attack"], request["release"]
    require(attack in ("softer", "sharper") and release in ("shorter", "longer"), "Unexpected envelope")
    mod, effects = request["modulation"], request["effects"]
    require(mod in ("unchanged", "vibrato"), "Unsupported modulation")
    require(type(effects) is list and len(effects) <= 2 and
            all(k in ("reverb", "chorus") for k in effects) and len(set(effects)) == len(effects),
            "Unsupported or repeated effects")
    control = request["controller"]
    require(control in ("unchanged", "super_knob_brightness", "wheel_vibrato"), "Unknown controller")
    require(control != "wheel_vibrato" or mod == "vibrato", "Wheel needs vibrato intent")
    require((capture is None) == (pin is None), "Capture and pin must be supplied together")
    brightness, start, end, pitch, caution = _ENGINE[engine]
    steps = []

    def add(goal, keys, check):
        steps.append(dict(goal=goal, parameters=list(keys), review=check))

    direction = ("Aim for less glare without losing the initial strike." if tone == "warm" else
                 "Aim for clear upper harmonics without a louder transient.")
    add(intent["brief"], brightness, direction + " " + caution +
        " Compare at matched loudness. Check filter type and bypass before assuming cutoff direction.")

    add(attack+" attack", [start],
        ("Round the leading edge without delaying soft notes." if attack == "softer" else
         "Separate repeated strikes without clicks.") + " Check envelope levels and key scaling.")
    add(release+" release", [end],
        ("Check for overlap masking the next chord." if release == "longer" else
         "Listen for abrupt cuts.") + " Compare pedal up and down before adding effects.")
    if mod == "vibrato":
        add(mod, [pitch], "Check pitch sensitivity, rate, delay and depth across the active voices. Verify pitch stability at rest.")
    for effect in effects:
        bus = "variation" if effect == "chorus" else "reverb"
        add(effect, [bus+"_type", bus+"_send", bus+"_return"],
            "Effect type unknown. Confirm the selected algorithm and output routing. A send cannot select an effect. "
            "Changing a shared return can affect other Parts." +
            (" Variation may already serve another effect. Check mono compatibility." if effect == "chorus" else ""))
    if control != "unchanged":
        super_knob = control == "super_knob_brightness"
        keys = ["super_knob", "common_route_enabled"] if super_knob else []
        target = brightness[0] if super_knob else pitch
        route = keys + ["part_route_enabled", "part_route_source", "part_route_destination"]
        # AN-X speed is a context check, never substitute it for modulation depth.
        if super_knob or engine != "AN-X":
            route.append(target)
        add(control, route,
            ("Trace Super Knob link through Common Assign to Part Assign and cutoff. Check Scenes and other linked Parts."
             if super_knob else "Trace wheel to pitch modulation. Check receive switches and existing wheel destinations. Depth routing is unverified.") +
            " Review labels, polarity, curve, signed depth, initial state and both endpoints. Never reuse an inherited route implicitly.")
    listening = []
    if intent["brief"].endswith(" electric piano"):
        strike = "soft attack" if attack == "softer" else "crisp attack"
        tail = "long release" if release == "longer" else "short release"
        ep = timbre_plan.plan(f"{intent['brief']}, {strike}, {tail}")
        require(ep["status"] == "listening-plan", "Unexpected listening plan")
        listening = [g["listen_for"] for g in ep["goals"].values() if g["requested"]]
    return dict(schema="tone-plan/1", status="proposed", model=request["model"], part=part,
                effect_types_verified=False, routing_verified=False,
                engine=engine, intent=intent, modulation=mod, effects=effects, controller=control,
                ep_listening_checks=listening, steps=steps,
                parameters={k: table[k] for step in steps for k in step["parameters"]},
                data_list=DATA_LIST, sound_created=False, match_verified=False,
                observations=None if capture is None else observe(capture, pin, part, engine),
                limitations=["No source-independent edit mapping. Existing Designer revisions require exact separate review.",
                             "Effect types, route intent, audible result and gain remain unverified."],
                write_authorized=False, sync_authorized=False, export_authorized=False)


def main():
    try:
        require(len(sys.argv) == 1, "Use stdin only")
        result = plan(sys.stdin.buffer.read(1025))
    except ValueError as exc:
        print(json.dumps(dict(status="rejected", reason=str(exc))))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
