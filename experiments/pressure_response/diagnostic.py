# FILE: experiments/pressure_response/diagnostic.py
"""Offline synthetic held-level observations only. No external input files."""
import argparse
import json
import math
import struct

import numpy as np

from experiments.sound_match.compare import RATE, FRAMES, db, decode
from experiments.sound_match.match import block_rms

STAGES = (0, 32, 64, 96, 127, 0)
BLOCK = RATE // 10
CASES = {
    "flat": (0, 0, 0, 0, 0, 0),
    "rising": (0, 1, 2, 3, 4, 0),
    "falling": (0, -1, -2, -3, -4, 0),
    "turn": (0, 2, 4, 2, 0, 0),
    "drift": (0, 1, 2, 3, 4, 1),
    "small": (0, .05, .1, .15, .2, 0),
}
FAULTS = ("clipped", "silent", "unstable", "mistimed")
SCOPE = dict(schema="eh-level/1", evidence="synthetic_only", pressure="declared_only",
             midi_verified=False, hardware_response="untested", routing_authorized=False,
             gain_authorized=False, midi_authorized=False, hardware_authorized=False,
             write_authorized=False, export_authorized=False)


def declaration():
    return dict(note=69, initial_velocity=80, note_on=RATE, note_off=7*RATE,
                stages=[[p, i*RATE, (i+1)*RATE] for i, p in enumerate(STAGES, 1)])


def fixture(case, repeat):
    """Generate an original diagnostic tone with phase-distinct repeats."""
    if case not in (*CASES, *FAULTS) or repeat not in (0, 1):
        raise ValueError("unknown synthetic case or repeat")
    levels = list(CASES[case] if case in CASES else CASES["rising"])
    if case == "unstable" and repeat:
        levels[3] -= 2
    x = np.zeros(FRAMES, dtype="<i2")
    phase = np.arange(RATE) * (math.tau * 440 / RATE) + repeat * .43
    previous = 0
    for i, level in enumerate(levels, 1):
        # Short transitions fall outside the measurement windows.
        amp = np.full(RATE, .15 * 10**((level + .02*repeat)/20))
        amp[:BLOCK] = np.linspace(previous, amp[-1], BLOCK)
        previous = amp[-1]
        if i == 6:
            amp[-BLOCK:] = np.linspace(previous, 0, BLOCK)
        x[i*RATE:(i+1)*RATE] = np.rint(32768 * amp * np.sin(phase))
    if case == "silent":
        x[3*RATE:4*RATE] = 0
    if case == "clipped":
        x[2*RATE+1] = -32768
    pcm = np.repeat(x, 2).astype("<i2").tobytes()
    header = struct.pack("<4sI8sIHHIIHH4sI", b"RIFF", len(pcm)+36, b"WAVEfmt ", 16,
                         1, 2, RATE, RATE*4, 4, 16, b"data", len(pcm))
    plan = declaration()
    if case == "mistimed":
        plan["stages"][2][1] -= 1
    return plan, header + pcm


def measure(plan, blob):
    if json.dumps(plan, sort_keys=True, allow_nan=False) != json.dumps(declaration(), sort_keys=True):
        raise ValueError("wrong stage timing, pressure or note declaration")
    if type(blob) is not bytes or len(blob) != 44 + 4*FRAMES:
        raise ValueError("wrong fixture size")
    x, bits, digest = decode(blob)
    if bits != 16 or not np.array_equal(x[:, 0], x[:, 1]):
        raise ValueError("expected dual mono PCM16")
    if np.any(x[:RATE]) or np.any(x[7*RATE:]):
        raise ValueError("nonquiet margins")
    peak = np.max(abs(x))
    if peak >= 10**(-1/20):
        raise ValueError("clipping or insufficient headroom")
    blocks = block_rms(x, BLOCK)
    body = x[RATE:7*RATE, 0]
    if min(blocks[10:70]) < .001 or np.min(body.reshape(-1, BLOCK).std(axis=1)) < .001:
        raise ValueError("inactive held block")
    active = np.flatnonzero(abs(body) >= .001)
    if np.max(np.diff(active, prepend=-1, append=len(body))) > BLOCK//2:
        raise ValueError("gap in held tone")
    stages = []
    for pressure, start, end in plan["stages"]:
        a, b = start + 2*BLOCK, end - 2*BLOCK
        held = blocks[a//BLOCK:b//BLOCK]
        rms = np.sqrt(np.mean(held**2))
        stages.append(dict(pressure=pressure, window=[a, b], peak_dbfs=float(db(np.max(abs(x[a:b])))),
                           rms_dbfs=float(db(rms)), spread_db=float(db(max(held)/min(held)))))
    return dict(pcm_sha256=digest, peak_dbfs=float(db(peak)), stages=stages)


def diagnose(first, second):
    try:
        passes = [measure(*pair) for pair in (first, second)]
        if passes[0]["pcm_sha256"] == passes[1]["pcm_sha256"]:
            raise ValueError("duplicate pass")
    except (ValueError, TypeError, RecursionError, struct.error) as exc:
        return dict(SCOPE, status="invalid", reason=str(exc) if isinstance(exc, ValueError) else "bad input")
    levels = np.array([[s["rms_dbfs"] for s in run["stages"]] for run in passes])
    changes = levels - levels[:, :1]
    spread = abs(levels[0] - levels[1])
    delta_spread = abs(changes[0] - changes[1])
    result = dict(SCOPE, declaration=declaration(), rate=RATE, passes=passes,
                  repeat_spread_db=spread.tolist(), delta_spread_db=delta_spread.tolist(),
                  relative_db=changes.tolist(), status="inconclusive")
    if np.max(abs(changes[:, -1])) > .10:
        return dict(result, reason="return drift")
    if max(max(spread), max(delta_spread)) > .10:
        return dict(result, reason="repeat disagreement")
    if any(s["spread_db"] > .10 for run in passes for s in run["stages"]):
        return dict(result, reason="unstable window")
    active = changes[:, 1:5]
    if np.max(abs(active)) <= .10:
        return dict(result, status="no_detectable_level_response")
    if not np.any(np.min(abs(active), axis=0) >= .50):
        return dict(result, reason="below repeatable detection threshold")
    steps = np.diff(changes[:, :5], axis=1)
    shape = ("rising" if np.all(steps > .10) else "falling" if np.all(steps < -.10)
             else "nonmonotonic" if np.all(np.max(steps, axis=1) > .10) and
             np.all(np.min(steps, axis=1) < -.10) else "unresolved")
    return dict(result, status="measurable_level_response", shape=shape)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("case", choices=tuple(CASES) + FAULTS)
    case = parser.parse_args().case
    result = diagnose(fixture(case, 0), fixture(case, 1))
    print(json.dumps(dict(result, case=case), sort_keys=True, allow_nan=False))
    return 2 if result["status"] == "invalid" else 0


if __name__ == "__main__":
    raise SystemExit(main())
