# FILE: experiments/sample_kitchen/test_conversion_plan.py
"""Single-session model tests. No process, service or external data."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from . import conversion_plan as plan
from .test_moss import fixture, pack


class Rehearsal(unittest.TestCase):
    def setUp(self):
        self.raw = pack(fixture().items())
        self.local, self.remote = plan.PROFILES
        self.job = plan.Preview()
        self.clock = patch.object(plan, "monotonic_ns", return_value=1).start()
        self.addCleanup(patch.stopall)
        self.review = self.job.prepare(self.raw, self.local)
        self.key = self.review.binding

    def test_receipt(self):
        r = self.review
        self.assertEqual(r.archive_sha256, plan.moss.sha(self.raw))
        self.assertEqual((r.requested_library, r.requested_performance), ("SK_Nine",)*2)
        self.assertEqual((r.actual_library, r.actual_performance), (None, None))
        self.assertIn("collide", r.warning)
        self.assertIn("no-overwrite", r.destination)
        self.assertEqual(self.job.state, "review")
        self.assertNotIn(self.raw, vars(self.job).values())

    def test_binding(self):
        for field in ("archive_sha256", "worker", "capability", "destination",
                      "sequence", "expires_ns", "requested_library", "requested_performance"):
            r = self.job.prepare(self.raw, self.local)
            with self.assertRaises(ValueError):
                self.job.approve(replace(r, **{field: "changed"}).binding, consent=True)
            self.assertEqual(self.job.state, "failed")

    def test_format_and_bounds(self):
        for name in ("SK_Nine.sfz", "SK_Nine.json", "SK60v80.wav"):
            data = fixture()
            data[name] = data[name][:-1]+b"!"
            with self.assertRaises(ValueError):
                plan.inspect(pack(data.items()))
        for raw in (b"", None, bytearray(self.raw), bytes(24*plan.moss.MIB+1),
                    b"{}", self.raw[:-1], pack(list(fixture().items())[:-1])):
            with self.assertRaises(ValueError):
                self.job.prepare(raw, self.local)
            self.assertEqual(self.job.state, "ineligible")

    def test_rehashed_declarations(self):
        for key, value in (("notes", [40, 55]), ("velocities", [101, 126]),
                           ("pitch_hint_hz", 440), ("root", 61), ("encoding", "PCM24"),
                           ("rate", 48000), ("channels", 2), ("sha256", "a"*64)):
            data = fixture()
            doc = json.loads(data["SK_Nine.json"])
            del doc["metadata_sha256"]
            doc["slots"][0][key] = value
            doc["metadata_sha256"] = plan.moss.sha(plan.moss.canonical(doc))
            data["SK_Nine.json"] = plan.moss.canonical(doc)
            with self.assertRaises(ValueError):
                plan.inspect(pack(data.items()))

    def test_consent(self):
        for worker, consent, send in ((self.local,1,False),(self.local,True,True),
                                      (self.remote,True,False),(self.remote,False,True),
                                      (self.remote,True,1)):
            key = self.job.prepare(self.raw, worker).binding
            with self.assertRaises(ValueError):
                self.job.approve(key, consent=consent, remote_audio=send)
            self.assertEqual(self.job.state, "cancelled")
        key = self.job.prepare(self.raw, self.remote).binding
        self.job.approve(key, consent=True, remote_audio=True)
        self.job.consume(key, self.raw, self.remote)
        self.assertEqual(self.job.state, "consumed")

    def test_revoke_on_revision(self):
        self.job.approve(self.key, consent=True)
        new = self.job.prepare(self.raw, self.local)
        self.assertNotEqual(new.binding, self.key)
        with self.assertRaises(ValueError):
            self.job.consume(self.key, self.raw, self.local)
        with self.assertRaises(ValueError):
            self.job.prepare(self.raw, "/path")
        self.assertEqual(self.job.state, "ineligible")

    def test_stale_inputs(self):
        for raw, worker in ((self.raw, self.remote), (self.raw+b"!", self.local)):
            key = self.job.prepare(self.raw, self.local).binding
            self.job.approve(key, consent=True)
            with self.assertRaises(ValueError):
                self.job.consume(key, raw, worker)
            self.assertEqual(self.job.state, "failed")

    def test_terminal(self):
        for reason in ("cancelled", "failed"):
            key = self.job.prepare(self.raw, self.local).binding
            self.job.approve(key, consent=True)
            self.job.consume(key, self.raw, self.local)
            self.job.stop(key, reason)
            with self.assertRaises(ValueError):
                self.job.compare_fixture(key, b"fake")
            self.assertEqual(self.job.state, reason)

    def test_deadline(self):
        for n in range(3):
            self.clock.return_value = 1
            r = self.job.prepare(self.raw, self.local)
            if n:
                self.job.approve(r.binding, consent=True)
            if n == 2:
                self.job.consume(r.binding, self.raw, self.local)
            self.clock.return_value = r.expires_ns-1
            self.assertNotEqual(self.job.state, "expired")
            self.clock.return_value += 1
            self.assertEqual(self.job.state, "expired")
            with self.assertRaises(ValueError):
                self.job.compare_fixture(r.binding, b"fake")

    def test_concurrent_consume(self):
        self.job.approve(self.key, consent=True)

        def attempt(_):
            try:
                self.job.consume(self.key, self.raw, self.local)
                return 1
            except ValueError:
                return 0

        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(sum(pool.map(attempt, range(8))), 1)

    def test_only_pinned_result(self):
        data = bytes(801795)
        with patch.object(plan.moss, "REFERENCE", plan.moss.sha(data)):
            for paired, payload, stale in ((False,data,False),(True,data,True),
                                            (True,data[:-1]+b"!",False),(True,data,False)):
                r = self.job.prepare(self.raw, self.local)
                self.job.approve(r.binding, consent=True)
                self.job.consume(r.binding, self.raw, self.local)
                with patch.object(plan.moss, "FC", r.archive_sha256 if paired else "unpaired"):
                    if not paired or stale or payload != data:
                        with self.assertRaises(ValueError):
                            self.job.compare_fixture(self.key if stale else r.binding, payload)
                        self.assertEqual(self.job.state, "failed")
                    else:
                        self.job.compare_fixture(r.binding, payload)
                        self.assertEqual(self.job.state, "fixture-bytes-only")
                    with self.assertRaises(ValueError):
                        self.job.compare_fixture(r.binding, data)

    def test_explicit_capability(self):
        stereo = pack(fixture(2).items())
        for raw, cap in ((stereo, plan.CAPABILITY), (self.raw, plan.STEREO),
                         (stereo, "stereo"), (self.raw, True)):
            with self.assertRaises(ValueError):
                self.job.prepare(raw, self.local, capability=cap)
            self.assertEqual(self.job.state, "ineligible")
        for raw, worker, cap in ((self.raw, self.remote, plan.STEREO),
                                 (stereo, self.remote, plan.CAPABILITY),
                                 (stereo, self.local, plan.STEREO)):
            r = self.job.prepare(stereo, self.remote, capability=plan.STEREO)
            self.assertEqual(r.capability, plan.STEREO)
            self.job.approve(r.binding, consent=True, remote_audio=True)
            with self.assertRaises(ValueError):
                self.job.consume(r.binding, raw, worker, capability=cap)
            self.assertEqual(self.job.state, "failed")

    def test_stereo_consent_and_expiry(self):
        raw = pack(fixture(2).items())
        r = self.job.prepare(raw, self.remote, capability=plan.STEREO)
        with self.assertRaises(ValueError):
            self.job.approve(r.binding, consent=True)
        r = self.job.prepare(raw, self.remote, capability=plan.STEREO)
        self.job.approve(r.binding, consent=True, remote_audio=True)
        self.clock.return_value = r.expires_ns
        with self.assertRaises(ValueError):
            self.job.consume(r.binding, raw, self.remote, capability=plan.STEREO)
        self.assertEqual(self.job.state, "expired")

    def test_invalid_stereo(self):
        files = fixture(2)
        key = "SK48v120.wav"
        for wav in (fixture()[key], files[key][:-1], files[key][:-1]+b"!",
                    files["SK60v120.wav"]):
            with self.assertRaises(ValueError):
                plan.inspect(pack({**files, key:wav}.items()), capability=plan.STEREO)
        with self.assertRaises(ValueError):
            plan.inspect(pack(list(files.items())[1:]), capability=plan.STEREO)

    @unittest.skipUnless(os.getenv("SK_REVIEW_ZIP") and os.getenv("SK_REVIEW_X7L"),
                         "optional existing offline diagnostic pair")
    def test_existing_pair(self):
        raw = Path(os.environ["SK_REVIEW_ZIP"]).read_bytes()
        payload = Path(os.environ["SK_REVIEW_X7L"]).read_bytes()
        cap = plan.STEREO if plan.moss.sha(raw) == plan.moss.STEREO_ARCHIVE else plan.CAPABILITY
        for data in (payload[:-1]+bytes([payload[-1]^1]), payload):
            r = self.job.prepare(raw, self.local, capability=cap)
            self.job.approve(r.binding, consent=True)
            self.job.consume(r.binding, raw, self.local, capability=cap)
            if data != payload:
                with self.assertRaises(ValueError):
                    self.job.compare_fixture(r.binding, data)
                self.assertEqual(self.job.state, "failed")
            else:
                self.job.compare_fixture(r.binding, data)
                self.assertEqual(self.job.state, "fixture-bytes-only")
                with self.assertRaises(ValueError):
                    self.job.compare_fixture(r.binding, data)
