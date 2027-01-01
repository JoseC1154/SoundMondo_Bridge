# FILE: experiments/sample_kitchen/test_diagnostic_worker.py
"""Synthetic proof only. The real converter test requires explicit opt-in."""
from dataclasses import replace
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from . import diagnostic_worker as worker, moss, conversion_plan as plan
from .test_moss import fixture, pack


@unittest.skipUnless(os.getenv("SK_RUN_PINNED") == "yes", "requires isolated pinned Linux kit")
class Actual(unittest.TestCase):
    def test_four_cli_jobs(self):
        home = Path(os.environ["SK_DIAGNOSTIC_HOME"])
        seen = set()
        for profile in ("mono", "stereo")*2:
            capability, channels, archive, output = worker.PROFILES[profile]
            cmd = [sys.executable, "-B", "-m", worker.__name__, profile]
            with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
                doc = bytearray()
                while True:
                    line = p.stdout.readline()
                    self.assertTrue(line)
                    if line.startswith(b"To run"):
                        break
                    doc.extend(line)
                    self.assertLess(len(doc), 8192)
                ticket = moss.sha(doc)
                review = json.loads(doc)
                target = home/review["ticket"]/"SK_Nine.X7L"
                self.assertNotIn(ticket, seen)
                seen.add(ticket)
                self.assertEqual(review["destination"], str(target))
                self.assertEqual(review["expected_sha256"], output)
                self.assertEqual(review["plan"]["worker"], worker.LOCAL)
                self.assertEqual(review["plan"]["capability"], capability)
                self.assertEqual(review["plan"]["archive_sha256"], archive)
                self.assertEqual(review["profile"], profile)
                self.assertTrue(line.rstrip().endswith(ticket.encode()))
                receipt, _ = p.communicate(f"APPROVE {ticket}\n".encode(), timeout=135)
                self.assertEqual(p.returncode, 0)
            result = json.loads(receipt)
            self.assertEqual(result["ticket"], ticket)
            self.assertEqual(result["blocks"], 9*channels)
            self.assertFalse(result["playback_verified"])
            self.assertEqual(moss.sha(target.read_bytes()), output)
            self.assertEqual(result["sha256"], output)
            self.assertEqual(target.stat().st_mode & 0o777, 0o600)
            self.assertEqual((target.parent/"spent").read_text(), ticket)
            self.assertEqual(moss.sha((home/(profile+".zip")).read_bytes()), archive)
            print(profile, target.parent.name, output, flush=True)


class Boundary(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.cli = self.home/"pkg/opt/convertwithmoss/bin/ConvertWithMoss"
        self.cli.parent.mkdir(parents=True)
        self.cli.write_bytes(b"placeholder")
        self.raw = pack(fixture().items())
        (self.home/"mono.zip").write_bytes(self.raw)
        self.enterContext(patch.object(worker, "LAUNCHER", moss.sha(b"placeholder")))
        self.enterContext(patch.object(worker, "RUNTIME", worker.runtime_pin(self.home/"pkg")))
        self.enterContext(patch.dict(worker.PROFILES, mono=(plan.CAPABILITY, 1,
                                                           moss.sha(self.raw), moss.REFERENCE)))
        self.convert = self.enterContext(patch.object(moss, "convert", side_effect=OSError))
        self.job = self.issue()

    def issue(self):
        return worker.Diagnostic(self.home, "mono")

    def test_unauthorized(self):
        for consent, remote in [(1, False), (False, False), (True, True), (True, 0)]:
            j = self.issue()
            with self.assertRaises(ValueError):
                j.execute(j.binding, consent=consent, remote_audio=remote)
            with self.assertRaises(FileExistsError):
                j.execute(j.binding, consent=True)
        self.convert.assert_not_called()

    def test_wrong_binding_and_profile(self):
        for profile in ("../mono", "remote", "stereo", None):
            with self.assertRaises((ValueError, FileNotFoundError)):
                worker.Diagnostic(self.home, profile)
        with self.assertRaises(ValueError):
            self.job.execute(self.issue().binding, consent=True)
        for k, v in (("worker", plan.PROFILES[1]), ("capability", plan.STEREO),
                     ("destination", "/tmp"), ("archive_sha256", "0"*64)):
            j = self.issue()
            j.review = replace(j.review, **{k:v})
            with self.assertRaises(ValueError):
                j.execute(j.binding, consent=True)
        self.convert.assert_not_called()

    def test_expired(self):
        with patch.object(worker.time, "clock_gettime_ns", return_value=self.job.deadline):
            with self.assertRaisesRegex(ValueError, "Expired"):
                self.job.execute(self.job.binding, consent=True)
        self.convert.assert_not_called()

    def test_deadline_during_final_link_or_directory_sync(self):
        # Real link and fsync, stub only the conversion and fixture checks.
        payload = b"timing fixture"
        digest = moss.sha(payload)

        def convert(src, approved, cli, pin, dest, **kwargs):
            dest.write_bytes(payload)
            return digest

        self.convert.side_effect = convert
        self.enterContext(patch.dict(worker.PROFILES, mono=(plan.CAPABILITY, 1,
                                                           moss.sha(self.raw), digest)))
        self.enterContext(patch.object(moss, "library"))
        link, fsync = os.link, os.fsync
        for stage in ("link", "sync"):
            for clock in ("monotonic_ns", "clock_gettime_ns"):
                with self.subTest(stage=stage, clock=clock):
                    job = self.issue()
                    deadline = job.deadline if clock == "clock_gettime_ns" else job.review.expires_ns
                    synced = []

                    def final_link(src, dst):
                        if stage == "link" and dst == job.target:
                            now.return_value = deadline
                        link(src, dst)

                    def final_sync(fd):
                        if stat.S_ISDIR(os.fstat(fd).st_mode) and job.target.exists():
                            if stage == "sync":
                                now.return_value = deadline
                            synced.append(os.fstat(fd).st_ino)
                        fsync(fd)

                    with (patch.object(job.preview, "compare_fixture"),
                          patch.object(worker.time, clock, return_value=deadline-1) as now,
                          patch.object(os, "link", final_link), patch.object(os, "fsync", final_sync)):
                        with self.assertRaisesRegex(ValueError, "Expired"):
                            job.execute(job.binding, consent=True)
                    self.assertEqual(synced, [job.folder.stat().st_ino])
                    self.assertEqual(job.target.read_bytes(), payload)
                    self.assertEqual((job.folder/"spent").read_text(), job.binding)
                    with self.assertRaises(ValueError):
                        job.execute(job.binding, consent=True)

    def test_interrupted_or_failed(self):
        for exc in (KeyboardInterrupt, OSError):
            j = self.issue()
            self.convert.side_effect = exc
            with self.assertRaises(exc):
                j.execute(j.binding, consent=True)
            self.assertFalse(j.target.exists())
            with self.assertRaises(FileExistsError):
                j.execute(j.binding, consent=True)
        self.assertEqual(self.convert.call_count, 2)

    def test_spent_link(self):
        (self.job.folder/"spent").symlink_to(self.cli)
        with self.assertRaises(FileExistsError):
            self.job.execute(self.job.binding, consent=True)
        self.assertEqual(self.cli.read_bytes(), b"placeholder")
        self.convert.assert_not_called()

    def test_existing_target(self):
        self.job.target.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            self.job.execute(self.job.binding, consent=True)
        self.assertEqual(self.job.target.read_bytes(), b"keep")
        self.convert.assert_not_called()

    def test_wrong_result(self):
        def altered(src, digest, cli, pin, dest, **kwargs):
            dest.write_bytes(b"wrong")
            return moss.REFERENCE
        self.convert.side_effect = altered
        with self.assertRaises(ValueError):
            self.job.execute(self.job.binding, consent=True)
        self.assertFalse(self.job.target.exists())

    def test_runtime_or_input_change(self):
        extra = self.cli.parent/"unexpected"
        extra.write_bytes(b"extra")
        with self.assertRaises(ValueError):
            self.job.execute(self.job.binding, consent=True)
        extra.unlink()
        j = self.issue()
        (self.home/"mono.zip").write_bytes(self.raw+b"!")
        with self.assertRaises(ValueError):
            j.execute(j.binding, consent=True)
        self.convert.assert_not_called()

    def test_concurrent_claim(self):
        # Fork independent copies of the live FT state. Only the durable
        # filesystem guard coordinates them. The winning converter fails.
        children = []
        for _ in range(4):
            pid = os.fork()
            if not pid:
                try:
                    self.job.execute(self.job.binding, consent=True)
                except FileExistsError:
                    os._exit(2)
                except OSError:
                    os._exit(1 if self.convert.call_count == 1 else 3)
                except BaseException:
                    os._exit(4)
                os._exit(5)
            children.append(pid)
        results = [os.waitstatus_to_exitcode(os.waitpid(p, 0)[1]) for p in children]
        self.assertEqual(sorted(results), [1,2,2,2])
        with self.assertRaises(FileExistsError):
            self.job.execute(self.job.binding, consent=True)
