# FILE: experiments/sample_kitchen/loop_advisory.py
"""Conservative, local sustain-loop review for plain PCM. No loop tags or playback."""
import argparse
import math
import os
from pathlib import Path
import struct
import sys
import tempfile

import numpy as np

from .capture_validation import levels, rms
from .diagnostic_worker import private, sync
from .moss import canonical, read, require, sha, trusted


LIMIT = 44 + 30*48000*6
HEADER = struct.Struct("<4sI8sIHHIIHH4sI")


def decode(raw):
    require(type(raw) is bytes and 44 < len(raw) <= LIMIT, "WAV size")
    _, _, _, _, _, ch, rate, _, stride, bits, _, size = HEADER.unpack_from(raw)
    require(rate in (44100, 48000) and bits in (16, 24) and ch in (1, 2)
            and stride == ch*bits//8 and size % stride == 0 and 0 < size <= 30*rate*stride
            and len(raw) == 44+size+(size & 1) and (not size % 2 or raw[-1] == 0)
            and raw[:44] == HEADER.pack(b"RIFF", len(raw)-8, b"WAVEfmt ", 16, 1,
                                         ch, rate, rate*stride, stride, bits, b"data", size),
            "expected plain mono/stereo PCM16/24, 44100/48000 Hz, up to 30 s")
    pcm = memoryview(raw)[44:44+size]
    if bits == 16:
        x = np.frombuffer(pcm, "<i2") / 32768
    else:
        u = np.frombuffer(pcm, "u1").reshape(-1, 3)
        words = u[:, 2].view("i1").astype(np.int32)
        words <<= 8
        words += u[:, 1]
        words <<= 8
        words += u[:, 0]
        x = words / 8388608
    return x.reshape(-1, ch), rate, bits, sha(pcm)


def encode(segment, bits):
    words = np.rint(segment * (1 << (bits-1)))
    require(np.max(np.abs(words)) < (1 << (bits-1)), "unsafe output")
    if bits == 16:
        return words.astype("<i2").tobytes()
    return words.astype("<i4").view("u1").reshape(-1, 4)[:, :3].tobytes()


def similarity(x, y):
    return float(np.mean(x*y)) / max(1e-20, rms(x)*rms(y))


def period(x, rate):
    # First strong local recurrence, overlap energy corrected. No MIDI prior.
    y = x[:rate//2]
    lo, hi = rate//1200, rate//25
    n = 1 << (2*len(y)-1).bit_length()
    dot = np.fft.irfft(abs(np.fft.rfft(y, n))**2, n)[:hi+2]
    e = np.r_[0., np.cumsum(y*y)]
    lag = np.arange(len(dot))
    corr = dot / np.maximum(1e-20, np.sqrt(e[len(y)-lag]*(e[-1]-e[lag])))
    peaks = np.flatnonzero((corr[1:-1] > corr[:-2]) & (corr[1:-1] >= corr[2:])
                           & (corr[1:-1] >= .98)) + 1
    if not len(peaks) or peaks[0] < lo:
        return None
    k = int(peaks[0])
    a, b, c = corr[k-1:k+2]
    return float(k + .5*(a-c)/(a-2*b+c))


def screen(x, rate):
    power = rms(x)
    if power < .001:
        return None, "quiet_or_silent"
    if abs(float(np.mean(x))) > .05*power:
        return None, "dc_or_unstable"
    if np.max(abs(x)) > 4*power or np.max(abs(np.diff(x))) > .6*power:
        return None, "sharp_transient"
    width = 15*rate//100
    energy = [rms(x[i:i+width]) for i in range(0, len(x)-width+1, width//2)]
    energy.append(rms(x[-width:]))
    if min(energy) < .90*max(energy):
        return None, "decay_or_unsteady"
    p = period(x, rate)
    if p is None:
        return None, "weak_periodicity"
    for cycles in (1, 5):
        lag = p*cycles
        i, fraction = int(lag), lag % 1
        residual = x[:-i-1] - ((1-fraction)*x[i:-1] + fraction*x[i+1:])
        # Every sample and every 20 ms block, including the final partial block.
        width = rate//50
        blocks = residual[:len(residual)//width*width].reshape(-1, width)
        worst = max(float(np.sqrt(np.mean(blocks**2, axis=1)).max()), rms(residual[-width:]))
        if np.max(abs(residual)) > .22*power or worst > .045*power:
            return None, "transient_or_unstable_period"
    return p, None


def seam(x, a, b, w):
    # Compare the wrap with the natural continuation and its first difference.
    left, right = x[a-w:a+w], x[b-w:b+w]
    delta = x[a]-x[b]
    slope = (x[a+1]-x[a])-(x[b+1]-x[b])
    return dict(value_error_fs=float(delta), slope_error_fs=float(slope),
                wrap_step_fs=float(x[a]-x[b-1]), similarity=similarity(left, right),
                relative_error=rms(left-right)/rms(right),
                level_delta_db=20*math.log10(rms(left)/rms(right)))


def analyze(raw, start, stop, *, authorized):
    require(authorized is True, "authorization required")
    x, rate, bits, pcm = decode(raw)
    require(type(start) is int and type(stop) is int and 0 <= start < stop <= len(x)
            and stop-start <= 4*rate, "select at most four seconds inside the sustain")
    report = dict(schema="sk-loop/1", source_sha256=sha(raw), pcm_sha256=pcm,
                  frames=len(x), channels=x.shape[1], bits=bits, rate=rate,
                  sustain=[start, stop], window_radius=rate//25,
                  levels=[levels(y) for y in x.T], reasons=[], candidates=[],
                  status="withheld", normalization=False, loop_inserted=False,
                  source_authenticated=False, audition_required=True)
    reasons = report["reasons"]
    if stop-start < 3*rate//5:
        reasons.append("short_sustain")
    if any(np.max(np.abs(y)) >= .999 for y in x.T):
        reasons.append("clipped_or_near_rail")
    if reasons:
        return report
    body = x[start:stop]
    checks = [screen(y, rate) for y in body.T]
    reasons.extend(sorted({reason for _, reason in checks if reason}))
    periods = report["period_frames"] = [p for p, _ in checks]
    if len(periods) == 2:
        report["stereo_similarity"] = similarity(*body.T)
        width = rate//10
        starts = [*range(0, len(body)-width+1, width//2), len(body)-width]
        report["minimum_stereo_similarity"] = min(similarity(*body[i:i+width].T) for i in starts)
        if report["minimum_stereo_similarity"] < .5:
            reasons.append("phase_or_channel_disagreement")
        if all(periods) and max(periods)/min(periods) > 1.0005:
            reasons.append("period_disagreement")
    if reasons:
        return report
    p = sum(periods)/len(periods)
    w = report["window_radius"]
    # Keep both crossfade neighborhoods and a clean margin inside the sustain.
    a = start + rate//10
    for fraction in (.45, .62, .79):
        b = a + round(round(len(body)*fraction/p)*p)
        if b+w > stop or a+w > b-w:
            continue
        rows = [seam(y, a, b, w) for y in x.T]
        if all(r["similarity"] >= .995 and r["relative_error"] <= .10
               and abs(r["level_delta_db"]) <= .5 for r in rows):
            report["candidates"].append(dict(start=a, end_exclusive=b, channels=rows))
    if report["candidates"]:
        report["status"] = "review_only"
        report["candidates"].sort(key=lambda c:max(r["relative_error"] for r in c["channels"]))
    else:
        reasons.append("no_common_seam")
    return report


def render(raw, start, stop, *, authorized, source_sha256, a, b, crossfade_ms, fade_in_ms=0):
    require(authorized is True and type(raw) is bytes and len(raw) <= LIMIT and sha(raw) == source_sha256,
            "source changed")
    require(all(type(k) is int for k in (a, b, crossfade_ms, fade_in_ms))
            and 5 <= crossfade_ms <= 40 and 0 <= fade_in_ms <= 10, "invalid edit")
    report = analyze(raw, start, stop, authorized=authorized)
    choice = next((c for c in report["candidates"]
                   if (a, b) == (c["start"], c["end_exclusive"])), None)
    require(choice is not None, "choose a current reviewed candidate")
    x, rate, bits, _ = decode(raw)
    radius = round(rate*crossfade_ms/1000)
    fade = round(rate*fade_in_ms/1000)
    require(fade <= start <= a-radius and a+radius <= b-radius and b+radius <= stop,
            "overlapping edits or outside sustain")
    # At the two centers use identical samples. Each side gently returns to
    # its own waveform so ordinary linear playback still exits into the tail.
    t = np.maximum(0, abs(np.arange(-radius, radius))-2)/(radius-3)
    weight = (.25*(1+np.cos(np.pi*np.minimum(1,t))))[:, None]
    u, v = x[a-radius:a+radius], x[b-radius:b+radius]
    blend = weight*(v-u)
    edits = [(a-radius, u+blend), (b-radius, v-blend)]
    if fade:
        gain = .5-.5*np.cos(np.linspace(0, np.pi, fade))
        edits.append((0, x[:fade]*gain[:, None]))
    out = bytearray(raw)
    stride = x.shape[1]*bits//8
    for offset, segment in edits:
        out[44+offset*stride:44+(offset+len(segment))*stride] = encode(segment, bits)
    out = bytes(out)
    y, _, _, pcm = decode(out)
    after = [seam(z, a, b, report["window_radius"]) for z in y.T]
    for old, new in zip(choice["channels"], after):
        require(new["value_error_fs"] == new["slope_error_fs"] == 0
                and new["relative_error"] <= old["relative_error"] + .002
                and abs(new["level_delta_db"]) <= .5, "unsafe seam after quantization")
    for original, edited in zip(x.T, y.T):
        # Guard both linear playback paths as well as the wrapped central splice.
        for point in (a, b):
            region = slice(point-radius-1, point+radius+1)
            old, new = original[region], edited[region]
            require(rms(old) > 0 and .97 <= rms(new)/rms(old) <= 1.03 and
                    np.max(abs(np.diff(new))) <= 1.1*np.max(abs(np.diff(old))) + 2**(2-bits),
                    "unsafe local level or step after crossfade")
    require(out[44+stop*stride:] == raw[44+stop*stride:], "tail changed")
    report["derived"] = dict(sha256=sha(out), pcm_sha256=pcm, choice=choice,
                             crossfade_radius_frames=radius, fade_in_frames=fade,
                             edited_ranges=[[i, i+len(z)] for i, z in edits],
                             tail_preserved_from=stop, channels=after, levels=[levels(z) for z in y.T])
    return out, report


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("source", type=Path)
    parser.add_argument("start", type=int)
    parser.add_argument("stop", type=int)
    parser.add_argument("--authorized", action="store_true", required=True)
    parser.add_argument("--render", type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--loop", type=int, nargs=2)
    parser.add_argument("--crossfade-ms", type=int)
    parser.add_argument("--fade-in-ms", type=int, default=0)
    args = parser.parse_args()
    try:
        trusted(args.source)
        raw = read(args.source, LIMIT)
        if args.render is None:
            require(args.loop is args.sha256 is args.crossfade_ms is None
                    and args.fade_in_ms == 0, "render options require a separate destination")
            report = analyze(raw, args.start, args.stop, authorized=args.authorized)
        else:
            path = args.render
            require(args.loop and path.suffix == ".wav" and not os.path.lexists(path),
                    "choose loop and new .wav path")
            identity = private(path.parent)
            out, report = render(raw, args.start, args.stop, authorized=args.authorized,
                                 source_sha256=args.sha256, a=args.loop[0], b=args.loop[1],
                                 crossfade_ms=args.crossfade_ms, fade_in_ms=args.fade_in_ms)
            with tempfile.NamedTemporaryFile(dir=path.parent) as temp:
                temp.write(out)
                temp.flush()
                os.fchmod(temp.fileno(), 0o400)
                os.fsync(temp.fileno())
                require(private(path.parent) == identity and read(args.source, LIMIT) == raw,
                        "source or destination changed")
                os.link(temp.name, path)
            sync(path.parent)
            require(read(path, LIMIT) == out, "output verification failed")
        print(canonical(report).decode(), end="")
        return 2 if report["reasons"] else 0
    except (ValueError, OSError, OverflowError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
