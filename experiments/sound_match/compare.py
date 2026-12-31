# FILE: experiments/sound_match/compare.py
# SoundMondo Bridge | render comparison | source signature: smbridge-render-comparison-v1
"""Local, fixed-protocol comparison of authorized single-note WAV prints."""
import argparse
import hashlib
import json
from pathlib import Path
import stat
import struct
import sys

import numpy as np

if __package__:
    from .match import aligned_features, block_rms, distances
else:
    from match import aligned_features, block_rms, distances

RATE = 48000
FRAMES = 8 * RATE
STUDIO_FRAMES = 383998
LIMIT = 4 * 1024 * 1024
F0 = 440 * 2 ** (-9 / 12)
PROTOCOL = dict(note=60, velocity=80, sustain_pedal=False, start_ms=2000,
                end_ms=3000, duration_ms=8000, rate=RATE, channels=2)


def decode(blob):
    return _decode(blob, False)


def decode_studio_one(blob):
    return _decode(blob, True)


def _decode(blob, studio, *, expected_rate=RATE):
    """Parse a bounded RIFF subset. Allow ordinary metadata with word padding."""
    if type(expected_rate) is not int or expected_rate not in (44100, RATE) or (studio and expected_rate != RATE):
        raise ValueError("unsupported capture rate")
    if (len(blob) < 12 or len(blob) > LIMIT or blob[:4] != b"RIFF"
            or blob[8:12] != b"WAVE" or int.from_bytes(blob[4:8], "little") != len(blob)-8):
        raise ValueError("invalid RIFF/WAVE or size")
    offset = 12
    fmt = data = fact = None
    for _ in range(128):
        if offset == len(blob):
            break
        if offset + 8 > len(blob):
            raise ValueError("short chunk header")
        tag, size = struct.unpack_from("<4sI", blob, offset)
        start = offset + 8
        offset = start + size + size % 2
        if offset > len(blob):
            raise ValueError("truncated chunk")
        if tag == b"fmt ":
            if fmt or size not in (16, 18) or (size == 18 and blob[start+16:offset] != b"\0\0"):
                raise ValueError("duplicate or unsupported format")
            fmt = struct.unpack_from("<HHIIHH", blob, start)
        elif studio and tag == b"fact":
            if fact is not None or size != 4:
                raise ValueError("expected one four-byte fact")
            fact = struct.unpack_from("<I", blob, start)[0]
        elif tag in (b"fact", b"LIST") and size < 4:
            raise ValueError("short fact or LIST chunk")
        elif tag == b"data":
            if not fmt or data is not None:
                raise ValueError("missing format or multiple audio chunks")
            data = blob[start:start+size]
    if offset != len(blob) or not fmt or not data:
        raise ValueError("invalid chunk inventory")
    tag, channels, rate, byte_rate, align, bits = fmt
    if (tag, bits) not in ((1, 16), (1, 24), (3, 32)):
        raise ValueError("expected PCM16, PCM24 or IEEE float32")
    frames = STUDIO_FRAMES if studio else 8 * expected_rate
    if studio and ((tag, bits) != (3, 32) or fact != frames):
        raise ValueError("expected Studio One float32 and matching fact count")
    if (channels != 2 or rate != expected_rate or align != bits // 4 or
            byte_rate != expected_rate * align or len(data) != frames * align):
        label = "48 kHz" if expected_rate == RATE else "44.1 kHz"
        raise ValueError(f"expected {frames} frames, stereo {label} and consistent PCM sizes")
    if bits == 24:
        octets = np.frombuffer(data, 'u1').reshape(-1, 3).astype(np.int32)
        raw = octets @ [1, 256, 65536]
        samples = ((raw ^ 8388608) - 8388608) / 8388608
    elif bits == 16:
        samples = np.frombuffer(data, '<i2') / 32768
    else:
        samples = np.frombuffer(data, '<f4').astype(float)
    return samples.reshape(-1, 2), bits, hashlib.sha256(data).hexdigest()


def db(value):
    return 20 * np.log10(value) if value else None


def check_note_window(x, peak, blocks, rms, *, rate=RATE):
    """Signal sanity check only. The actual MIDI events cannot be inferred."""
    onset = int(np.argmax(np.max(abs(x), axis=1) >= .01 * peak))
    if not 2 * rate <= onset <= 2 * rate + rate // 50 or blocks[299] < .1 * rms:
        raise ValueError("unexpected onset or early release")
    return onset


def check_standard_window(blob):
    x, _bits, _hash = decode(blob)
    blocks = block_rms(x, RATE // 100)
    check_note_window(x, np.max(abs(x)), blocks, np.sqrt(np.mean(blocks[210:290]**2)))


def measure(x):
    return _measure(x, False)


def _measure(x, studio, *, rate=RATE):
    if x.shape != (STUDIO_FRAMES if studio else 8 * rate, 2):
        raise ValueError("unexpected recording length")
    peak = np.max(abs(x))
    if not np.isfinite(peak) or peak >= 10 ** (-1 / 20):
        raise ValueError("nonfinite samples or insufficient headroom (peak must be below -1 dBFS)")
    blocks = block_rms(x, rate // 100, partial=studio)
    sustain = blocks[210:290]
    rms = np.sqrt(np.mean(sustain**2))
    noise = np.sqrt(np.mean(blocks[:200]**2))
    if rms < .001:
        raise ValueError("silent or sustain below -60 dBFS")
    if noise * 10**1.5 > rms or blocks[:200].max() > .1 * rms:
        raise ValueError("noisy pre-roll or early onset")
    if blocks[210:299].min() < .1 * rms:
        raise ValueError("sustain dropout")
    if blocks[-10:].max() > .01 * rms:
        raise ValueError("unfinished release")
    if studio:
        # Also check the exact final 100 ms, including the two earlier frames.
        if block_rms(x[-rate//10:], rate//100).max() > .01 * rms:
            raise ValueError("unfinished final 100 ms")
        onset = check_note_window(x, peak, blocks, rms, rate=rate)
    # A narrow sanity check for the expected diagnostic fundamental.
    held = x[21 * rate // 10:29 * rate // 10]
    power = np.sum(abs(np.fft.rfft(held * np.hanning(len(held))[:, None], axis=0))**2, axis=1)
    band = abs(np.fft.rfftfreq(len(held), 1/rate) - F0) <= 4
    if power[band].sum() < .05 * power.sum():
        raise ValueError("insufficient energy near note 60")
    f = aligned_features(x[2*rate:], rate, 100, F0, partial=studio)
    summary = {k: v for k, v in f.items() if k not in ("power", "envelope")}
    summary.update(peak_dbfs=db(peak), headroom_db=-db(peak), sustain_dbfs=db(rms),
                   preroll_dbfs=db(noise), onset_ms=int(np.argmax(blocks >= rms * .1)) * 10)
    if studio:
        summary.update(actual_frames=len(x), fact_frames=len(x), actual_seconds=len(x)/rate,
                       final_block_frames=len(x) % (rate//100), onset_1pct_ms=onset*1000/rate)
    return summary, f


def compare(paths, evidence):
    return _compare(paths, evidence, False)


def compare_studio_one(paths, evidence):
    if evidence != "operator-attested" or len(paths) != 3:
        raise ValueError("three operator-attested Studio One prints required")
    return _compare(paths, evidence, True)


def _compare(paths, evidence, studio, *, rate=RATE):
    report = dict(status="invalid", declared_evidence=evidence, assumed_protocol=dict(PROTOCOL, rate=rate),
                  repeat_quality="unassessed", warnings=[],
                  engine_verified=False, hardware_verified=False, parameter_change_verified=False,
                  programmatic_control_verified=False, passes={})
    if len(paths) not in (2, 3):
        return dict(report, error="expected A, B and optional A2")
    if studio:
        report.update(mode="studio-one-383998/1", declared_frames=FRAMES, declared_seconds=8,
                      spectral_windows="complete-only")
    identities = set()
    baseline = None
    for label, path in zip(("A", "B", "A2"), paths, strict=False):
        try:
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_size > LIMIT:
                raise ValueError("expected regular WAV up to 4 MiB")
            identity = (info.st_dev, info.st_ino)
            if identity in identities:
                raise ValueError("use separate exports for every pass")
            identities.add(identity)
            with path.open("rb") as handle:
                x, bits, digest = _decode(handle.read(LIMIT + 1), studio, expected_rate=rate)
            if baseline is not None and bits != report["bits"]:
                raise ValueError("format differs from baseline")
            summary, f = _measure(x, studio, rate=rate)
            report["bits"] = bits
            report["passes"][label] = dict(summary, pcm_sha256=digest)
            if baseline is None:
                baseline = f
                continue
            a = report["passes"]["A"]
            offset = summary["onset_ms"] - a["onset_ms"]
            if abs(offset) > 20:
                raise ValueError("onsets differ by more than 20 ms")
            shape = distances(baseline, f)
            full_level = shape.pop("level_db")
            delta = dict(absolute_post_onset_level_db=full_level,
                         sustain_db=summary["sustain_dbfs"] - a["sustain_dbfs"],
                         peak_db=summary["peak_dbfs"] - a["peak_dbfs"],
                         onset_ms=offset, normalized=shape)
            report[label + "_minus_A"] = delta
            if label == "A2" and abs(delta["sustain_db"]) > .5:
                raise ValueError("repeat baseline drift exceeds 0.5 dB")
        except (ValueError, OSError) as exc:
            report["error"] = label + ": " + ("cannot read input" if isinstance(exc, OSError) else str(exc))
            return report
    report["status"] = "comparable"
    report["repeat_control"] = "measured" if "A2" in report["passes"] else "missing"
    if "A2_minus_A" in report:
        # Numerical tolerance only. A single repeat cannot establish reproducibility.
        shape = report["A2_minus_A"]["normalized"]
        changed = [name for name, value in shape.items() if value > 1e-10]
        report["repeat_quality"] = "indeterminate" if changed else "no_shape_delta_detected"
        if changed:
            report["warnings"].append(
                "Baseline repeat differs in " + ", ".join(changed)
                + ". Review A2_minus_A before interpreting B. Repeatability is unverified.")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("changed", type=Path)
    parser.add_argument("--repeat", type=Path, help="independent unchanged baseline A2")
    parser.add_argument("--evidence", choices=("synthetic-test", "user-authorized-render"), required=True)
    args = parser.parse_args()
    paths = [args.baseline, args.changed]
    if args.repeat:
        paths.append(args.repeat)
    result = compare(paths, args.evidence)
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result["status"] == "comparable" else 2


if __name__ == "__main__":
    sys.exit(main())
