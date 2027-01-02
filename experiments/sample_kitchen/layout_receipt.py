# FILE: experiments/sample_kitchen/layout_receipt.py
"""Read-only consistency receipt for one variable-layout diagnostic decay."""
import argparse
import math
import sys

import numpy as np

from . import capture_validation as pcm, layout_session as session, loop_advisory as audio

canonical, sha, require = session.canonical, session.sha, session.require
SCHEMA = "sk-band-pcm/1"


def bind(plan_id, revision, token, root, velocity):
    """Replay the on-disk rehearsal without accepting submitted status dictionaries."""
    state = session.session("status")
    require(state["revision"] == revision and state["token"] == token and
            state["plan_id"] == plan_id and state["current"] and
            state["current"]["status"] == "recording", "need trusted current started attempt")
    slot = state["slot"]
    require(type(root) is int and type(velocity) is int and
            (root, velocity) == (slot["root"], slot["velocity"]), "wrong root or strike")
    # Status does not carry format. Bind the separately read configuration
    # to both the initial record and the externally supplied plan ID.
    raw = session.capture_receipts.read(session.name(0))
    require(sha(raw) == state["session_id"], "session changed")
    cfg = session.parse(raw)["config"]
    require(sha(canonical(cfg)) == plan_id, "plan changed")
    return dict(plan_id=plan_id, session_id=state["session_id"], revision=revision,
                token=token, attempt=state["current"]["attempt"], slot=slot,
                rate=cfg["rate"], bits=cfg["bits"], channels=cfg["channels"])


def pitch(body, rate):
    """Measure first, compare with the intended root only afterwards."""
    y = body[rate//20:rate//20+rate//2]
    if pcm.rms(y) < .01:
        return None
    pos = np.flatnonzero((y[:-1] <= 0) & (y[1:] > 0))
    if len(pos) < 14:
        return None
    times = pos - y[pos]/(y[pos+1]-y[pos])
    interval = (times[-1]-times[0])/(len(pos)-1)
    if np.max(np.abs(np.diff(times)/interval-1)) > .012:
        return None
    hz = float(rate/interval)
    # The GH recurrence detector stops at 1200 Hz. Use an independent
    # spectral maximum for the entire profile, including high notes.
    n = 131072
    power = abs(np.fft.rfft(y*np.hanning(len(y)), n))
    k = int(np.argmax(power))
    if not 0 < k < len(power)-1:
        return None
    a, b, c = np.log(np.maximum(power[k-1:k+2], 1e-20))
    if not b > max(a, c):
        return None
    spectral = float((k+.5*(a-c)/(a-2*b+c))*rate/n)
    if abs(1200*math.log2(spectral/hz)) > 3:
        return None
    recurrence = None
    if hz <= 1200:
        period = audio.period(y, rate)
        if not period or abs(1200*math.log2(period/interval)) > 3:
            return None
        recurrence = round(rate/period, 6)
    return hz, spectral, recurrence


def measure(x, rate, root, side):
    guard = rate//10
    body = x[guard:-guard]
    row = dict(whole=pcm.levels(x), pre=pcm.levels(x[:guard]), post=pcm.levels(x[-guard:]),
               active=pcm.levels(body), release=pcm.levels(body[-guard:]))
    if np.max(np.abs(x)) > 10**(-1/20):
        return row, "clipping_or_headroom"
    if max(np.max(abs(x[:guard])), np.max(abs(x[-guard:]))) > .001:
        return row, "occupied_guard"
    if pcm.rms(body) < .001:
        return row, "silent_or_missing"
    result = pitch(body, rate)
    if result is None:
        return row, "weak_or_uncertain_period"
    hz, spectral, recurrence = result
    expected = 440*2**((root-69)/12)
    cents = 1200*math.log2(hz/expected)
    row.update(pitch_hz=round(hz, 6), spectral_hz=round(spectral, 6),
               recurrence_hz=recurrence, cents=round(cents, 4))
    if abs(cents) > 10:
        return row, "wrong_or_detuned_pitch"
    # A second independent, intentionally narrow waveform test. Fixed phase
    # identifies channel order. Fit only a positive scalar, never edit samples.
    t = np.arange(len(body))/rate
    duration = len(body)/rate
    envelope = np.minimum(1, t/.02)*np.exp(-3*t/duration)*np.minimum(1, (duration-t)/.1)
    model = envelope*np.sin(math.tau*expected*t + side*.35)
    gain = float(body @ model/(model @ model))
    row["amplitude"] = round(gain, 7)
    if gain < .04:
        return row, "weak_or_wrong_polarity"
    residual = np.abs(body-gain*model)
    row["max_error_fs"] = float(residual.max())
    if residual.max() > .0001:
        return row, "waveform_timing_or_channel_mismatch"
    return row, None


def receipt(blob, *, authorized, wav_sha256, plan_id, revision, token, root, velocity):
    require(authorized is True and type(blob) is bytes and 44 < len(blob) <= audio.LIMIT
            and sha(blob) == wav_sha256, "authorization, size or WAV hash mismatch")
    args = plan_id, revision, token, root, velocity
    binding = bind(*args)
    slot = binding["slot"]
    require(len(blob) == slot["wav_bytes"], "wrong planned WAV length")
    x, rate, bits, digest = audio.decode(blob)
    channels = x.shape[1]
    require((rate, bits, channels) == (binding["rate"], binding["bits"], binding["channels"])
            and len(x) == slot["frames"] and len(x)*channels*bits//8 == slot["pcm_bytes"],
            "wrong format or frame count")
    packed = np.frombuffer(blob, dtype=np.uint8, offset=44, count=slot["pcm_bytes"])
    packed = packed.reshape(len(x), channels, bits//8)
    rows, reasons = [], []
    if len(x) < rate or not 24 <= root <= 96:
        reasons.append("outside_diagnostic_profile")
    else:
        for side, signal in enumerate(x.T):
            row, issue = measure(signal, rate, root, side)
            row.update(channel=("mono" if channels == 1 else ("left", "right")[side]),
                       pcm_sha256=sha(packed[:, side, :].tobytes()))
            rows.append(row)
            if issue:
                reasons.append(issue)
        if channels == 2 and not reasons:
            left, right = rows
            if (abs(right["amplitude"]/left["amplitude"]-.70) > .001 or
                    abs(left["cents"]-right["cents"]) > 3 or
                    pcm.rms(x.mean(axis=1)) < .5*pcm.rms(x)):
                reasons.append("stereo_identity")
    uncertain = {"weak_or_uncertain_period", "outside_diagnostic_profile"}
    status = ("diagnostic_match" if not reasons else
              "uncertain" if set(reasons) <= uncertain else "rejected")
    report = dict(pcm.policy(), binding=binding, wav_sha256=wav_sha256, pcm_sha256=digest,
                  declared_root=root, declared_velocity=velocity, frames=len(x), per_channel=rows,
                  profile="fixed-phase-decay/1", status=status, reasons=sorted(set(reasons)),
                  assignment_authorized=False, captured=False, freshness_verified=False)
    report["schema"] = SCHEMA
    require(bind(*args) == binding, "stale during measurement")
    return canonical(dict(report=report, receipt_sha256=sha(canonical(report))))


def verify(saved, blob, **kwargs):
    require(type(saved) is bytes and len(saved) <= 16384 and
            saved == receipt(blob, **kwargs), "changed or stale receipt")
    return session.parse(saved)["report"]["status"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--authorized", action="store_true", required=True)
    for key in ("plan-id", "revision", "token", "wav-sha256"):
        parser.add_argument("--"+key, required=True)
    for key in ("root", "velocity"):
        parser.add_argument("--"+key, required=True, type=int)
    args = vars(parser.parse_args())
    try:
        data = receipt(sys.stdin.buffer.read(audio.LIMIT+1), **args)
        sys.stdout.buffer.write(data)
        return 0 if session.parse(data)["report"]["status"] == "diagnostic_match" else 1
    except (ValueError, OSError, RecursionError, OverflowError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
