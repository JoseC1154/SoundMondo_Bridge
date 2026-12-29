# FILE: test_ax_op1.py
"""Generated geometry only. No ESP preset or song required."""
from contextlib import redirect_stdout, redirect_stderr
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from experiments import ax_op1 as ax


class SyntheticPreset:
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.src = self.root / "start.vstpreset"
        self.out = self.root / "trial.vstpreset"
        b = bytearray(25448)
        struct.pack_into("<4sI32sQ", b, 0, b"VST3", 1, b"0"*32, 25380)
        struct.pack_into("<4sI", b, 120, b"DPFM", 25020)
        b[25148:25152] = b"UIDT"
        struct.pack_into("<4sI4sQQ4sQQ4sQQ", b, 25380, b"List", 3,
                         b"Comp", 48, 25180, b"Cont", 25228, 0, b"Info", 25228, 152)
        b[24251] = 70
        self.start = bytes(b)
        self.src.write_bytes(self.start)
        b[24251] = 71
        self.end = bytes(b)
        pins = patch.multiple(ax, BASE=ax.digest(self.start), EXPECTED=ax.digest(self.end))
        pins.start()
        self.addCleanup(pins.stop)


class TestOP1(SyntheticPreset, unittest.TestCase):
    def cli(self, *extra):
        with redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()):
            ax.main([str(self.src), str(self.out), *extra])
        return json.loads(output.getvalue())

    def test_cli(self):
        review = self.cli()
        self.assertFalse(review["exported"])
        self.assertFalse(self.out.exists())
        self.assertEqual(review["dpfm_offset"], 24123)
        args = ("--approve-export", review["review_sha256"])
        with self.assertRaises(SystemExit):
            self.cli(*args, *args)
        self.assertTrue(self.cli(*args)["exported"])
        self.assertEqual(self.out.read_bytes(), self.end)
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.src.read_bytes(), self.start)
        with self.assertRaises(SystemExit):
            self.cli(*args)

    def test_source_and_target_binding(self):
        token = self.cli()["review_sha256"]
        other = self.root / "other.vstpreset"
        other.write_bytes(self.start)
        for source, target, approval in [(other, self.out, token), (self.src, self.out, ""),
                                          (self.src, self.root / "alt.vstpreset", token)]:
            with self.assertRaises(ValueError):
                ax.run(source, target, approval)
            self.assertFalse(target.exists())
        for data in [self.start[:-1], self.start+b"x", self.end, bytes(ax.SIZE),
                     self.start[:24374]+b"x"+self.start[24375:]]:
            self.src.write_bytes(data)
            with self.assertRaises(SystemExit):
                self.cli("--approve-export", token)
            self.assertFalse(self.out.exists())

    def test_geometry_even_with_test_pins(self):
        for i in [0, 4, 40, 120, 124, 25148, 25380, 25384, 25392, 25447]:
            value = bytearray(self.start)
            value[i] ^= 1
            with self.assertRaises(ValueError):
                ax.validate(value, ax.digest(value))

    def test_wrong_result_pin(self):
        with patch.object(ax, "EXPECTED", ax.BASE), self.assertRaises(SystemExit):
            self.cli()

    def test_archive(self):
        self.src = self.root / "scratch.song"
        with zipfile.ZipFile(self.src, "w") as z:
            z.writestr("Presets/Synths/Test.vstpreset", self.start)
        with self.assertRaises(SystemExit):
            self.cli()
        with patch.object(ax, "SONG", ax.digest(self.src.read_bytes())):
            self.assertEqual(self.cli()["expected_sha256"], ax.EXPECTED)
            with zipfile.ZipFile(self.src, "a") as z:
                z.writestr("Presets/Synths/Other.vstpreset", b"extra")
            with self.assertRaises(SystemExit):
                self.cli()
        with patch.object(ax, "SONG", ax.digest(self.src.read_bytes())), self.assertRaises(SystemExit):
            self.cli()
        self.assertFalse(self.out.exists())

    def test_paths(self):
        link = self.root / "link"
        link.symlink_to(self.root)
        public = self.root / "public"
        public.mkdir()
        public.chmod(0o755)
        self.out.symlink_to(self.src)
        for target in [self.src, self.out, link / self.out.name, public / self.out.name,
                       Path("relative.vstpreset"), self.root / "bad.song",
                       public / ".." / "traverse.vstpreset"]:
            with self.assertRaises((ValueError, OSError)):
                ax.run(self.src, target)
        self.assertEqual(self.src.read_bytes(), self.start)

    def test_racing_creation(self):
        token = self.cli()["review_sha256"]
        original = ax.exclusive

        def collide(*args):
            self.out.write_bytes(b"keep")
            original(*args)

        with patch.object(ax, "exclusive", collide), self.assertRaises(FileExistsError):
            ax.run(self.src, self.out, token)
        self.assertEqual(self.out.read_bytes(), b"keep")
