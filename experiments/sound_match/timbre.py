# FILE: experiments/sound_match/timbre.py
# SoundMondo Bridge | offline timbre ranking | source signature: smbridge-timbre-v1
"""Fixed-note descriptive constraints only. Read a small job from stdin."""
import hashlib
import json
import os
import stat
import sys
from pathlib import Path

import numpy as np

if __package__:
    from . import compare
    from .match import block_rms, distances
else:
    import compare
    from match import block_rms, distances

RATE, F0 = compare.RATE, compare.F0
LIMITS = {"gain_authorized": False, "write_authorized": False, "source_verified": False,
          "alignment_verified": False, "match_verified": False, "repeatability": "untested"}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def unique(items):
    result = dict(items)
    require(len(result) == len(items), "duplicate field")
    return result


def validate(job):
    require(type(job) is dict and set(job) == {"mode", "evidence", "effects", "matched",
                                              "isolated", "candidates", "prints"}, "invalid job")
    n = job["candidates"]
    require(type(n) is int and 1 <= n <= 4 and job["mode"] in ("standard", "studio")
            and job["evidence"] in ("synthetic", "authorized-local")
            and job["effects"] in ("dry", "wet") and job["matched"] is True
            and job["isolated"] is True, "invalid conditions or missing attestation")
    roles = ["ref"] + [f"c{i+1}" for i in range(n)]
    rows = job["prints"]
    require(type(rows) is list and len(rows) in (len(roles), 2*len(roles)), "missing prints")
    velocities = [80] if len(rows) == len(roles) else [40, 80]
    # Exact typed rows, including order. Never accept paths or free-text identifiers.
    expected = [[role, 60, v, job["effects"]] for role in roles for v in velocities]
    require(rows == expected and all(type(r[1]) is type(r[2]) is int for r in rows),
            "mismatched role, pitch, velocity, order or effects")
    return roles, velocities


def read_print(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= compare.LIMIT, "invalid file")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        require(os.path.samestat(info, os.fstat(f.fileno())), "file changed")
        blob = f.read(compare.LIMIT + 1)
        require(len(blob) == info.st_size and os.path.samestat(info, path.lstat())
                and os.fstat(f.fileno()).st_ctime_ns == info.st_ctime_ns, "file changed")
        return blob


def harmonic_profile(x):
    # Test each audible channel separately so a hard-panned second note cannot cancel.
    held = x[100800:139200]
    hz = np.fft.rfftfreq(len(held), 1/RATE)
    power = abs(np.fft.rfft(held * np.hanning(len(held))[:, None], axis=0))**2
    k = np.rint(hz/F0)
    near = (k >= 1) & (abs(hz - k*F0) <= 4)
    for p in power.T:
        if p.sum() < .001 * power.sum():
            continue
        fundamental = near & (k == 1)
        require(p[fundamental].sum() >= .15*p.sum() and p[near].sum() >= .95*p.sum()
                and abs(hz[fundamental][np.argmax(p[fundamental])] - F0) <= 1.5,
                "ambiguous fundamental or mixed sustain")
    # Also screen changes confined to attack, individual hold slices or tail.
    frames = np.lib.stride_tricks.sliding_window_view(x[93600:], 4800, axis=0)[::2400]
    local = abs(np.fft.rfft(frames*np.hanning(4800)))**2
    bins = np.fft.rfftfreq(4800, 1/RATE)
    order = np.rint(bins/F0)
    mask = (order >= 1) & (abs(bins-order*F0) <= 20)
    total = local.sum(axis=2)
    active = total > total.max()*1e-4
    require(np.all(local[:, :, mask].sum(axis=2)[active] >= .85*total[active]),
            "off-grid energy or mixed transient")
    p = power.sum(axis=1)
    shares = [float(p[near & (k == i)].sum()/p.sum()) for i in range(1, 9)]
    return shares + [float(p[near & (k > 8)].sum()/p.sum())]


def fingerprint(x, studio):
    summary, feature = compare._measure(x, studio)
    # Reject a detached second strike (or a separated echo) and tails louder
    # than the note. Attack timing is meaningful only inside this gate.
    env_all = feature["envelope"]
    active = np.flatnonzero(env_all >= .05)
    require(env_all[:100].max() == 1 and active[0] < 10
            and np.all(env_all[active[0]:active[-1]+1] >= .01),
            "disconnected event, late attack or dominant tail")
    profile = harmonic_profile(x)
    env = feature["envelope"][:100]
    # Energy relative to the maximum 10 ms frame. Retain sign of late vs early.
    late = np.sqrt(np.mean(env[70:]**2))
    early = np.sqrt(np.mean(env[10:40]**2))
    held = block_rms(x[100800:139200], 2400)
    # Remove a log-linear trend before describing residual amplitude movement.
    t = np.arange(len(held))
    level = 20*np.log10(held)
    residual = level - np.polyval(np.polyfit(t, level, 1), t)
    shape = dict(harmonic_shares=profile, upper_to_low_db=10*np.log10(
        max(sum(profile[2:]), 1e-8)/sum(profile[:2])), centroid_hz=feature["centroid_hz"],
        attack90_ms=feature["attack90_ms"], late_minus_early_db=20*np.log10(late/early),
        sustain_fraction=late, movement_db=float(np.std(residual)),
        tail20_ms=feature["tail_above_minus20_ms"], side_share=feature["side_power_share"])
    raw = {k: summary[k] for k in ("sustain_dbfs", "peak_dbfs", "onset_1pct_ms") if k in summary}
    return shape, raw, feature


def differences(a, b):
    x, y = a[0], b[0]
    d = distances(a[2], b[2])
    return dict(harmonics=.5*sum(abs(i-j) for i, j in zip(x["harmonic_shares"], y["harmonic_shares"])),
                spectrum=d["spectrum"], envelope=float(np.mean(abs(
                    a[2]["envelope"][:100]-b[2]["envelope"][:100]))),
                attack=min(1, abs(x["attack90_ms"]-y["attack90_ms"])/250),
                tail=min(1, abs(x["tail20_ms"]-y["tail20_ms"])/1000),
                movement=min(1, abs(x["movement_db"]-y["movement_db"])/6),
                stereo=d["stereo"])


def analyze(job, directory):
    roles, velocities = validate(job)
    studio = job["mode"] == "studio"
    decode = compare.decode_studio_one if studio else compare.decode
    seen, sounds, summaries = set(), {}, {}
    for role in roles:
        sounds[role] = []
        cells = []
        for v in velocities:
            try:
                x, bits, _ = decode(read_print(directory / f"{role}-{v}.wav"))
                require(bits == 32, "expected float32")
                # Numeric duplicates include signed-zero copies.
                x[x == 0] = 0.
                digest = hashlib.sha256(x.tobytes()).digest()
                require(digest not in seen, "duplicate audio")
                seen.add(digest)
                cell = fingerprint(x, studio)
            except ValueError as error:
                raise ValueError(f"{role}-{v}: {error}") from None
            sounds[role].append(cell)
            cells.append(dict(velocity=v, shape=cell[0], raw=cell[1]))
        response = None
        if len(cells) == 2:
            response = dict(held_db=cells[1]["raw"]["sustain_dbfs"]-cells[0]["raw"]["sustain_dbfs"],
                            centroid_hz=cells[1]["shape"]["centroid_hz"]-cells[0]["shape"]["centroid_hz"])
        summaries[role] = dict(cells=cells, velocity_response=response)

    ranking = []
    for role in roles[1:]:
        diffs = [differences(a, b) for a, b in zip(sounds["ref"], sounds[role])]
        scores = [sum(d.values())/len(d) for d in diffs]
        ranking.append(dict(candidate=role, distance=sum(scores)/len(scores),
                            per_velocity=scores, components=diffs))
    ranking.sort(key=lambda item: item["distance"])
    # The same candidate must lead by a clear margin at every declared velocity.
    ambiguous = any(other-best < .01 for item in ranking[1:]
                    for best, other in zip(ranking[0]["per_velocity"], item["per_velocity"]))
    status = "comparison_only" if len(ranking) == 1 else ("ambiguous" if ambiguous else "relative_order")
    return dict(**LIMITS, status=status, confidence="exploratory", declared_evidence=job["evidence"],
                effects=job["effects"], note=60, summaries=summaries, ranking=ranking,
                planner=dict(targets=[c["shape"] for c in summaries["ref"]["cells"]],
                             velocities=velocities, velocity_response=summaries["ref"]["velocity_response"],
                             audition_first=ranking[0]["candidate"] if status == "relative_order" else None))


def main():
    try:
        data = sys.stdin.buffer.read(8193)
        require(len(data) <= 8192, "job too large")
        job = json.loads(data.decode("utf8"), object_pairs_hook=unique)
        result = analyze(job, Path.cwd())
        print(json.dumps(result, allow_nan=False))
        return 0
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError):
        reason = "invalid manifest or unavailable print"
    except ValueError as error:
        reason = str(error)
    print(json.dumps(dict(**LIMITS, status="rejected", reason=reason)))
    return 1


if __name__ == "__main__":
    sys.exit(main())
