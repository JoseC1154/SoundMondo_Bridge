# FILE: experiments/sample_kitchen/capture_gain.py
"""Read-only common gain arithmetic over whole-take measurement summaries."""
from decimal import Decimal
import json
import math
import sys

from .resources import fields, integer, require, unique
from ..sound_match.gain import bounded_decimal

LIMIT = 32768
POLICY = dict(capture_authorized=False, export_authorized=False, source_authenticated=False,
              signal_quality_verified=False, audio_processed=False, gate_changed=False)


def db(value, low, high):
    """Integer millidecibels prevent float rounding from turning a gap into a fit."""
    require(type(value) in (int,Decimal), "expected numeric dB")
    numerator, denominator = value.as_integer_ratio()
    require(low <= value <= high and 1000 % denominator == 0,
            "dB outside bounds or finer than 0.001")
    return numerator*1000//denominator


def axis(values, count):
    require(type(values) is list and 1 <= len(values) <= count, "check grid size")
    for v in values:
        integer(v,1,127)
    require(values == sorted(set(values)), "duplicate or unordered centers")
    return values


def report(raw):
    require(type(raw) is bytes and 0 < len(raw) <= LIMIT, "expected 1..32768 bytes")
    try:
        job = json.loads(raw.decode(), object_pairs_hook=unique, parse_float=bounded_decimal,
                         parse_constant=bounded_decimal)
    except (ValueError, RecursionError, ArithmeticError):
        raise ValueError("invalid JSON, duplicate field or nonfinite number") from None
    fields(job,"schema source roots strikes floor_dbfs reserve_db trial_db measurements")
    require(job["schema"]=="sk-capture-gain/1" and
            job["source"] in ("synthetic","operator-checked","uncertain"), "unknown profile")
    cells = {(n,v) for n in axis(job["roots"],3) for v in axis(job["strikes"],3)}
    rows = job["measurements"]
    require(type(rows) is list and len(rows)==len(cells), "need every planned strike")
    floor = db(job["floor_dbfs"],-60,-6)
    reserve = db(job["reserve_db"],1,24)
    trial = db(job["trial_db"],-60,60)
    reasons = set()
    if job["source"]=="uncertain":
        reasons.add("uncertain source or routing")
    values = {}
    formats = set()
    for row in rows:
        fields(row,"root velocity setup rate bits frames channels")
        cell = integer(row["root"],1,127),integer(row["velocity"],1,127)
        require(cell in cells,"duplicate or unexpected strike")
        cells.remove(cell)
        setup = integer(row["setup"],1,2**31-1)
        rate = integer(row["rate"],44100,48000)
        bits = integer(row["bits"],16,24)
        frames = integer(row["frames"],rate//5,30*rate)
        channels = row["channels"]
        require(rate in (44100,48000) and bits in (16,24) and type(channels) is list
                and len(channels) in (1,2),"need mono/stereo PCM16/24 at 44100 or 48000")
        formats.add((setup,rate,bits,frames,len(channels)))
        require(len(formats)==1,"mixed setup or format")
        levels = []
        for i,c in enumerate(channels):
            fields(c,"active clipped rms_dbfs peak_dbfs")
            require(type(c["active"]) is bool and type(c["clipped"]) is bool,"unknown activity or clip flag")
            if not c["active"]:
                reasons.add("inactive or silent channel")
            if c["clipped"]:
                reasons.add("reported clipping")
            if c["rms_dbfs"] is None and c["peak_dbfs"] is None:
                require(not c["active"],"missing active levels")
                continue
            rms = db(c["rms_dbfs"],-220,0)
            peak = db(c["peak_dbfs"],-150,0)
            require(0 <= peak-rms <= math.ceil(10000*math.log10(frames))+1
                    and peak >= math.floor(-20000*(bits-1)*math.log10(2)),
                    "inconsistent RMS, peak or PCM depth")
            if peak > -1000:
                reasons.add("less than 1 dB input headroom")
            if rms < -80000 or peak-rms > 30000:
                reasons.add("extreme level or crest factor")
            levels.append(rms)
            values[(*cell,i)] = rms,peak
        if len(levels)==2 and abs(levels[0]-levels[1])>12000:
            reasons.add("large stereo imbalance")
    result = dict(schema="sk-capture-gain-report/1",source=job["source"],setup=setup,
                  rate=rate,bits=bits,frames=frames,channels=len(channels),
                  floor_dbfs=floor/1000,reserve_db=reserve/1000,trial_db=trial/1000,
                  status="withheld",reasons=sorted(reasons),**POLICY)
    if reasons:
        return result
    keys = sorted(values)
    low = floor-min(v[0] for v in values.values())
    high = -reserve-max(v[1] for v in values.values())
    inside = low <= trial <= high
    result.update(status="infeasible" if low>high else "trial_inside" if inside else "trial_outside",
                  minimum_db=low/1000,maximum_db=high/1000,gap_db=max(0,low-high)/1000,
                  measurements=[])
    for root,velocity,i in keys:
        rms,peak = values[root,velocity,i]
        row = dict(root=root,velocity=velocity,channel=("mono" if len(channels)==1 else ("L","R")[i]),
                   rms_dbfs=rms/1000,peak_dbfs=peak/1000,
                   limits_floor=floor-rms==low,limits_peak=-reserve-peak==high)
        if inside:
            row.update(estimated_rms_dbfs=(rms+trial)/1000,estimated_peak_dbfs=(peak+trial)/1000)
        result["measurements"].append(row)
    return result


def main():
    try:
        require(len(sys.argv)==1,"supply one JSON document on stdin")
        result = report(sys.stdin.buffer.read(LIMIT+1))
    except ValueError as exc:
        result = dict(status="invalid",reason=str(exc),**POLICY)
    print(json.dumps(result,allow_nan=False,indent=2))
    return 0 if result["status"]=="trial_inside" else 2 if result["status"]=="invalid" else 1


if __name__=="__main__":
    sys.exit(main())
