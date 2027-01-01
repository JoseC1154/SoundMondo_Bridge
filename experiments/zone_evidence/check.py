# FILE: experiments/zone_evidence/check.py
"""Offline acoustic consistency check for pinned artificial diagnostic maps."""
import argparse
from io import BytesIO
from zipfile import ZipFile

from experiments.zone_evidence import tags
import json
from pathlib import Path

import numpy as np

from experiments.sample_kitchen import moss
from experiments.sample_kitchen.capture_validation import levels, rms
from experiments.sound_match import compare

PINS = {moss.FC: 1, moss.STEREO_ARCHIVE: 2}
require = moss.require
QUIET = .001
ONSET_MS = 25
RELEASE_MS = 3


def zone(note, velocity):
    require(type(note) is int and 0 <= note <= 127 and
            type(velocity) is int and 1 <= velocity <= 127, "invalid note or strike")
    for root, lo, hi in moss.ROOTS:
        for strike, soft, loud in moss.STRIKES:
            if lo <= note <= hi and soft <= velocity <= loud:
                return root, strike
    return None


def frequency(note):
    return 440 * 2 ** ((note - 69) / 12)


def features(x, rate, hz):
    """Three independent windows, harmonic magnitudes relative to the fundamental."""
    ratios, residual, peaks = [], [], []
    for midpoint in (.2, .5, .8):
        start = round(len(x)*midpoint) - rate//12
        y = x[start:start+2*(rate//12)]
        window = np.hanning(len(y))
        spec = abs(np.fft.rfft(window*y, n=rate))
        peaks.append(int(spec.argmax()))
        basis = np.exp(2j*np.pi*hz/rate*np.outer(np.arange(1, 13), np.arange(len(y))))
        amps = np.einsum('ij,j->i', basis.conj(), window*y) * (2/window.sum())
        strength = abs(amps[0])
        ratios.append(abs(amps[1:])/max(1e-10, strength))
        residual.append(rms(y-np.einsum('i,ij->j', amps, basis).real)/max(1e-10, rms(y)))
    # Time bins relative to nominal one-shot duration. Retain the attack separately.
    env = np.array([rms(piece) for piece in np.array_split(x, 20)])
    env /= max(1e-10, rms(x))
    return np.array(ratios), env, max(residual), peaks


def bank(raw):
    require(type(raw) is bytes and len(raw) <= 2*moss.MIB, "invalid archive size")
    pin = moss.sha(raw)
    if pin in tags.PINS:
        # Only the two byte-exact GC archives. Never extract a supplied path.
        channels = tags.PINS[pin]
        with ZipFile(BytesIO(raw)) as z:
            files = {name: z.read(name) for name in z.namelist()}
    else:
        require(pin in PINS, "expected unchanged FC, FR or GC diagnostic archive")
        channels = PINS[pin]
        files, _ = moss.validate(raw, channels)
    references, samples = {}, {}
    for root, *_ in moss.ROOTS:
        for strike, *_ in moss.STRIKES:
            pcm = moss.pcm(files[f"SK{root}v{strike}.wav"], channels)
            x = np.frombuffer(pcm, '<i2').reshape(-1, channels)/32768
            require(len(x) == 44100)
            samples[root, strike] = x
            references[root, strike] = [features(y, 44100, frequency(root)) for y in x.T]
    return references, samples


def identify(vector, references):
    """Compare against every tagged channel, including wrong roots and opposite sides."""
    distances = []
    for cell, channels in references.items():
        for side, (template, _, _, _) in enumerate(channels):
            target = template.mean(axis=0)
            distance = float(np.linalg.norm(vector-target, axis=1).max())
            distances.append((distance, cell, side, target))
    distances.sort(key=lambda row: row[0])
    best, cell, side, target = distances[0]
    margin = distances[1][0] - best
    tagged = float(target.max()) >= .05
    clear = tagged and best <= .01 and margin >= .025
    evidence = dict(distance=best, margin=margin, tagged=tagged,
                    candidate=[*cell, side] if clear else None)
    return (cell, side) if clear else None, evidence


def marker(x, rate, hz):
    """Relative fundamental dips, independent of absolute gain."""
    n = round(rate*.010)
    t = np.arange(-n, n)
    window = np.hanning(2*n)*np.exp(-2j*np.pi*hz*t/rate)

    def amplitude(position):
        return abs(np.sum(window*x[round(len(x)*position)+t]))

    return np.array([1-2*amplitude(p)/max(1e-10, amplitude(p-.04)+amplitude(p+.04))
                     for p in (.35, .65)])


def marker_check(vector, dips, refs, samples):
    # Advisory only. Require a distinct pair in every window and both dips.
    def pair(ratios):
        order = ratios.argsort()
        if ratios[order[-2]] < .045 or ratios[order[-3]] > .015:
            return None
        return sorted(int(i+2) for i in order[-2:])

    peaks = pair(vector[0])
    if peaks and all(pair(row) == peaks for row in vector):
        for cell, channels in refs.items():
            for side, (template, _, _, _) in enumerate(channels):
                if pair(template.mean(axis=0)) == peaks:
                    source = marker(samples[cell][:, side], tags.RATE, frequency(cell[0]))
                    if np.max(abs(dips-source)) < .04:
                        return cell, side
    return None


def decode(raw, rate, channels):
    require(type(rate) is int and rate in (44100, 48000), "unsupported capture rate")
    require(type(channels) is int and channels in (1, 2), "unsupported channel count")
    require(type(raw) is bytes and len(raw) <= compare.LIMIT, "invalid capture size")
    if channels == 1:
        require(rate == 44100, "mono capture requires 44100 Hz")
        samples = np.frombuffer(moss.pcm(raw), '<i2')/32768
        require(len(samples) == 8*rate, "expected eight seconds")
        return samples[:, None]
    x, _, _ = compare._decode(raw, False, expected_rate=rate)
    require(np.isfinite(x).all(), "nonfinite audio")
    return x


def assess(archive, raw, *, note, velocity, rate, channels, processing):
    expected = zone(note, velocity)
    require(processing in ("dry", "unknown"), "declare processing")
    refs, samples = bank(archive)
    x = decode(raw, rate, channels)
    report = dict(schema="zone-evidence/1", scope="signal consistency only",
                  hardware_verified=False, source_authenticated=False, velocity_verified=False,
                  playback_authorized=False, processing=processing, note=note, velocity=velocity,
                  expected=expected, archive_sha256=moss.sha(archive), capture_sha256=moss.sha(raw),
                  rate=rate, channels=channels, observations=[levels(y) for y in x.T])

    def outcome(status, reason):
        return dict(report, status=status, reason=reason)

    gc = report["archive_sha256"] in tags.PINS
    peak = np.max(abs(x), axis=0)
    if peak.max() >= .999:
        return outcome("fail", "clipping risk")
    if expected is None:
        if peak.max() > QUIET:
            return outcome("fail", "unexpected activity outside map")
        return outcome("uncertain", "quiet outside map, routing and note delivery unproven")
    if peak.min() < .001:
        return outcome("fail", "silent or missing channel")
    if channels != len(refs[expected]):
        return outcome("uncertain", "channel layout differs from fixture")
    root, _ = expected
    hz = frequency(note)
    duration = round(rate*frequency(root)/hz)
    # Fixed protocol bounds independent of measured peaks or detected edges.
    # Account for all permitted onset shifts and release tolerance in frames.
    shift = rate*ONSET_MS//1000
    release = rate*RELEASE_MS//1000
    first = 2*rate - shift
    stop = 2*rate + shift + duration + release
    lead = np.max(abs(x[:first]), axis=0)
    tail = np.max(abs(x[stop:]), axis=0)
    report["quiet_check"] = dict(ceiling=QUIET, lead_stop=first, tail_start=stop,
                                lead_peaks=lead.tolist(), tail_peaks=tail.tolist())
    if lead.max() > QUIET or tail.max() > QUIET:
        return outcome("fail", "activity outside permitted note window")
    starts, matches, warnings = [], [], []
    for side, y in enumerate(x.T):
        obs = report["observations"][side]
        hits = np.flatnonzero(abs(y) > peak[side]*.01)
        start, end = int(hits[0]), int(hits[-1])+1
        obs.update(start_frame=start, end_frame=end, expected_frames=duration)
        if abs(start-2*rate) > shift or end-start < duration*.95:
            return outcome("fail", "mistimed or shortened note")
        if abs(end-start-duration) > release:
            warnings.append("unexpected tail or release")
        starts.append(start)
        vector, env, residual, peaks = features(y[start:start+duration], rate, hz)
        match, info = identify(vector, refs)
        if gc:
            dips = marker(y[start:start+duration], rate, hz)
            hint = marker_check(vector, dips, refs, samples)
            info.update(dips=dips.tolist(), marker_hint=[*hint[0], hint[1]] if hint else None)
            if hint is None or (match and hint != match):
                warnings.append("temporal and harmonic tags inconclusive")
        matches.append(match)
        _, template, _, _ = refs[expected][side]
        attack = float(abs(template[0]-env[0]))
        envelope = float(abs(template-env).max())
        obs.update(info, peaks_hz=peaks, attack_error=attack, envelope_error=envelope,
                   peak_relative_residual=residual, harmonic_ratios=vector.mean(axis=0).tolist())
        if all(abs(p-hz) > max(3, hz*.025) for p in peaks):
            return outcome("fail", "dominant frequency inconsistent with requested note")
        if any(abs(p-hz) > 1 for p in peaks) or residual > .018:
            warnings.append("pitch drift or unexplained spectrum")
        if attack > .04 or envelope > .06:
            warnings.append("attack or envelope differs")
    if max(starts)-min(starts) > rate*.001:
        warnings.append("channel onset mismatch")
    if processing != "dry":
        warnings.append("processing unknown")
    if warnings:
        return outcome("uncertain", ", ".join(dict.fromkeys(warnings)))
    if None in matches:
        return outcome("uncertain", "weak, masked, untagged or ambiguous harmonic evidence")
    if matches != [(expected, i) for i in range(channels)]:
        return outcome("fail", "different zone or channel order")
    # A tag alone can survive a wrong phase, a splice or a polarity change.
    # Require a common positive gain and alignment across the whole print.
    positions = np.arange(duration)*44100*hz/(rate*frequency(root))
    source = samples[expected]
    model = np.column_stack([np.interp(positions, np.arange(len(y)), y) for y in source.T])
    energy = np.sum(model**2)
    errors = []
    for start in range(min(starts)-5, min(starts)+2):
        observed = x[start:start+duration]
        gain = np.sum(observed*model)/energy
        if gain > 0:
            errors.append(float(np.max(np.linalg.norm(observed-gain*model, axis=0) /
                                       np.linalg.norm(observed, axis=0))))
    report["whole_note_relative_error"] = min(errors, default=1.)
    if report["whole_note_relative_error"] > .025:
        return outcome("uncertain", "whole-note waveform or stereo balance differs")
    return outcome("pass", "ordered spectral tags and envelope consistent with expected zone")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("archive", type=Path)
    parser.add_argument("capture", type=Path)
    for name in ("note", "velocity", "rate", "channels"):
        parser.add_argument("--"+name, type=int, required=True)
    parser.add_argument("--processing", choices=["dry", "unknown"], default="unknown")
    args = vars(parser.parse_args())
    try:
        result = assess(moss.read(args.pop("archive"), 2*moss.MIB),
                        moss.read(args.pop("capture"), compare.LIMIT), **args)
    except (OSError, ValueError):
        result = dict(status="fail", reason="invalid file, map or declaration", hardware_verified=False)
    print(json.dumps(result, allow_nan=False, sort_keys=True))
    return {"pass": 0, "uncertain": 1, "fail": 2}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
