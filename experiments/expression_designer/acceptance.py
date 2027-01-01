# FILE: experiments/expression_designer/acceptance.py
"""FK. Fixed pressure test descriptions and synthetic controls only."""
import argparse
import hashlib
import json
import sys

import numpy as np

from . import pressure as dx
from experiments.pressure_response import diagnostic as eh

NOTES = (62, 69)
LIMIT = 16384
SCOPE = dict(midi_authorized=False, capture_authorized=False, write_authorized=False,
             routing_authorized=False, export_authorized=False, gain_authorized=False,
             events_verified=False, hardware_response="untested", esp_response="untested")


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def plan(mode, channel):
    if mode not in ("cat", "pat") or type(channel) is not int or not 1 <= channel <= 16:
        raise ValueError("expected cat or pat and a channel from 1 to 16")
    ch = channel - 1
    source = "m6_channel" if mode == "cat" else "external_poly"
    # Illustrative DX vocabulary only. No slot or route is assumed available.
    table = dx.SOURCES[source]
    dest = dx.ENGINES["AWM2"]["element_level"][0 if mode == "cat" else 2]
    info = eh.declaration()
    on = [[0x90 | ch, n, info["initial_velocity"]] for n in NOTES]
    off = [[0x80 | ch, n, 0] for n in NOTES]

    def pressure(target, value):
        return [0xD0 | ch, value] if mode == "cat" else [0xA0 | ch, target, value]

    targets = (None,) if mode == "cat" else NOTES
    reset = [pressure(n, 0) for n in targets]
    trials = []
    for role, target in [("zero", None), *(("steps", n) for n in targets)]:
        events = [[info["note_on"], msg] for msg in on]
        for value, start, _ in info["stages"]:
            messages = reset if role == "zero" else [pressure(target, value)]
            if mode == "pat" and start == info["note_on"]:
                messages = reset
            events.extend([start, msg] for msg in messages)
        events.extend([info["note_off"], msg] for msg in off)
        expected = [] if role == "zero" else list(NOTES) if mode == "cat" else [target]
        trials.append(dict(role=role, target=target, expected_rising_notes=expected,
                           repeats=2, events=events))
    return dict(schema="fk-held/1", evidence="plan_only", mode=mode, channel=channel,
                source=source, example=dict(engine="AWM2", target="element_level",
                                            table=table, destination_id=dest),
                rate=eh.RATE, frames=eh.FRAMES, trials=trials,
                abort_plan=reset+off+[[0xB0 | ch, 123, 0], [0xB0 | ch, 120, 0]], **SCOPE)


def validate(raw, mode, channel):
    """Bind to separately supplied mode and channel, including every frame and byte."""
    if type(raw) is not bytes or len(raw) > LIMIT:
        raise ValueError("expected at most 16 KiB")
    expected = encode(plan(mode, channel))
    try:
        supplied = encode(json.loads(raw.decode("utf8"), object_pairs_hook=dx.unique))
    except (ValueError, RecursionError):
        raise ValueError("invalid JSON") from None
    if supplied != expected:
        raise ValueError("wrong pressure plan, event order or scope")
    return dict(status="exact_plan_only", mode=mode, channel=channel,
                plan_sha256=hashlib.sha256(expected).hexdigest(), **SCOPE)


def _observe(trial, repeat, axis, case):
    """Synthetic steady windows only. Project both notes from the same mixture."""
    t = np.arange(6*eh.BLOCK)/eh.RATE
    frequencies = np.array([440*2**((n-69)/12)*h for n in NOTES for h in (1, 2)])
    phase = 2*np.pi*frequencies[:, None]*t
    tones = np.sin(phase + .37*repeat)
    kernel = np.exp(-1j*phase)*np.hanning(len(t))
    levels, color = [], []
    # Interpret channel vs key messages independently of the expected response.
    held = dict.fromkeys(NOTES, 0)
    for _, start, _ in eh.declaration()["stages"]:
        for frame, msg in trial["events"]:
            if frame != start or msg[0] >> 4 not in (10, 13):
                continue
            for note in NOTES:
                addressed = len(msg) == 2 or msg[1] == note
                if case == "leak":
                    addressed = len(msg) == 3 or note == NOTES[0]
                if addressed and case != "flat":
                    held[note] = msg[-1]
        amplitudes = []
        for note in NOTES:
            db = {0: 0, 32: 1, 64: 2, 96: 3, 127: 4}[held[note]]
            if case == "drift" and repeat and start == 6*eh.RATE and trial["role"] == "steps":
                db = 1
            factor = 10**(db/20)
            ratio = .2*(factor if axis == "brightness" else 1.)
            # Fixed test coefficients. Never scale a measured take.
            fundamental = .1*(factor if axis == "level" else 1.)
            amplitudes.extend([fundamental, fundamental*ratio])
        mixture = np.asarray(amplitudes) @ tones
        power = abs(kernel @ mixture).reshape(2, 2)**2
        levels.append(10*np.log10(power.sum(axis=1)))
        color.append(10*np.log10(power[:, 1]/power[:, 0]))
    return np.array([levels, color])


def controls(mode, channel, axis, case):
    if axis not in ("level", "brightness") or case not in ("expected", "flat", "leak", "drift"):
        raise ValueError("unknown synthetic control")
    spec = plan(mode, channel)
    # EH checks a separate single-note control. Never attribute this to the two-note mix.
    reference = {name: eh.diagnose(eh.fixture(name, 0), eh.fixture(name, 1))["status"]
                 for name in ("flat", "rising")}
    results = []
    for trial in spec["trials"]:
        expected = trial["expected_rising_notes"]
        runs = np.array([_observe(trial, i, axis, case) for i in range(2)])
        delta = runs - runs[:, :, :1, :]
        observed = []
        for j, note in enumerate(NOTES):
            values = delta[:, :, :, j]
            curve = values[:, int(axis == "brightness"), :]
            stable = (np.max(abs(runs[0, :, :, j]-runs[1, :, :, j])) <= .10
                      and np.max(abs(values[:, :, -1])) <= .10)
            if stable and np.max(abs(values)) <= .10:
                result = "flat"
            elif stable and np.min(np.diff(curve[:, :5], axis=1)) > .10 and min(curve[:, 4]) >= .50:
                result = "rising"
            else:
                result = "inconclusive"
            observed.append(dict(note=note, response=result,
                                 level_delta_db=values[:, 0].round(4).tolist(),
                                 harmonic_ratio_delta_db=values[:, 1].round(4).tolist()))
        matches = all(o["response"] == ("rising" if o["note"] in expected else "flat")
                      for o in observed)
        results.append(dict(role=trial["role"], target=trial["target"], expected=expected,
                            observations=observed, synthetic_pattern_matches=matches))
    return dict(schema="fk-controls/1", evidence="synthetic_only", case=case, axis=axis,
                mode=mode, plan_sha256=hashlib.sha256(encode(spec)).hexdigest(),
                eh_single_note=reference, trials=results, **SCOPE)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("action", choices=("plan", "validate", "controls"))
    parser.add_argument("mode", choices=("cat", "pat"))
    parser.add_argument("channel", type=int)
    parser.add_argument("axis", nargs="?", choices=("level", "brightness"))
    parser.add_argument("case", nargs="?", choices=("expected", "flat", "leak", "drift"))
    args = parser.parse_args()
    if (args.action == "controls") != bool(args.case) or bool(args.axis) != bool(args.case):
        parser.error("only controls requires an axis and case")
    try:
        if args.action == "validate":
            result = validate(sys.stdin.buffer.read(LIMIT+1), args.mode, args.channel)
        elif args.action == "controls":
            result = controls(args.mode, args.channel, args.axis, args.case)
        else:
            result = plan(args.mode, args.channel)
        print(encode(result).decode())
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
