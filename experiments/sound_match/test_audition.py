# FILE: experiments/sound_match/test_audition.py
# SoundMondo Bridge | synthetic operator tests | source signature: smbridge-audition-tests-v1
"""Simulated operator actions using dummy sources and synthetic isolated tones."""
from hashlib import sha256
import json
import os
from unittest.mock import patch
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import audition as au
from test_compare import tone, wav
from test_studio_one import export


class Kit(unittest.TestCase):
    def call(self, action, *flags, code=0):
        p = subprocess.run([sys.executable, "-B", au.__file__, action, self.job, self.a,
                            self.b, *flags], capture_output=True, timeout=20)
        self.assertEqual(p.returncode, code, p.stderr or p.stdout)
        result = json.loads(p.stdout)
        self.assertFalse(result["gain_authorized"])
        return result

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.job, self.a, self.b = (root / name for name in ("job", "A.Y2L", "B.Y2L"))
        self.a.write_bytes(b"mock A")
        self.b.write_bytes(b"mock B")
        self.plan = self.call("prepare")
        self.flags = ["--attest-manual-prints", "--plan-sha256", self.plan["plan_sha256"]]
        self.studio = self.flags + ["--studio-one-383998"]
        self.paths = [self.job / r["file"] for r in self.plan["prints"]]

    def prints(self, short=True):
        for path, gain in zip(self.paths, (.3, .30000003, .15)):
            path.write_bytes(export(tone(gain)[:-2]) if short else wav(tone(gain)))

    def test_sequence(self):
        raw = (self.job / au.NOTE).read_bytes()
        self.assertEqual(struct.unpack(">4sIHHH4sI", raw[:22]),
                         (b"MThd", 6, 0, 1, 480, b"MTrk", len(raw)-22))
        self.assertEqual(raw[22:37], bytes.fromhex("00ff510307a12000ff580404021808"))
        track = iter(raw[37:])
        tick = 0
        for expected, event in ((1920, b"\x90\x3c\x50"), (2880, b"\x80\x3c\x00"),
                                (7680, b"\xff\x2f\x00")):
            delay = 0
            for v in track:
                delay = delay * 128 + (v & 127)
                if v < 128:
                    break
            tick += delay
            self.assertEqual((tick, bytes(next(track) for _ in event)), (expected, event))
        self.assertEqual(list(track), [])
        self.call("prepare", code=1)

    def test_studio(self):
        self.prints()
        self.call("finish", *self.flags, code=1)
        self.assertFalse((self.job / au.STANDARD).exists())
        r = self.call("finish", *self.studio)
        self.assertEqual(r["status"], "remeasured_match")
        self.assertAlmostEqual(r["B_minus_A"]["sustain_db"], -6.0206, places=4)
        self.assertEqual(r["precision"]["repeat_quality"], r["repeat_quality"])
        self.assertFalse(r["engine_verified"] or r["audible_pass_verified"])
        path = self.job / au.STUDIO
        original = path.read_bytes()
        self.assertEqual(r["receipt_sha256"], sha256(original).hexdigest())
        self.assertEqual(r, self.call("finish", *self.studio))
        self.paths[-1].write_bytes(export(tone(.16)[:-2]))
        self.call("finish", *self.studio, code=1)
        self.assertEqual(path.read_bytes(), original)
        self.prints()
        path.write_bytes(original + b" ")
        self.call("finish", *self.studio, code=1)

    def test_standard(self):
        self.prints(False)
        r = self.call("finish", *self.flags)
        self.assertIsNone(r["precision"])
        self.assertTrue((self.job / au.STANDARD).exists())
        self.call("finish", *self.studio, code=1)

    def test_inputs(self):
        self.call("finish", *self.studio, code=1)
        self.prints()
        self.call("finish", *self.studio[1:], code=1)
        self.call("finish", *self.flags[:2], "f"*64, "--studio-one-383998", code=1)
        for path in (self.a, self.b, self.job / au.NOTE, self.job / "plan.json"):
            saved = path.read_bytes()
            path.write_bytes(saved + b"!")
            self.call("finish", *self.studio, code=1)
            path.write_bytes(saved)
        self.paths[1].write_bytes(self.paths[0].read_bytes())
        self.call("finish", *self.studio, code=1)
        self.assertFalse((self.job / au.STUDIO).exists())

    def test_ancestors(self):
        root = self.job.parent
        alias = root / "alias"
        alias.symlink_to(root, target_is_directory=True)
        real = self.job
        self.job = alias / "new"
        self.call("prepare", code=1)
        self.assertFalse((root / "new").exists())
        self.prints()
        self.job = alias / real.name
        self.call("finish", *self.studio, code=1)
        self.job = real
        self.a = alias / self.a.name
        self.call("finish", *self.studio, code=1)
        self.a = self.a.resolve()
        root.chmod(0o755)
        try:
            self.call("finish", *self.studio, code=1)
            self.job = root / "public"
            self.call("prepare", code=1)
            self.assertFalse(self.job.exists())
        finally:
            root.chmod(0o700)
        self.assertFalse((real / au.STUDIO).exists())

    def test_private_receipt(self):
        self.prints()
        self.assertFalse(self.call("finish", *self.studio)["fresh_capture_verified"])
        path = self.job / au.STUDIO
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        path.chmod(0o644)
        self.call("finish", *self.studio, code=1)
        path.chmod(0o600)
        os.link(path, self.job / "second")
        self.call("finish", *self.studio, code=1)

    def test_rename(self):
        def move(fd):
            self.job.rename(self.job.with_name(self.job.name + "-moved"))
            self.job.mkdir(mode=0o700)

        self.prints()
        with patch.object(os, "fsync", move), self.assertRaises(ValueError):
            au.finish(self.job, self.a, self.b, self.flags[-1], True)
        self.assertEqual(list(self.job.iterdir()), [])
        self.job = self.job.with_name("second")
        with patch.object(os, "fsync", move), self.assertRaises(ValueError):
            au.prepare(self.job, self.a, self.b)
        self.assertEqual(list(self.job.iterdir()), [])

    def test_competing_receipt(self):
        self.prints()
        path = self.job / au.STUDIO
        write = au._write

        def compete(fd, name, data):
            path.write_bytes(b"competing")
            return write(fd, name, data)

        with patch.object(au, "_write", compete), self.assertRaises(FileExistsError):
            au.finish(self.job, self.a, self.b, self.flags[-1], True)
        self.assertEqual(path.read_bytes(), b"competing")

    def test_float_only(self):
        for path, gain in zip(self.paths, (.3, .301, .15)):
            path.write_bytes(wav(tone(gain), 24))
        self.call("finish", *self.flags, code=1)
        self.assertFalse((self.job / au.STANDARD).exists())

    def test_replaced_output(self):
        self.prints()
        path = self.job / au.STUDIO

        def swap(fd):
            path.rename(self.job / "original")
            path.write_bytes(b"other")
            path.chmod(0o600)

        with patch.object(os, "fsync", swap), self.assertRaises(ValueError):
            au.finish(self.job, self.a, self.b, self.flags[-1], True)
        self.assertEqual(path.read_bytes(), b"other")
