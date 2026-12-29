# SoundMondo Bridge | offline audio experiment | source signature: smbridge-sound-match-v1
"""Compare aligned, one-second synthetic probes at a fixed gate and sample rate."""
import json

import numpy as np


RATE = 16000
FRAME = 160
GATE = 60  # 10 ms frames
F0 = 400


def features(samples):
    """Accept normalized floating point stereo PCM, with known onset at zero."""
    x = np.asarray(samples)
    if x.shape != (RATE, 2) or x.dtype.kind != "f":
        raise ValueError("expected one second of stereo float PCM at 16 kHz")
    return aligned_features(x, RATE, GATE, F0)


def block_rms(x, frame, *, partial=False):
    """Include a final short block at its actual length only on explicit request."""
    remainder = len(x) % frame if partial else 0
    full = x[:len(x) - remainder]
    values = np.sqrt(np.mean(full.reshape(-1, frame, 2)**2, axis=(1, 2)))
    if remainder:
        values = np.append(values, np.sqrt(np.mean(x[-remainder:]**2)))
    return values


def aligned_features(x, rate, gate, f0, *, partial=False):
    """Validated stereo input at onset, with gate in 10 ms frames."""
    frame = rate // 100
    window = 5 * frame
    x = x.astype(float)
    peak = np.max(np.abs(x))
    if not np.isfinite(peak) or not 0 < peak <= 1:
        raise ValueError("silent, nonfinite or out-of-range PCM")

    rms = np.sqrt(np.mean(x**2))
    if rms < 1e-5:
        raise ValueError("insufficient energy")
    envelope = block_rms(x, frame, partial=partial)
    envelope /= envelope.max()

    # Average channel powers, preserving energy even for opposite polarities.
    windows = np.lib.stride_tricks.sliding_window_view(x, window, axis=0)[::frame]
    power = np.mean(abs(np.fft.rfft(windows * np.hanning(window)))**2, axis=1)
    if power.sum() == 0:
        raise ValueError("no energy inside analysis windows")
    power /= power.sum()
    spectrum = power.sum(axis=0)
    hz = np.fft.rfftfreq(window, 1 / rate)
    fundamental = spectrum[abs(hz - f0) <= 20].sum()
    harmonics = spectrum[(hz > f0 + 20) & (abs(hz - f0 * np.rint(hz / f0)) <= 20)].sum()
    flags = []
    if peak >= .999:
        flags.append("near_full_scale")
    if fundamental < .1:
        flags.append("weak_expected_fundamental")
    if envelope[-1] > .05:
        flags.append("tail_at_boundary")
    above = np.flatnonzero(envelope[gate:] >= .1)
    return {
        "rms_dbfs": 20 * np.log10(rms),
        "peak_dbfs": 20 * np.log10(peak),
        "crest_db": 20 * np.log10(peak / rms),
        "attack90_ms": int(np.argmax(envelope >= .9)) * 10,
        "tail_above_minus20_ms": int(above[-1] + 1) * 10 if above.size else 0,
        "centroid_hz": spectrum @ hz,
        "upper_harmonic_power_share": harmonics,
        "side_power_share": np.mean(((x[:, 0] - x[:, 1]) / 2)**2) / rms**2,
        "flags": flags,
        "envelope": envelope,
        "power": power,
    }


def distances(a, b):
    """Lower is closer. Keep absolute gain separate from normalized shape."""
    delta = a["power"] - b["power"]
    return {
        "level_db": abs(a["rms_dbfs"] - b["rms_dbfs"]),
        "envelope": np.mean(abs(a["envelope"] - b["envelope"])),
        "spectrum": .5 * abs(delta.sum(axis=0)).sum(),
        "time_frequency": .5 * abs(delta).sum(),
        "stereo": abs(a["side_power_share"] - b["side_power_share"]),
    }


def probe(gain=.4, harmonic=0., attack=.02, release=.12, right=1.):
    t = np.arange(RATE) / RATE
    phase = 2 * np.pi * F0 * t
    env = np.clip(np.minimum(t / attack, 1 - (t - GATE / 100) / release), 0, 1)
    signal = gain * env * (np.sin(phase) + harmonic * np.sin(3 * phase))
    return np.column_stack((signal, signal * right))


def demo():
    reference = features(probe())
    cases = {
        "identical": probe(),
        "half_gain": probe(gain=.2),
        "third_harmonic": probe(harmonic=.6),
        "slow_attack": probe(attack=.3),
        "long_release": probe(release=.36),
        "right_at_half": probe(right=.5),
    }
    report = {}
    for name, pcm in cases.items():
        # Hold total RMS fixed when testing changes other than global gain.
        if name not in ("identical", "half_gain"):
            pcm *= 10 ** ((reference["rms_dbfs"] - features(pcm)["rms_dbfs"]) / 20)
        f = features(pcm)
        summary = {k: v for k, v in f.items() if k not in ("envelope", "power")}
        report[name] = dict(summary, distance=distances(reference, f))
    return report


if __name__ == "__main__":
    print(json.dumps(demo(), indent=2, allow_nan=False))
