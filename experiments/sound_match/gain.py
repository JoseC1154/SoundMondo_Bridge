# FILE: experiments/sound_match/gain.py
# SoundMondo Bridge | offline gain decisions | source signature: smbridge-gain-v1
"""Replay a bounded log of declared measurements. No renderer or parameter writes."""
from decimal import Context, Decimal, InvalidOperation, localcontext
import json
import re
import sys

LIMIT = 8192
TOLERANCE = Decimal("0.1")
SOURCES = ("synthetic-test", "user-authorized-render", "user-authorized-hardware")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fields(obj, keys):
    require(type(obj) is dict and obj.keys() == set(keys.split()), "unexpected schema")


def bounded_decimal(token):
    require(len(token) <= 64, "numeric token too long")
    value = Decimal(token)
    require(value.is_finite() and -40 <= value.as_tuple().exponent <= 40,
            "unsupported decimal scale")
    return value


def number(x, low, high):
    require(type(x) in (int, Decimal, float), "invalid numeric value")
    value = bounded_decimal(str(x))
    require(low <= value <= high, "invalid numeric value")
    return value


def identifier(x):
    require(type(x) is str and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,31}", x),
            "invalid identifier")
    return x


def decide(job):
    # At most 40 fractional places plus two integer digits and small integer products.
    with localcontext(Context(prec=64)):
        return _decide(job)


def _decide(job):
    fields(job, "session evidence parameter target_db peak_limit_dbfs readings")
    session = identifier(job["session"])
    source = job["evidence"]
    require(source in SOURCES and job["parameter"] == "performance_volume", "unsupported scope")
    target = number(job["target_db"], -60, 0)
    limit = number(job["peak_limit_dbfs"], -60, -1)
    rows = job["readings"]
    require(type(rows) is list and 3 <= len(rows) <= 9, "expected 3 to 9 readings")
    seen = set()
    points = {}

    def ingest(row, expected):
        fields(row, "id session evidence volume readback verified clean rms_dbfs peak_dbfs shape")
        key = identifier(row["id"])
        require(key not in seen and row["session"] == session and row["evidence"] == source,
                "duplicate reading or mixed session")
        seen.add(key)
        require(row["verified"] is True and row["clean"] is True, "unverified or compromised")
        for field in ("volume", "readback"):
            require(type(row[field]) is int and row[field] == expected, "unexpected volume or readback")
        rms = number(row["rms_dbfs"], -60, limit)
        peak = number(row["peak_dbfs"], rms, limit)
        number(row["shape"], 0, 0 if len(seen) == 1 else (Decimal("1e-10") if len(seen) == 2 else Decimal(".001")))
        if points:
            ref = points[127]
            require(abs((peak - rms) - (ref[1] - ref[0])) <= TOLERANCE, "crest changed")
        if expected < 127:
            require(rms < repeat and peak < repeat_peak, "inconsistent with repeat")
        if expected in points:
            require(all(abs(a-b) <= Decimal(".05") for a, b in zip(points[expected], (rms, peak))),
                    "baseline drift")
        else:
            for volume, (r, p) in points.items():
                require((expected-volume)*(rms-r) > 0 and (expected-volume)*(peak-p) > 0,
                        "nonmonotonic observation")
            points[expected] = (rms, peak)
        return rms, peak

    ref, top = ingest(rows[0], 127)
    repeat, repeat_peak = ingest(rows[1], 127)
    drift = max(abs(ref - repeat), abs(top - repeat_peak))
    bottom, _ = ingest(rows[2], 63)
    require(bottom - ref <= target <= 0, "target outside measured bracket")
    lo, hi = 63, 127
    used = 0
    while True:
        result = dict(session=session, declared_evidence=source, independently_verified=False,
                      bracket=[lo, hi], intermediate_count=used)
        # Check every observed neighbor, even if the latest update discarded it.
        ordered = [points[v] for v in sorted(points)]
        gaps = list(zip(ordered, ordered[1:]))
        gaps.append((ordered[-2], (repeat, repeat_peak)))
        if any(min(b[0] - a[0], b[1] - a[1]) <= drift for a, b in gaps):
            require(len(rows) == 3 + used, "readings after ambiguous observation")
            return dict(result, status="indeterminate", reason="within_repeat_variation")
        closest = min((lo, hi), key=lambda v: abs(points[v][0] - ref - target))
        delta = points[closest][0] - ref
        if abs(delta - target) <= TOLERANCE or hi - lo == 1:
            require(len(rows) == 3 + used, "readings after stop")
            if abs(delta - target) <= TOLERANCE:
                return dict(result, status="observed_in_tolerance", volume=closest,
                            observed_delta_db=float(delta), headroom_db=float(-points[closest][1]))
            return dict(result, status="unresolved")
        mid = (lo + hi) // 2
        require(used < 6, "candidate budget exhausted")
        if len(rows) == 3 + used:
            return dict(result, status="needs_render_and_readback", proposed_volume=mid)
        rms, _ = ingest(rows[3 + used], mid)
        used += 1
        if rms - ref < target:
            lo = mid
        else:
            hi = mid


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def run(raw):
    try:
        require(len(raw) <= LIMIT, "input too large")
        return decide(json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                                 parse_float=bounded_decimal, parse_constant=bounded_decimal))
    except (UnicodeError, json.JSONDecodeError, RecursionError, InvalidOperation):
        return dict(status="invalid", error="invalid JSON")
    except ValueError as exc:
        return dict(status="invalid", error=str(exc))


if __name__ == "__main__":
    report = run(sys.stdin.buffer.read(LIMIT + 1))
    print(json.dumps(report, allow_nan=False))
    sys.exit(2 if report["status"] == "invalid" else 0)
