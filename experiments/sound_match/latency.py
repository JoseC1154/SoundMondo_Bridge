# FILE: experiments/sound_match/latency.py
# SoundMondo Bridge | repeat delay diagnostic | source signature: smbridge-latency-v1
"""Explain a repeat mismatch without changing the raw comparison or gain gates."""
import argparse
import json
from pathlib import Path
import stat

import numpy as np

from compare import LIMIT, RATE, decode, measure
from match import distances

MAX_DELAY = 48
GUARD = 2 * MAX_DELAY
MIN_MARGIN = 1e-8


def shift(x, lag):
    """Positive lags delay x. Never wrap audio around the export boundary."""
    y = np.zeros_like(x)
    if lag >= 0:
        y[lag:] = x[:len(x)-lag]
    else:
        y[:lag] = x[-lag:]
    return y


def locate(a, b):
    """Signed correlation with fixed full-export energy and zero extension."""
    energy = np.sqrt(np.sum(a*a) * np.sum(b*b))
    if not energy:
        raise ValueError("silent channel")
    padded = np.pad(b, GUARD)
    scores = np.array([np.einsum("i,i->", a, padded[i:i+len(a)])
                       for i in range(2 * GUARD + 1)]) / energy
    second, first = np.argsort(scores)[-2:]
    return dict(lag_samples=int(first) - GUARD, correlation=scores[first],
                margin=scores[first] - scores[second])


def metrics(ref, trial):
    a, fa = ref
    b, fb = trial
    d = distances(fa, fb)
    d.pop("level_db")
    return dict(sustain_delta_db=b["sustain_dbfs"] - a["sustain_dbfs"],
                peak_delta_db=b["peak_dbfs"] - a["peak_dbfs"],
                onset_delta_ms=b["onset_ms"] - a["onset_ms"], normalized=d)


def diagnose(a, b):
    ref, trial = measure(a), measure(b)
    raw = metrics(ref, trial)
    report = dict(status="indeterminate", gain_authorized=False, raw=raw)
    if abs(raw["onset_delta_ms"]) > 20 or abs(raw["sustain_delta_db"]) > .5:
        return dict(report, reason="raw_repeat_screen")
    try:
        channels = [locate(a[:, c], b[:, c]) for c in range(2)]
    except ValueError:
        return dict(report, reason="silent_channel")
    report["channels"] = channels
    lag = channels[0]["lag_samples"]
    if any(c["margin"] <= MIN_MARGIN for c in channels):
        return dict(report, reason="ambiguous_correlation")
    if channels[1]["lag_samples"] != lag:
        return dict(report, reason="channel_disagreement")
    if abs(lag) > MAX_DELAY:
        return dict(report, reason="outside_search_limit")
    aligned = shift(b, -lag)
    report.update(lag_samples=lag, lag_ms=1000*lag/RATE)
    try:
        report["aligned"] = metrics(ref, measure(aligned))
    except ValueError:
        return dict(report, reason="aligned_screen")
    report["max_abs_residual"] = np.max(abs(aligned - a))
    # Reverse check includes any nonzero samples removed by realignment.
    report["reverse_max_abs_residual"] = np.max(abs(b - shift(a, lag)))
    if report["max_abs_residual"] or report["reverse_max_abs_residual"]:
        return dict(report, reason="residual_or_edge_loss")
    report["status"] = "exact_shift_consistent" if lag else "identical_pcm"
    return report


def analyze(paths):
    seen = set()
    samples = []
    formats = []
    hashes = []
    for path in paths:
        info = path.lstat()
        key = (info.st_dev, info.st_ino)
        if not stat.S_ISREG(info.st_mode) or info.st_size > LIMIT or key in seen:
            raise ValueError("expected two separate bounded regular files")
        seen.add(key)
        with path.open("rb") as stream:
            x, bits, digest = decode(stream.read(LIMIT + 1))
        samples.append(x)
        formats.append(bits)
        hashes.append(digest)
    if formats[0] != formats[1]:
        raise ValueError("format mismatch")
    return dict(diagnose(*samples), pcm_sha256=hashes)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("repeat", type=Path)
    parser.add_argument("--evidence", required=True, choices=("synthetic-test", "user-authorized-render"))
    args = parser.parse_args()
    try:
        report = analyze((args.baseline, args.repeat))
    except (ValueError, OSError) as exc:
        reason = "cannot read input" if isinstance(exc, OSError) else str(exc)
        report = dict(status="invalid", reason=reason, gain_authorized=False)
    print(json.dumps(dict(report, declared_evidence=args.evidence), allow_nan=False, indent=2))
    return {"invalid": 2, "indeterminate": 1}.get(report["status"], 0)


if __name__ == "__main__":
    raise SystemExit(main())
