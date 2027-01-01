# FILE: experiments/sample_kitchen/capture_validation.py
"""Read-only screening of one authorized, default-timing Auto Sampler sine probe."""
import argparse
import math
import struct
import sys

import numpy as np

if __package__:
    from . import auto_sampler, proof
else:
    import auto_sampler
    import proof

LIMIT = 44 + 96000 * 6


def policy():
    return dict(schema="sk-pcm-check/1", routing_test="pending", live_audio_test="pending",
              source_authenticated=False, velocity_verified=False, checkpoint_updated=False,
              capture_authorized=False, export_authorized=False, normalization=False)


def db(value):
    return 20 * math.log10(value) if value > 0 else None


def rms(x):
    return float(np.sqrt(np.mean(x*x)))


def levels(x):
    return dict(peak_dbfs=db(float(np.max(np.abs(x)))), rms_dbfs=db(rms(x)))


def release_check(release, rate, hz, body_rms):
    """Compare every active 50 ms window to the measured hold, per channel."""
    width = rate//20
    # End the final window at the last appreciable sample, avoiding a fit
    # across trailing digital silence after a shorter linear decay.
    audible = np.flatnonzero(np.abs(release) > .005*body_rms)
    stop = max(width, int(audible[-1])+1) if len(audible) else width
    starts = sorted({min(k*rate//40, stop-width) for k in range(27)})
    frames = np.stack([release[i:i+width] for i in starts])
    energy = np.sqrt(np.mean(frames**2, axis=1))
    active = frames[energy > .05*body_rms]
    summary = dict(active_windows=len(active), pitch_windows=0,
                   max_abs_cents=None, max_residual_ratio=None)
    if not len(active):
        return summary, ["insufficient_release"]

    # Fit a sine at the hold frequency with unknown phase and linear amplitude
    # trend. Quadrature slopes can absorb detuning, so check periods separately.
    t = np.arange(width)/rate
    phase = math.tau*hz*t
    basis = np.column_stack((np.sin(phase), np.cos(phase)))
    basis = np.column_stack((basis, basis*(t[:, None]-.025)))
    fitted = (active @ np.linalg.pinv(basis).T) @ basis.T
    residual = np.sqrt(np.sum((active-fitted)**2, axis=1)/np.sum(active**2, axis=1))
    summary["max_residual_ratio"] = round(float(residual.max()), 6)
    issues = ["release_spectrum"] if residual.max() > .10 else []

    shifts = []
    for frame in active:
        i = np.flatnonzero((frame[:-1] <= 0) & (frame[1:] > 0))
        # Ignore crossings too close to quantization noise during the fade.
        i = i[frame[i+1]-frame[i] > .005*body_rms*math.tau*hz/rate]
        if len(i) < 4:
            issues.append("insufficient_release_cycles")
            continue
        times = i - frame[i] / (frame[i+1]-frame[i])
        local_hz = rate*(len(times)-1)/(times[-1]-times[0])
        shifts.append(abs(1200*math.log2(local_hz/hz)))
    if shifts:
        summary.update(pitch_windows=len(shifts), max_abs_cents=round(max(shifts), 3))
        if max(shifts) > 15:
            issues.append("release_pitch")
    return summary, issues


def channel(x, rate, bits, root):
    # Fixed FH timing. As in proof.inspect, use a clean central hold for levels.
    pre, held, release, post = np.split(x, [rate//10, 12*rate//10, 19*rate//10])
    body = held[rate//20:]
    blocks = np.sqrt(np.mean(body.reshape(-1, rate//20)**2, axis=1))
    peak = float(np.max(np.abs(x)))
    scale = 1 << (bits-1)
    rails = int(np.count_nonzero((x == -1) | (x == (scale-1)/scale)))
    report = dict(whole=levels(x), pre=levels(pre), held=levels(held),
                  release=levels(release), post=levels(post), rail_hits=rails,
                  pitch_hz=None, cents=None)
    reject, uncertain = [], []
    if rails:
        reject.append("rail")
    elif peak > 10**(-1/20):
        reject.append("headroom")
    if blocks.min() < .001:
        reject.append("silent_or_missing_hold")
    if max(np.abs(pre).max(), np.abs(post).max()) > .001:
        reject.append("occupied_guard")
    if reject:
        return report, reject, uncertain
    if blocks.min() < .01 or blocks.max() > 1.42*blocks.min():
        uncertain.append("weak_or_unsteady")
    if rms(held[:rate//20]) < .25*rms(body):
        uncertain.append("late_attack")
    if (rms(release[:rate//20]) < .05*rms(body) or
            rms(release[-rate//10:]) > .1*rms(body) or
            np.abs(release).max() > 1.25*np.abs(body).max()):
        uncertain.append("release_shape")

    # Independent rising crossings, generalized from proof.inspect. Compare with
    # the declaration only after checking all cycles and the sinusoidal fit.
    i = np.flatnonzero((body[:-1] <= 0) & (body[1:] > 0))
    if len(i) < 64:
        return report, reject, uncertain + ["insufficient_cycles"]
    crossings = i - body[i] / (body[i+1]-body[i])
    period = (crossings[-1]-crossings[0]) / (len(i)-1)
    hz = float(rate/period)
    if (not 110 <= hz <= 600 or
            np.max(np.abs(np.diff(crossings)/period - 1)) > .012 or
            np.max(np.abs(crossings-crossings[0]-np.arange(len(i))*period)) > .05*period):
        return report, reject, uncertain + ["unstable_or_unsupported_period"]
    # Reject octave mixtures even when rising crossings look regular.
    phase = np.arange(len(body)) * (math.tau*hz/rate)
    projection = abs(np.mean(body*np.exp(-1j*phase))) * math.sqrt(2) / rms(body)
    if projection < .995:
        return report, reject, uncertain + ["not_simple_tone"]
    # Check the attack and audible release independently in short blocks.
    # A second note outside the central hold must not pass on its evidence.
    edge = np.concatenate((held[:rate//20], release)).reshape(-1, rate//20)
    energy = np.sqrt(np.mean(edge**2, axis=1))
    active = energy > .05*rms(body)
    fit = np.abs(np.mean(edge*np.exp(-1j*phase[:rate//20]), axis=1))*math.sqrt(2)
    if np.any(fit[active] < .80*energy[active]) or np.any(
            np.diff(energy[1:]) > .05*rms(body)):
        uncertain.append("edge_inconsistent")
    report["release_check"], issues = release_check(release, rate, hz, rms(body))
    uncertain.extend(issues)
    cents = 1200*math.log2(hz/(440*2**((root-69)/12)))
    report.update(pitch_hz=round(hz, 5), cents=round(cents, 3))
    if abs(cents) > 25:
        reject.append("wrong_pitch")
    elif abs(cents) > 10:
        uncertain.append("detuned")
    return report, reject, uncertain


def validate(blob, *, root, velocity, rate, bits, channels, authorized, cancelled=lambda: False):
    """Immutable bytes only. No checkpoint input or side effects."""
    proof.require(authorized is True, "authorization required")
    if cancelled():
        return dict(policy(), status="cancelled")
    config = auto_sampler.defaults()
    proof.require(type(root) is int and root in config["notes"] and
                  type(velocity) is int and velocity in config["velocities"], "invalid slot")
    config.update(rate=rate, bits=bits, channels=channels)
    frames = auto_sampler.plan(config)["frames_each"]
    stride = channels*bits//8
    size = frames*stride
    header = struct.pack("<4sI8sIHHIIHH4sI", b"RIFF", 36+size, b"WAVEfmt ", 16, 1,
                         channels, rate, rate*stride, stride, bits, b"data", size)
    proof.require(type(blob) is bytes and len(blob) == size+44 and blob[:44] == header,
                  "expected plain two-second WAV matching declaration")
    pcm = memoryview(blob)[44:]
    if bits == 16:
        x = np.frombuffer(pcm, "<i2") / 32768
    else:
        # Same integer sign extension as sound_match.compare._decode.
        u = np.frombuffer(pcm, "u1").reshape(-1, 3).astype(np.int32)
        x = ((u @ [1, 256, 65536] ^ 8388608) - 8388608) / 8388608
    x = x.reshape(frames, channels)
    reports, reject, uncertain = [], [], []
    for signal in x.T:
        if cancelled():
            return dict(policy(), status="cancelled")
        row, bad, review = channel(signal, rate, bits, root)
        reports.append(row)
        reject.extend(bad)
        uncertain.extend(review)
    if channels == 2 and not reject:
        left, right = x.T
        if rms((left+right)/2) < .5*rms(x):
            uncertain.append("mono_cancellation")
        a, b = (row["cents"] for row in reports)
        if None not in (a, b) and abs(a-b) > 3:
            uncertain.append("stereo_disagreement")
    if cancelled():
        return dict(policy(), status="cancelled")
    return dict(policy(), status="rejected" if reject else "uncertain" if uncertain else "pcm_pass",
                reasons=sorted(set(reject+uncertain)), declared_root=root,
                declared_velocity=velocity, rate=rate, bits=bits, channels=channels,
                frames=frames, timing_ms=config["timing_ms"], wav_sha256=proof.sha(blob),
                pcm_sha256=proof.sha(pcm), whole=levels(x), per_channel=reports)


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--authorized", action="store_true", required=True)
    for key in ("root", "velocity", "rate", "bits", "channels"):
        p.add_argument("--"+key, type=int, required=True)
    args = p.parse_args()
    try:
        result = validate(sys.stdin.buffer.read(LIMIT+1), **vars(args))
    except ValueError:
        result = dict(policy(), status="invalid_input")
    except KeyboardInterrupt:
        result = dict(policy(), status="cancelled")
    sys.stdout.buffer.write(proof.canonical(result))
    return 0 if result["status"] == "pcm_pass" else 2


if __name__ == "__main__":
    sys.exit(main())
