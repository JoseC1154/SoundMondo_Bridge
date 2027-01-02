# FILE: experiments/zone_evidence/audition.py
"""Read-only comparison of authorized GCS1 or GQL1 prints at 44.1 kHz."""
import argparse
import json
from pathlib import Path

import numpy as np

from . import check as gc, print19 as gv, tags
from experiments.sample_kitchen.moss import MIB, read, require, sha

RATE = gv.RATE
PINS = {"stereo":"a1c502372fce324a8d7b8ca68355ae09f7c2d23ec576f60827b3830a8b88d36d",
        "loop":"a67710cef32eb78c939e4a3e13afcbfbe9f8d9075b245cfa0ffa95a49c1442f2"}
ZIP = "80ba068359aff1c1ddf1b532adfebb1f7277e0e08a47f0be6b2e06a7ec3732dc"
SMF = "bf886d02f24b3b7ee493e8774d9cde30e5c8057a39a53bb7103e051e38436152"
START, STOP = 14400,44121
PERIOD = STOP-START
HZ = RATE*176/29721.35
LAG_RADIUS = 32  # much less than half the carrier period (~84 frames)


def continuity(body, tail):
    """Screen the entire gate independently of the phase measurement."""
    width = RATE//50
    # All 20 ms windows including those straddling the estimated note-off.
    power = np.concatenate((body, tail)).astype(float)**2
    integral = np.cumsum(np.r_[0., power])
    rms = np.sqrt(np.maximum(0., integral[width:] - integral[:-width])/width)
    reference = max(1e-12, gc.rms(body[RATE//5:-width]))
    held = rms[:len(body)-width+1]/reference
    release = rms[len(held)-1:]/reference
    low = np.minimum.accumulate(release)
    renewed = (release > .03) & (release > 2*low)
    return dict(min_held_rms_ratio=float(held.min()),
                weakest_window_frame=int(held.argmin()),
                renewed_after_off=bool(renewed.any()),
                renewed_window_end_frames_after_off=int(renewed.argmax()) if renewed.any() else None)


def lag_screen(body, centers, phase, wraps):
    """Local long-hold evidence only. Do not feed this fit into the strict gate."""
    radius = LAG_RADIUS
    start = RATE//2
    aliases = [round(k*RATE/HZ)+j for k in range(-5,6) if k for j in (-1,0,1)]
    a = body[start:-PERIOD-radius-max(aliases)]
    scale = max(gc.rms(a), 1e-12)

    def error(lag):
        b = body[start+lag:start+lag+len(a)]
        return float(gc.rms(a-b)/scale)

    errors = [error(i) for i in range(PERIOD-radius, PERIOD+radius+1)]
    index = int(np.argmin(errors))
    lag = PERIOD-radius+index
    step = float(2*np.pi*(176-lag*HZ/RATE))
    # Compare plateaus away from transitions. A stationary tone can give
    # tiny lag error, but cannot also make discrete, repeated phase steps.
    clear = np.all(abs(centers[:,None]-wraps) > RATE*.04, axis=1)
    residual = phase[clear]-step*np.searchsorted(wraps, centers[clear])
    return dict(best_lag_frames=lag, delta_frames=lag-PERIOD,
                relative_error=errors[index], expected_step_rad=step,
                alias_error=min(error(lag+d) for d in aliases),
                plateau_range_rad=float(np.ptp(residual)))


def lag_advisory(slots):
    result = dict(status="withheld", search_radius_frames=LAG_RADIUS, nominal_frames=PERIOD)
    if any(s["issues"] or any(set(c["issues"])-{"wrap_pattern_unresolved","cycle_variation"}
                               for c in s["channels"]) for s in slots):
        return result
    fits = [c["lag_screen"] for c in slots[1]["channels"]]
    if fits[0]["best_lag_frames"] != fits[1]["best_lag_frames"]:
        return result
    for side, fit in enumerate(fits):
        step = fit["expected_step_rad"]
        steps = [x for s in slots for x in s["channels"][side]["wrap_steps_rad"]]
        if (abs(fit["delta_frames"]) >= result["search_radius_frames"] or
                fit["alias_error"] <= fit["relative_error"]+.001 or
                fit["relative_error"] > .05 or fit["plateau_range_rad"] > .025 or
                len(steps) != 6 or any(abs(x-step) > .006 for x in steps)):
            return result
    return dict(result, status="local_period_estimate",
                effective_frames=fits[0]["best_lag_frames"])


def loop_side(y, hold):
    peak = float(abs(y).max())
    issues = []
    result = dict(gc.levels(y),issues=issues)
    if peak >= .999 or peak < .001:
        issues.append("clip_or_missing")
        return result
    first = int(np.argmax(abs(y) > .01*peak))
    result["onset_frame"] = first
    if abs(first-2*RATE) > RATE*.025:
        issues.append("onset")
        return result
    stop = first+round(hold*RATE)
    if max(abs(y[:2*RATE-1103]).max(),abs(y[stop+RATE:]).max()) > min(.001,.01*peak):
        issues.append("outside_gate")
    result["after_off"] = gc.levels(y[stop:stop+RATE])
    body = y[first:stop]
    screen = continuity(body, y[stop:stop+RATE])
    result["continuity"] = screen
    if screen["min_held_rms_ratio"] < .05:
        issues.append("held_dropout")
    if screen["renewed_after_off"]:
        issues.append("renewed_after_off")
    hz = gv.pitch(body[RATE//5:RATE])
    result["pitch_hz"] = hz
    if not hz or abs(hz-HZ) > .25:
        issues.append("pitch")
    # Complex demodulation against the original detuned carrier every 10 ms.
    # A 40 ms Hann window suppresses the second harmonic. Analyze from 200 ms.
    t = np.arange(len(body))
    z = body*np.exp(-2j*np.pi*HZ/RATE*t)
    half = RATE//50
    w = np.hanning(2*half)
    centers = np.arange(RATE//5,len(body)-half,RATE//100)
    carrier = np.array([np.sum(w*z[i-half:i+half]) for i in centers])
    levels = abs(carrier)
    spread = float(20*np.log10(max(1e-12,levels.max())/max(1e-12,levels.min())))
    result["held_spread_db"] = spread
    if spread > 1 or levels.min()/w.sum() < .08*peak:
        issues.append("unstable_or_gap")
    phase = np.unwrap(np.angle(carrier))
    result["initial_phase"] = float(phase[0])
    # Check h2 and residual against the GN two-harmonic tone, separately
    # from phase continuity. Require the first wrap in the short control too.
    ratios,_,residual,_ = gc.features(body[RATE//5:-RATE//10],RATE,HZ)
    result.update(h2=ratios[:,0].tolist(),max_residual=float(residual))
    if (np.any(abs(ratios[:,0]-.17)>.06) or ratios[:,1:].max()>.03 or residual>.10):
        issues.append("spectrum")
    wraps = np.arange(STOP,len(body)-RATE//10,PERIOD)
    steps = []
    for frame in wraps:
        before,after = [np.mean(phase[abs(centers-(frame+d)) < RATE*.015])
                        for d in (-.075*RATE,.075*RATE)]
        steps.append(float(after-before))
    # Reject steady unrelated tones, even if a fixed lag correlates highly.
    expected = 2*np.pi*(176-PERIOD*HZ/RATE)
    model = expected*np.searchsorted(wraps,centers)
    err = phase-model
    result.update(wrap_steps_rad=steps,phase_residual_rad=float(np.ptp(err)))
    if len(steps)!=(5 if hold==4 else 1) or any(abs(s-expected)>.006 for s in steps) or np.ptp(err)>.025:
        issues.append("wrap_pattern_unresolved")
    if hold == 4:
        a,b = body[RATE//2:-PERIOD],body[RATE//2+PERIOD:]
        delta = float(gc.rms(a-b)/max(gc.rms(a),1e-12))
        result["lag_relative_error"] = delta
        result["lag_screen"] = lag_screen(body, centers, phase, wraps)
        if delta > .05:
            issues.append("cycle_variation")
    return result


def loop(source, export, raw):
    require(sha(source)==SMF,"wrong short/long MIDI")
    events = gv.compare_events(source,export,(3,8))
    x = gv._decode(raw,16*RATE)
    slots = []
    for chunk,hold in zip(np.split(x,2),(1.5,4)):
        sides = [loop_side(y,hold) for y in chunk.astype(float).T]
        left,right = sides
        issues = []
        if all("initial_phase" in c for c in sides):
            offset = right["onset_frame"]-left["onset_frame"]
            angle = right["initial_phase"]-left["initial_phase"]-2*np.pi*HZ*offset/RATE
            ratio = right["peak_dbfs"]-left["peak_dbfs"]
            if abs(ratio-20*np.log10(.67))>1:
                issues.append("channel_balance")
            if (abs(right["onset_frame"]-left["onset_frame"])>44 or
                    abs(np.angle(np.exp(1j*(angle-.22))))>.08):
                issues.append("stereo_alignment")
        slots.append(dict(hold_s=hold,channels=sides,issues=issues))
    ok = all(not s["issues"] and not any(c["issues"] for c in s["channels"]) for s in slots)
    return dict(status="wrap_pattern_consistent" if ok else "review_required",
                fixture="SK_GQL1",lag_advisory=lag_advisory(slots),midi=events,slots=slots,rate=RATE,frames=len(x),
                hashes=dict(source=SMF,reexport=sha(export),wav=sha(raw)),
                exact_loop_points_verified=False,release_verified=False)


def assess(mode, library, source, export, raw):
    require(mode in PINS and sha(library)==PINS[mode],"wrong library")
    if mode=="loop":
        result = loop(source,export,raw)
    else:
        events = gv.midi(source,export)
        archive = tags.archive(2)
        require(sha(archive)==ZIP,"stereo reference drift")
        refs,samples = gc.bank(archive)
        result = gv.summarize(gv.decode(raw),refs,samples,events,sha(raw),sha(export),True)
        result["hashes"]["reference_zip"] = ZIP
    result["hashes"]["library"] = PINS[mode]
    return dict(result,schema="gy/1",source_authenticated=False,processing="unknown",
                engine_verified=False,hardware_verified=False,pcm_identity_verified=False,
                subjective_audition_verified=False)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False,description=__doc__)
    parser.add_argument("mode",choices=PINS)
    for key in ("library","source","reexport","wav"):
        parser.add_argument(key,type=Path)
    args = parser.parse_args()
    try:
        result = assess(args.mode,read(args.library,2*MIB),read(args.source,65536),
                        read(args.reexport,65536),read(args.wav,gv.FRAMES*8+MIB))
    except (ValueError,OSError) as exc:
        print(json.dumps(dict(status="invalid",reason=str(exc) if isinstance(exc,ValueError)
                              else "unreadable file")))
        return 2
    print(json.dumps(result,allow_nan=False))
    return int(result["status"]=="review_required")


if __name__=="__main__":
    raise SystemExit(main())
