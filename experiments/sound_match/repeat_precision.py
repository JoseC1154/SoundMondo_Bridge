# FILE: experiments/sound_match/repeat_precision.py
# SoundMondo Bridge | offline repeat precision | source signature: smbridge-repeat-precision-v1
"""Read-only A/A2 context for an existing AF Studio One handoff."""
import argparse
import json
from pathlib import Path

import numpy as np

if __package__:
    from . import daw_handoff as af
    from .compare import STUDIO_FRAMES, decode_studio_one
    from .gain import require
else:
    import daw_handoff as af
    from compare import STUDIO_FRAMES, decode_studio_one
    from gain import require


def _rank(x):
    # Consecutive positive binary32 encodings increase by one. Mirror about
    # zero in int64 so both signed zeros have rank zero, including in tails.
    magnitude = np.abs(x).view(np.uint32).astype(np.int64)
    return np.where(x < 0, -magnitude, magnitude)


def residual(a, repeat):
    for x in (a, repeat):
        require(x.dtype == np.float32 and x.shape == (STUDIO_FRAMES, 2)
                and np.isfinite(x).all() and float(np.max(abs(x))) < 10 ** (-1 / 20),
                "invalid float32 repeat")
    steps = abs(_rank(a) - _rank(repeat))
    require(steps.any(), "duplicate repeat")
    x, y = a.astype(float), repeat.astype(float)
    delta = x - y
    peak = float(np.max(abs(delta)))
    rms = float(np.sqrt(np.mean(delta**2)))
    signal = float(np.sqrt(np.mean(x**2)))
    require(signal > 0, "empty baseline")
    epsilon = 2.0**-23
    outside = int(np.count_nonzero(steps > 1))
    small = outside == 0 and rms <= epsilon * signal
    return dict(classification=("precision-scale numerical difference" if small
                                else "unresolved shape or level variation"),
                max_abs_difference=peak, residual_rms=rms, baseline_rms=signal,
                residual_to_baseline_rms=rms / signal, relative_rms_limit=epsilon,
                max_float32_steps=int(steps.max()), changed_samples=int(np.count_nonzero(steps)),
                samples_beyond_one_step=outside)


def advise(directory, baseline, candidate, token):
    receipt = af.measure(directory, baseline, candidate, token, "operator-attested", studio=True)
    original, _ = af.snapshot(directory / "receipt-studio-one-383998.json", 65536)
    require(original == af.canonical(receipt), "receipt mismatch")
    analysis = receipt["analysis"]
    pair = []
    for row in receipt["plan"]["prints"]:
        if row["role"] in ("A", "A2"):
            raw = af.Print(directory / row["file"]).raw
            observed = analysis["passes"][row["role"]]
            require(af.digest(raw) == observed["wav_sha256"], "changed WAV")
            data, bits, pcm = decode_studio_one(raw)
            require(bits == 32 and pcm == observed["pcm_sha256"], "changed PCM")
            pair.append(data.astype(np.float32))
    return dict(schema="repeat-precision/1", status="advisory_only", pair="A/A2",
                receipt_sha256=af.digest(original), plan_sha256=token,
                declared_evidence=analysis["declared_evidence"],
                repeat_quality=analysis["repeat_quality"], warnings=analysis["warnings"],
                strict_shape_deltas=analysis["A2_minus_A"]["normalized"],
                residual=residual(*pair), authenticated=False, fresh_capture_verified=False,
                source_loaded_verified=False, event_timing_verified=False, engine_verified=False,
                auditory_equivalence_verified=False, parameter_change_verified=False,
                gain_authorized=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("directory", "baseline", "candidate"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--attest-manual-prints", action="store_true", required=True)
    args = parser.parse_args()
    try:
        result = advise(args.directory, args.baseline, args.candidate, args.plan_sha256)
    except (ValueError, OSError, RecursionError, OverflowError):
        print(json.dumps(dict(status="rejected", gain_authorized=False,
                              reason="check AF Studio One verification and float32 inputs")))
        return 1
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
