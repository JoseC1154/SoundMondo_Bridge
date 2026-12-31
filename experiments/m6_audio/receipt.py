# FILE: experiments/m6_audio/receipt.py
"""Read fixed local snapshots only. No capture, MIDI or playback."""
import argparse
from itertools import combinations
import json
from pathlib import Path
import stat
import sys

import numpy as np

from experiments.native_part import readbacks
from experiments.sound_match import compare as audio
from experiments.sound_match.daw_handoff import Print, digest, snapshot
from experiments.sound_match.gain import require
from experiments.sound_match.match import block_rms

FACTORY = "4fed25b9643a690a49b51a1e22e57a2f6a35a6a8d22c209f8cb60f23089d6a9a"
VELVET = "c3b4a81dc1d275df2e27409762a496b6fc9ee1f3e977519abcae5dc9ecebff12"
ROUTES = ("synthetic", "usb-stereo", "interface-stereo")


def states(directory):
    pair = readbacks.compare(
        snapshot(directory / "A.syx", readbacks.LIMIT)[0],
        snapshot(directory / "B.syx", readbacks.LIMIT)[0],
        original_sha256=FACTORY, draft_sha256=VELVET, case="velvet")
    require(pair["same_order"] and not pair["missing"] and not pair["extra"]
            and not pair["outside_velvet_fields"] and len(pair["changed"]) == 2
            and pair["partial_checks"] == dict(algorithm_13=True, op7=True, reverb_send=True),
            "unexpected native state pair")
    return dict(factory_sha256=FACTORY, velvet_sha256=VELVET,
                partial_checks=pair["partial_checks"], provenance_verified=False)


def channel_checks(x, rate=audio.RATE):
    peak = float(np.max(abs(x)))
    require(np.isfinite(peak) and peak < 10**(-1/20), "nonfinite, clipping or low headroom")
    readings = []
    for channel in x.T:
        blocks = block_rms(np.column_stack((channel, channel)), rate//100)
        hold = channel[21*rate//10:29*rate//10]
        rms = float(np.sqrt(np.mean(hold**2)))
        require(rms >= .001, "quiet or silent channel: check route")
        audio.check_note_window(channel[:, None], float(np.max(abs(channel))), blocks, rms, rate=rate)
        require(min(blocks[210:300]) >= .1*rms, "channel dropout")
        require(max(blocks[400:]) < .1*rms, "extended note or tail beyond pilot window")
        power = abs(np.fft.rfft(hold*np.hanning(len(hold))))**2
        hz = float(np.argmax(power)*rate/len(hold))
        require(abs(hz-audio.F0) <= 4, "dominant held bin outside note 60: check route or timbre")
        readings.append(dict(held_dbfs=audio.db(rms), dominant_bin_hz=hz))
    return readings


def same_take(a, b):
    """Exact signed permutations of entire channels, including signed zero."""
    def equal(x, y):
        return np.array_equal(x, y) or np.array_equal(x, -y)
    return any(equal(a[:, 0], b[:, i]) and equal(a[:, 1], b[:, 1-i]) for i in (0, 1))


def metadata(route, rate, setup, clock):
    require(type(rate) is int and rate in (44100, 48000), "unsupported native rate")
    allowed = {
        "usb-stereo": (("m6-main-16", "m6-main-4"), "m6"),
        "interface-stereo": (("interface-line",), "interface"),
        "synthetic": (("fixture",), "synthetic"),
    }
    require(route in allowed and setup in allowed[route][0] and clock == allowed[route][1],
            "missing or incompatible device, pair, mode or clock")
    require(setup != "m6-main-16" or rate == 44100, "16 Stereo requires 44100 Hz")
    return dict(rate_hz=rate, setup=setup, clock=clock, resampling=False)


def inspect(directory, route, confirmed, *, rate, setup, clock):
    declaration = metadata(route, rate, setup, clock)
    require(route in ROUTES and confirmed is True, "confirm authorized matched protocol and route")
    require(stat.S_ISDIR(directory.lstat().st_mode), "expected trusted local directory")
    synthetic = route == "synthetic"
    native = None if synthetic else states(directory)
    prints = {}
    channels = {}
    signals = []
    for role in ("A", "A2", "B"):
        item = Print(directory / (role+".wav"))
        try:
            x, _, _ = audio._decode(item.raw, False, expected_rate=rate)
            channels[role] = channel_checks(x, rate)
        except ValueError as exc:
            raise ValueError(role+": "+str(exc)) from None
        prints[role] = item
        signals.append(x)
    require(not any(same_take(a, b) for a, b in combinations(signals, 2)),
            "duplicate decoded audio (including sign or L/R changes)")
    evidence = "synthetic-test" if synthetic else "operator-attested"
    report = audio._compare([prints[k] for k in ("A", "B", "A2")], evidence, False, rate=rate)
    require(report["status"] == "comparable", report.get("error", "invalid audio"))
    for role, item in prints.items():
        report["passes"][role].update(wav_sha256=digest(item.raw), channels_lr=channels[role])
    drift = max(abs(a["held_dbfs"]-b["held_dbfs"])
                for a, b in zip(channels["A"], channels["A2"]))
    require(drift <= .5, "baseline channel drift exceeds 0.5 dB")
    return dict(schema="ej-audio/2", declared_capture=declaration, clock_verified=False,
                device_verified=False, conversion_history_verified=False, status="descriptive_only", declared_route=route,
                declared_order=["A", "A2", "B"], native_files=native,
                state_for_pass=["baseline", "baseline", "changed"],
                frames=8*rate, analysis=report, maximum_channel_drift_db=drift,
                source_verified=False, route_verified=False, freshness_verified=False,
                events_verified=False, capture_authorized=False, gain_authorized=False,
                write_authorized=False, midi_authorized=False)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--route", choices=ROUTES, required=True)
    parser.add_argument("--rate", choices=("44100", "48000"), required=True)
    parser.add_argument("--setup", choices=("m6-main-16", "m6-main-4", "interface-line", "fixture"), required=True)
    parser.add_argument("--clock", choices=("m6", "interface", "synthetic"), required=True)
    parser.add_argument("--confirm-matched-protocol", action="store_true")
    args = parser.parse_args()
    options = [v.split("=")[0] for v in sys.argv[1:] if v.startswith("--")]
    if len(set(options)) != len(options):
        parser.error("duplicate options")
    try:
        result = inspect(args.directory, args.route, args.confirm_matched_protocol,
                         rate=int(args.rate), setup=args.setup, clock=args.clock)
        print(json.dumps(result, sort_keys=True, allow_nan=False))
    except (OSError, ValueError) as exc:
        reason = "missing or unreadable input" if isinstance(exc, OSError) else str(exc)
        print(json.dumps(dict(status="invalid", reason=reason, capture_authorized=False,
                              gain_authorized=False, write_authorized=False, midi_authorized=False)))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
