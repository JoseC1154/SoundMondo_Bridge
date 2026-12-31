# FILE: experiments/m6_audio/test_receipt.py
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from . import receipt as ej


def tone(gain=.15, pitch=ej.audio.F0, phase=0, rate=48000):
    t = np.arange(8*rate)/rate-2
    x = gain*np.sin(2*np.pi*pitch*t+phase)*np.clip(np.minimum(t/.01, (1.1-t)/.1), 0, 1)
    return np.column_stack((x, x))


def wave(x, bits=16, rate=48000):
    width = bits//8
    pcm = (x.astype("<f4") if bits == 32 else np.rint(x*32768).astype("<i2")).tobytes()
    return struct.pack("<4sI8sIHHIIHH4sI", b"RIFF", len(pcm)+36, b"WAVEfmt ", 16,
                       3 if bits == 32 else 1, 2, rate, 2*rate*width, 2*width, bits,
                       b"data", len(pcm)) + pcm


class Receipt(unittest.TestCase):
    def setUp(self):
        job = TemporaryDirectory()
        self.addCleanup(job.cleanup)
        self.root = Path(job.name)
        self.a, self.a2, self.b = [self.root/(r+".wav") for r in ("A", "A2", "B")]
        self.a.write_bytes(wave(tone()))
        self.a2.write_bytes(wave(tone(phase=.2)))
        self.b.write_bytes(wave(tone(.075)))

    def cli(self, code, *args, rate=48000):
        setup, clock = {"synthetic": ("fixture", "synthetic"), "usb-stereo": ("m6-main-4", "m6"),
                        "interface-stereo": ("interface-line", "interface")}[args[0]]
        run = subprocess.run([sys.executable, "-B", "-m", ej.__name__, str(self.root),
                              "--rate", str(rate), "--setup", setup, "--clock", clock, "--route", *args], capture_output=True, timeout=20)
        self.assertEqual(run.returncode, code, run.stderr)
        return json.loads(run.stdout)

    def check(self):
        return ej.inspect(self.root, "synthetic", True, rate=48000, setup="fixture", clock="synthetic")

    def test_cli(self):
        before = {p:p.read_bytes() for p in self.root.iterdir()}
        out = self.cli(0, "synthetic", "--confirm-matched-protocol")
        self.assertEqual(out, self.check())
        self.assertEqual(before, {p:p.read_bytes() for p in self.root.iterdir()})
        self.assertFalse(any(v for k, v in out.items() if k.endswith("_authorized")))
        self.assertIsNone(out["native_files"])
        report = out["analysis"]
        self.assertAlmostEqual(report["B_minus_A"]["sustain_db"], -6.0206, places=3)
        self.assertEqual(report["repeat_quality"], "indeterminate")
        self.assertEqual(report["passes"]["A"]["channels_lr"][0]["dominant_bin_hz"], 261.25)
        self.assertEqual(report["passes"]["B"]["wav_sha256"], ej.digest(before[self.b]))

    def test_route_and_consent(self):
        self.cli(2, "synthetic")
        self.cli(2, "usb-stereo", "--confirm-matched-protocol")
        for name in ("A.syx", "B.syx"):
            (self.root/name).write_bytes(b"wrong")
        self.assertIn("SHA-256", self.cli(2, "interface-stereo", "--confirm-matched-protocol")["reason"])
        with self.assertRaises(ValueError):
            ej.inspect(self.root, "mic", True, rate=48000, setup="fixture", clock="synthetic")

    def test_format(self):
        raw = self.b.read_bytes()
        for data in (raw[:-4], raw+b"x", b"bad", wave(tone(.075), 32),
                     raw[:24]+struct.pack("<I", 44100)+raw[28:]):
            self.b.write_bytes(data)
            with self.assertRaises(ValueError):
                self.check()

    def test_silence_and_routing(self):
        for x in (tone(0), tone(.0003), tone()*[1, 0], tone(pitch=440),
                  np.roll(tone(), 2000, axis=0), np.roll(tone(), -100, axis=0)):
            with self.assertRaises(ValueError):
                ej.channel_checks(x)
        self.b.write_bytes(wave(tone(0)))
        self.assertIn("quiet", self.cli(2, "synthetic", "--confirm-matched-protocol")["reason"])

    def test_level(self):
        for v in (float("nan"), float("inf"), -.99, .9):
            x = tone()
            x[124000, 1] = v
            self.b.write_bytes(wave(x, 32))
            with self.assertRaisesRegex(ValueError, "headroom"):
                self.check()

    def test_gaps_and_tail(self):
        for sl, value in ((slice(120000, 124800), 0), (slice(240000, 244800), .05)):
            x = tone()
            x[sl] = value
            with self.assertRaises(ValueError):
                ej.channel_checks(x)

    def test_repeat(self):
        for x in (tone(.18), tone()*[1.1, .9]):
            self.a2.write_bytes(wave(x))
            with self.assertRaisesRegex(ValueError, "drift"):
                self.check()

    def test_duplicates_links_and_missing(self):
        for p in (self.a, self.a2):
            self.b.write_bytes(p.read_bytes())
            with self.assertRaisesRegex(ValueError, "duplicate"):
                self.check()
        self.b.unlink()
        self.cli(2, "synthetic", "--confirm-matched-protocol")
        self.b.symlink_to(self.a)
        with self.assertRaises(ValueError):
            self.check()

    def test_native_44100(self):
        args = ("synthetic", "--confirm-matched-protocol")
        self.cli(2, *args, rate=44100)
        self.a.write_bytes(wave(tone(rate=44100), rate=44100))
        self.cli(2, *args, rate=44100)  # mixed
        self.a2.write_bytes(wave(tone(phase=.2, rate=44100), rate=44100))
        self.b.write_bytes(wave(tone(.075, rate=44100), rate=44100))
        out = self.cli(0, *args, rate=44100)
        self.assertEqual(out["frames"], 352800)
        self.assertEqual(out["declared_capture"]["rate_hz"], 44100)
        r = out["analysis"]
        self.assertEqual(r["assumed_protocol"]["rate"], 44100)
        self.assertEqual(r["passes"]["B"]["channels_lr"][1]["dominant_bin_hz"], 261.25)
        self.assertAlmostEqual(r["B_minus_A"]["sustain_db"], -6.0206, places=3)
        self.assertEqual(r["repeat_quality"], "indeterminate")
        self.cli(2, *args)
        with self.assertRaises(ValueError):
            ej.audio.decode(self.a.read_bytes())
        for bad in (tone(), tone(rate=44100)[:-1], np.roll(tone(rate=44100), 1000, axis=0)):
            self.b.write_bytes(wave(bad, rate=44100))
            self.cli(2, *args, rate=44100)

    def test_device_metadata(self):
        for rate in (44100, 48000):
            for args in (("usb-stereo", rate, "m6-main-4", "m6"),
                         ("interface-stereo", rate, "interface-line", "interface")):
                self.assertEqual(ej.metadata(*args)["rate_hz"], rate)
        self.assertEqual(ej.metadata("usb-stereo", 44100, "m6-main-16", "m6")["rate_hz"], 44100)
        for args in ((48000, "m6-main-16", "m6"), (44100, "interface-line", "interface"),
                     (44100, "m6-main-4", "interface"), (48000, None, "m6"),
                     (96000, "m6-main-4", "m6"), (44100.0, "m6-main-4", "m6")):
            with self.assertRaises(ValueError):
                ej.metadata("usb-stereo", *args)

    def test_missing_or_conflicting_options(self):
        required = ["--rate=44100", "--setup=fixture", "--clock=synthetic"]
        for flags in [required[:i]+required[i+1:] for i in range(3)] + [required+["--rate=48000"]]:
            run = subprocess.run([sys.executable, "-B", "-m", ej.__name__, str(self.root),
                                  "--route=synthetic", "--confirm-matched-protocol", *flags],
                                 capture_output=True, timeout=10)
            self.assertEqual(run.returncode, 2)
            self.assertIn(b"error:", run.stderr)

    def test_permutations(self):
        x = tone()
        x[:, 1] *= .75
        for y in (x, x[:, ::-1]):
            for signs in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                z = y*signs
                self.assertTrue(ej.same_take(x, z))
                z[110000, 0] += .0001
                self.assertFalse(ej.same_take(x, z))
        self.a.write_bytes(wave(x))
        self.b.write_bytes(wave(x[:, ::-1]*[-1, 1]))
        self.assertIn("duplicate", self.cli(2, "synthetic", "--confirm-matched-protocol")["reason"])
