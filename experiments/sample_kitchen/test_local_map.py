# FILE: experiments/sample_kitchen/test_local_map.py
"""Synthetic map tests. Stubbed output is an opaque sentinel, never an X7L fixture."""
import contextlib
import io
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from . import local_map as local, moss
from .test_moss import fixture, pack


class Operator:
    def __init__(self, folder, callback):
        self.folder, self.callback = folder, callback

    def readline(self, limit):
        ticket = moss.sha((self.folder/"review.json").read_bytes())
        self.callback()
        return (local.APPROVAL+ticket+"\n").encode()[:limit]


class Flow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.label = "SABC012"
        self.folder = self.home/self.label
        self.target = self.folder/(self.label+".X7L")
        self.src = self.home/"SK_Nine.zip"
        self.prepare(1)
        self.fault = ""
        self.runtime = self.enterContext(patch.object(local, "runtime", return_value=self.home/"pkg"))
        self.runner = self.enterContext(patch.object(local, "run", side_effect=self.stub))
        self.enterContext(patch.object(local.secrets, "token_hex", return_value="abc012"))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(local, "comparison_digest", side_effect=self.compare))

    def prepare(self, channels):
        self.ch = channels
        self.inputs = fixture(channels)
        self.write()

    def write(self):
        if self.src.exists():
            self.src.unlink()
        self.raw = pack(self.inputs.items())
        self.src.write_bytes(self.raw)
        self.src.chmod(0o400)
        self.digest = moss.sha(self.raw)

    def compare(self, data, name, zones, channels):
        self.assertEqual(data, name.encode())
        self.assertEqual(channels, self.ch)
        return moss.sha(b"stub") if self.fault != "opaque" else moss.sha(data)

    def stub(self, pkg, src, dst, args, name):
        dst.mkdir()
        if args[1] == "sfz":
            self.assertEqual(args[7], name)
            self.assertEqual((src/(name+".sfz")).read_bytes(), self.inputs["SK_Nine.sfz"])
            self.assertEqual(len(list(src.iterdir())), 10)
            for k, v in self.inputs.items():
                if k.endswith(".wav"):
                    self.assertEqual((src/k).read_bytes(), v)
            (dst/(name+".X7L")).write_bytes(name.encode())
            if self.fault == "extra":
                (dst/"unexpected").touch()
            return
        self.assertEqual(list(src.iterdir()), [src/"Unrelated.X7L"])
        self.assertEqual((src/"Unrelated.X7L").read_bytes(), self.label.encode())
        mode = int(args[-1][-1])
        folder = dst/(name+" Samples")
        folder.mkdir()
        text = moss.HEADERS[mode].replace(moss.NAME, name)
        for i, line in enumerate(self.inputs["SK_Nine.sfz"].decode().splitlines()):
            _, file, center, left, right, low, high = line.split()
            r = int(center.split("=")[1])
            wav = self.inputs[file[7:]]
            if self.ch == 2:
                wav = (b"RIFF"+struct.pack("<I", len(wav)+8)+b"WAVEfmt "+struct.pack("<I", 20)
                       +wav[20:36]+bytes(4)+wav[36:]+b"LIST\x04\0\0\0INFO")
            if mode and self.fault == "pcm":
                wav = wav[:55]+b"!"+wav[56:]
            suffix = ("", " 2", " 3")[i%3]
            fn = f"{name}_{r}_C{r//12-2}{suffix}.wav"
            (folder/fn).write_bytes(wav)
            vel = " ".join(v for v in (low, high) if v not in ("lovel=1", "hivel=127"))
            if i:
                text += "\n"
            text += f"<region>\nsample={folder.name}/{fn}\n{center}\n{left} {right}\n{vel}\noffset=0 end=128\n"
        if mode and self.fault == "map":
            text = text.replace("hivel=60", "hivel=61")
        (dst/(name+".sfz")).write_text(text)

    def attempt(self, callback=lambda: None, stdin=None):
        return local.review(self.home, "mono" if self.ch == 1 else "stereo", self.digest,
                            stdin or Operator(self.folder, callback))

    def positive(self):
        result = self.attempt()
        self.assertEqual(result, json.loads((self.folder/"receipt.json").read_bytes()))
        self.assertFalse(result["playback_verified"] or result["install_authorized"])
        self.assertEqual(result["sha256"], moss.sha(self.target.read_bytes()))
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o400)
        self.assertEqual(self.runner.call_count, 4)
        self.assertEqual(self.src.read_bytes(), self.raw)
        with self.assertRaises(FileExistsError):
            self.attempt()

    def test_mono(self):
        self.positive()

    def test_stereo(self):
        self.prepare(2)
        self.positive()

    def test_denied(self):
        with self.assertRaises(ValueError):
            self.attempt(stdin=io.BytesIO(b"APPROVE anything\n"))
        self.assertTrue((self.folder/"spent").exists())
        self.runner.assert_not_called()

    def test_claim_collision(self):
        with self.assertRaises(FileExistsError):
            self.attempt(lambda: (self.folder/"spent").touch())
        self.runner.assert_not_called()

    def test_stale(self):
        with self.assertRaises(ValueError):
            self.attempt(lambda: (self.folder/"review.json").unlink() or
                         (self.folder/"review.json").write_bytes(b"changed"))
        self.runner.assert_not_called()

    def test_expired(self):
        with patch.object(local.time, "clock_gettime_ns", side_effect=[0, local.plan.TTL_NS]):
            with self.assertRaises(ValueError):
                self.attempt()
        self.runner.assert_not_called()

    def test_substitution(self):
        with self.assertRaises(ValueError):
            self.attempt(lambda: self.prepare(2))
        self.runner.assert_not_called()

    def test_no_overwrite(self):
        with self.assertRaises(ValueError):
            self.attempt(lambda: self.target.symlink_to(self.src))
        self.runner.assert_not_called()
        self.assertEqual(self.src.read_bytes(), self.raw)

    def test_bad_profile(self):
        for old, new in ((b"user-declared", b"unknown"), (b"PCM16", b"PCM24"),
                         (b"hivel=60", b"hivel=59"), (b"<region>", b"loop_mode=loop_continuous")):
            self.inputs = {k:v.replace(old, new) for k,v in fixture().items()}
            self.write()
            with self.assertRaises(ValueError):
                self.attempt()
        self.runner.assert_not_called()

    def test_unsafe_source(self):
        self.src.chmod(0o600)
        with self.assertRaises(ValueError):
            self.attempt()
        self.src.chmod(0o400)
        os.link(self.src, self.home/"link")
        with self.assertRaises(ValueError):
            self.attempt()
        self.runner.assert_not_called()

    def test_pin_change(self):
        self.runtime.side_effect = [self.home/"pkg", ValueError("changed")]
        with self.assertRaises(ValueError):
            self.attempt()
        self.runner.assert_not_called()

    def rejected(self, fault):
        self.fault = fault
        with self.assertRaises(ValueError):
            self.attempt()
        self.assertFalse(self.target.exists() or (self.folder/"receipt.json").exists())
        self.assertEqual(self.src.read_bytes(), self.raw)

    def test_extra(self):
        self.rejected("extra")

    def test_changed_metadata(self):
        self.rejected("opaque")

    def test_reverse_map(self):
        self.rejected("map")

    def test_reverse_pcm(self):
        self.prepare(2)
        self.rejected("pcm")

    def test_wrong_archive_pin(self):
        self.digest = "0"*64
        with self.assertRaises(ValueError):
            self.attempt()
        self.runner.assert_not_called()

    def test_destination_race(self):
        def compete(src, dst):
            Path(dst).write_bytes(b"keep")
            raise FileExistsError()
        with patch.object(os, "link", side_effect=compete):
            with self.assertRaises(FileExistsError):
                self.attempt()
        self.assertEqual(self.target.read_bytes(), b"keep")
        self.assertFalse((self.folder/"receipt.json").exists())

    def test_expired_during_reverse(self):
        def clock(_):
            return local.plan.TTL_NS if self.runner.call_count == 4 else 0
        with patch.object(local.time, "clock_gettime_ns", side_effect=clock):
            self.rejected("")

    def test_label_traversal(self):
        for label in ("../evil", "/unsafe", "SK_Nine", "S123A99\n"):
            with self.assertRaises(ValueError):
                local._convert(self.home, self.home, self.raw, 1, label, lambda: None)
        self.runner.assert_not_called()

    def test_low_disk(self):
        with patch.object(local.shutil, "disk_usage", return_value=MagicMock(free=32)):
            self.rejected("")
        self.runner.assert_not_called()


class Sandbox(unittest.TestCase):
    def test_command_and_logs(self):
        for note in ("Analyzing Performance: S123ABC", "Analyzing Performance: SK_Nine",
                     "does not contain performances", "ConvertWithMoss 22.2.0"):
            with tempfile.TemporaryDirectory() as work:
                root = Path(work)

                def invoke(cmd, **kw):
                    self.assertEqual(cmd[0], "/usr/bin/bwrap")
                    for flag in ("--unshare-all", "--new-session", "--die-with-parent", "--clearenv"):
                        self.assertIn(flag, cmd)
                    self.assertEqual(cmd[-2:], ["/input", "/output"])
                    kw["stdout"].write(f"ConvertWithMoss 22.2.0\n{note}\nFinished. \n".encode())
                    proc = MagicMock()
                    proc.__enter__.return_value.wait.return_value = 0
                    return proc

                with patch.object(local.subprocess, "Popen", side_effect=invoke):
                    with (contextlib.nullcontext() if note.endswith("S123ABC")
                          else self.assertRaises(ValueError)):
                        local.run(root/"pkg", root/"src", root/"dst",
                                  ("-pYsfcSourceType=1",), "S123ABC")


@unittest.skipUnless(os.environ.get("SK_LOCAL_TEST_KIT"), "requires permitted offline runtime")
class Integration(unittest.TestCase):
    def test_real(self):
        from .map_qualification import synthetic
        home = Path(os.environ["SK_LOCAL_TEST_KIT"])
        local.fw.private(home)
        local.runtime(home)
        for channels in (1, 2):
            with tempfile.TemporaryDirectory(dir=home) as tmp:
                data, _, hashes = local._convert(home, Path(tmp), synthetic(channels, 4),
                                                channels, "SDECA01", lambda: None)
                self.assertEqual(len(hashes), 2)
                self.assertGreater(len(data), 10000)
