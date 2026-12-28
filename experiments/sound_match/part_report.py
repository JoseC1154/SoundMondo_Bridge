# FILE: experiments/sound_match/part_report.py
# SoundMondo Bridge | offline layer measurements | source signature: smbridge-part-report-v1
"""Measure matched solo and full renders in a trusted local export directory."""
import argparse
import json
from pathlib import Path
import stat

import numpy as np

from compare import LIMIT, PROTOCOL, RATE, db, decode
from gain import unique

STEP = 10
ON = PROTOCOL["start_ms"] // STEP
OFF = PROTOCOL["end_ms"] // STEP
SIDES = ("stock", "candidate")


def read(path, cap):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > cap:
        raise ValueError
    with path.open("rb") as stream:
        data = stream.read(cap + 1)
    if len(data) > cap:
        raise ValueError
    return data, (info.st_dev, info.st_ino)


def manifest(directory):
    data, _ = read(directory / "report.json", 16384)
    job = json.loads(data.decode("utf8"), object_pairs_hook=unique)
    if type(job) is not dict or set(job) != {"parts", "evidence", *SIDES}:
        raise ValueError
    if job["evidence"] not in ("synthetic-test", "user-authorized-render"):
        raise ValueError
    parts = job["parts"]
    if (type(parts) is not list or not 1 <= len(parts) <= 16
            or any(type(i) is not int or not 1 <= i <= 16 for i in parts)
            or len(set(parts)) != len(parts)):
        raise ValueError
    for side in SIDES:
        meta = job[side]
        if type(meta) is not dict or set(meta) != {*PROTOCOL, "setup"}:
            raise ValueError
        for key, value in PROTOCOL.items():
            if type(meta[key]) is not type(value):
                raise ValueError
            if key in ("note", "velocity"):
                if not int(key == "velocity") <= meta[key] <= 127:
                    raise ValueError
            elif meta[key] != value:
                raise ValueError
        if type(meta["setup"]) is not int or not 1 <= meta["setup"] <= 9999:
            raise ValueError
    if job["stock"] != job["candidate"]:
        raise ValueError
    return job


def measure_layer(x, bits):
    if not np.isfinite(x).all():
        raise ValueError
    peak = np.max(abs(x))
    blocks = np.sqrt(np.mean(x.reshape(-1, RATE // 100, 2)**2, axis=(1, 2)))
    held = blocks[ON:OFF]
    top = held.max()
    flags = []
    rail = 1 if bits == 32 else 1 - 2**(1-bits)
    if peak >= rail:
        flags.append("at_or_over_rail")
    if peak >= 10**(-1/20):
        flags.append("insufficient_headroom")
    if top < .001:
        flags.append("silent_or_weak_hold")
    if blocks[:ON].max() >= .01 * top and blocks[:ON].max() > 0:
        flags.append("early_or_noisy")
    onset = attack = release = None
    active = None
    if top >= .001 and blocks[:ON].max() < .01 * top:
        first = int(np.argmax(held >= .1 * top))
        onset = STEP * first
        attack = STEP * (int(np.argmax(held >= .9 * top)) - first)
        active = blocks[ON:] >= .01 * top
        if active[-10:].any():
            flags.append("open_tail")
        else:
            tail = np.flatnonzero(active[OFF-ON:])
            release = STEP * (int(tail[-1]) + 1) if tail.size else 0
    else:
        flags.append("uncertain_timing")
    return dict(hold_rms_dbfs=db(np.sqrt(np.mean(held**2))),
                window_rms_dbfs=db(np.sqrt(np.mean(blocks[ON:]**2))),
                peak_dbfs=db(peak), headroom_db=-db(peak) if peak else None,
                onset_ms=onset, attack_ms=attack, release_ms=release,
                flags=flags), active


def report(directory):
    job = manifest(directory)
    rows = {}
    seen = set()
    bits = None
    masks = {side: [] for side in SIDES}
    warnings = []
    for label in [f"part{i}" for i in job["parts"]] + ["performance"]:
        pair = rows[label] = {}
        for side in SIDES:
            try:
                raw, identity = read(directory / f"{side}-{label}.wav", LIMIT)
            except FileNotFoundError:
                pair[side] = None
                warnings.append(f"{label}.{side}.missing")
                continue
            if identity in seen:
                raise ValueError
            seen.add(identity)
            x, width, _ = decode(raw)
            if bits is not None and bits != width:
                raise ValueError
            bits = width
            row, mask = measure_layer(x, bits)
            pair[side] = row
            warnings.extend(f"{label}.{side}.{flag}" for flag in row["flags"])
            if label != "performance" and mask is not None:
                masks[side].append(mask)
        a, b = pair["stock"], pair["candidate"]
        pair["candidate_minus_stock"] = None
        if a and b:
            pair["candidate_minus_stock"] = {
                k: b[k] - a[k] if a[k] is not None and b[k] is not None else None
                for k in a if k != "flags"}
            for key in ("hold_rms_dbfs", "window_rms_dbfs"):
                delta = pair["candidate_minus_stock"][key]
                if delta is not None and abs(delta) > 3:
                    warnings.append(f"{label}.{key}.level_difference")
            for key in ("onset_ms", "attack_ms", "release_ms"):
                delta = pair["candidate_minus_stock"][key]
                if delta is not None and delta > 20:
                    warnings.append(f"{label}.{key}.later_or_longer")
    overlap = {}
    for side, signals in masks.items():
        overlap[side] = None
        if len(signals) == len(job["parts"]):
            counts = np.sum(signals, axis=0)
            overlap[side] = dict(max_concurrent=int(counts.max()),
                                 multi_ms=STEP * int(np.sum(counts >= 2)),
                                 multi_tail_ms=STEP * int(np.sum(counts[OFF-ON:] >= 2)))
    if all(overlap.values()):
        a, b = overlap["stock"], overlap["candidate"]
        if (b["max_concurrent"] > a["max_concurrent"]
                or any(b[k] - a[k] > 20 for k in ("multi_ms", "multi_tail_ms"))):
            warnings.append("increased_solo_overlap")
    else:
        warnings.append("unknown_overlap")
    return dict(status="review" if warnings else "measured", declared=job, bits=bits,
                rows=rows, solo_overlap=overlap, warnings=warnings,
                performance_levels="mix_dependent", repeatability="unassessed",
                gain_authorized=False, musical_quality="unassessed", source_verified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    try:
        result = report(parser.parse_args().directory)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, RecursionError):
        print('{"status":"invalid","error":"check manifest and separate matched WAV exports"}')
        return 2
    return 0 if result["status"] == "measured" else 1


if __name__ == "__main__":
    raise SystemExit(main())
