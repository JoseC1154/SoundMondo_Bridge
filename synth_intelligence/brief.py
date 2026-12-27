# SoundMondo Bridge | offline sound brief | source signature: smbridge-brief-v1
"""Translate a small controlled natural language into proposed design settings."""
import argparse
import json
import re

from . import CONTROLS, MODELS, VERSION, validate


def route(part, destination, purpose, curve, start, low, mid, high):
    return dict(part=part, destination=destination, purpose=purpose, curve=curve,
                start=start, low=low, mid=mid, high=high, status="proposed", evidence=None)


def draft(brief, model="MONTAGE M"):
    if not isinstance(brief, str) or model not in tuple(MODELS):
        raise ValueError("Expected a text brief and supported model")
    match = re.fullmatch(r"(warm|bright) keys with (slow|soft) pad", brief.strip().lower())
    if not match:
        raise ValueError("Try '(warm|bright) keys with (slow|soft) pad'")
    tone, bed = match.groups()
    parts = []
    for number, role, attack, release, volume in (
        (1, tone + " keys", 6 if tone == "warm" else 2, 280, 98),
        (2, bed + " pad", 480 if bed == "slow" else 180, 900, 46 if bed == "slow" else 36),
    ):
        parts.append(dict(id=number, role=role, keyboard=True, notes=[0, 127],
                          velocities=[1, 127], response="dynamic" if number == 1 else "gentle",
                          envelope=dict(attack_ms=attack, release_ms=release), volume=volume,
                          engine=dict(type="AWM2", elements=1, bank="preset"),
                          calibration=dict(note=60, velocities=[32, 80, 120],
                                           output="Main L/R, matched gain",
                                           controllers="Rest positions, sustain off"),
                          reference=role, glide_reason=None))
    controls = dict.fromkeys(CONTROLS)
    controls.update(
        super_knob=route(2, "volume", "Bloom behind a steady key attack", "linear", 35,
                         "Almost dry keys", "Soft cushion", "Full pad below keys"),
        mod_wheel=route(2, "vibrato", "Add motion", "linear", 0,
                        "Still", "Light shimmer", "Gentle pulse"),
        sustain=route(1, "hold", "Connect chords", "switch", 0, "Off", "On", "On"),
        foot_1=route(2, "brightness", "Open pad with expression pedal", "linear", 0,
                     "Dark", "Warm", "Airy"))
    manifest = dict(
        schema=VERSION, model=model, reference=MODELS[model],
        common=dict(name="Glass Garden", revision="draft-1", brief=brief,
                    headroom_db=6, portamento=False,
                    polyphony_test="Repeat ten held keys with sustain through release tails"),
        parts=parts, controls=controls,
        scenes=[dict(id=i, name=name, super_percent=value, status="proposed", evidence=None)
                for i, name, value in ((1, "Close", 15), (2, "Open", 75))],
        dependencies=[dict(id=p["reference"], kind="stock") for p in parts])
    validate(manifest)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief")
    parser.add_argument("--model", choices=MODELS, default="MONTAGE M")
    args = parser.parse_args()
    try:
        print(json.dumps(draft(args.brief, args.model), indent=2))
    except ValueError as exc:
        parser.error(str(exc))
