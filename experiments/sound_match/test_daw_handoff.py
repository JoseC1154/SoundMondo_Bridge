# FILE: experiments/sound_match/test_daw_handoff.py
# SoundMondo Bridge | synthetic manual-print tests | source signature: smbridge-daw-tests-v1
from itertools import permutations
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import daw_handoff as daw
from test_compare import tone, wav


class Handoff(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.folder = root / "session"
        self.a, self.b = root / "private-a", root / "private-b"
        self.a.write_bytes(b"synthetic revision A")
        self.b.write_bytes(b"synthetic revision B")
        result = self.cli("prepare")
        self.token = result["plan_sha256"]
        self.files = [self.folder / row["file"] for row in result["plan"]["prints"]]
        self.plan = self.folder / "plan.json"
        self.receipt = self.folder / "receipt.json"

    def cli(self, action, code=0, flag="--synthetic"):
        cmd = [sys.executable, "-B", daw.__file__, action, self.folder, self.a, self.b, flag]
        if action != "prepare":
            cmd += ["--plan-sha256", self.token]
        p = subprocess.run(cmd, capture_output=True, timeout=20)
        self.assertEqual(p.returncode, code, p.stderr)
        self.assertNotIn(b"private-", p.stdout)
        r = json.loads(p.stdout)
        if code:
            self.assertEqual(r["status"], "rejected")
            self.assertFalse(r["gain_authorized"])
            self.assertNotIn("analysis", r)
        return r

    def prints(self):
        for path, gain in zip(self.files, (.3, .301, .15)):
            path.write_bytes(wav(tone(gain)))

    def run_measure(self):
        return daw.measure(self.folder, self.a, self.b, self.token, "synthetic-test")

    def test_cli(self):
        self.prints()
        r = self.cli("measure")
        self.assertEqual(json.loads(self.receipt.read_bytes()), r)
        self.assertEqual(r["plan"]["protocol"]["note"], 60)
        self.assertEqual(r["analysis"]["declared_evidence"], "synthetic-test")
        self.assertAlmostEqual(r["analysis"]["B_minus_A"]["sustain_db"], -6.0206, places=4)
        self.assertFalse(r["gain_authorized"] or r["authenticated"] or r["analysis"]["engine_verified"])
        for k, path in zip(daw.ORDER, self.files):
            row = r["analysis"]["passes"][k]
            self.assertEqual(row["wav_sha256"], daw.digest(path.read_bytes()))
            self.assertEqual(row["source_sha256"], daw.digest((self.b if k == "B" else self.a).read_bytes()))
        self.assertEqual(self.cli("verify")["status"], "remeasured_match")
        self.cli("measure", 1)
        self.cli("prepare", 1)
        self.assertEqual(json.loads(self.receipt.read_bytes()), r)
        r["gain_authorized"] = True
        self.receipt.write_bytes(daw.canonical(r))
        self.cli("verify", 1)

    def test_swapped_after_receipt(self):
        self.prints()
        self.cli("measure")
        a, repeat, _ = self.files
        x, y = a.read_bytes(), repeat.read_bytes()
        a.write_bytes(y)
        repeat.write_bytes(x)
        self.cli("verify", 1)

    def test_plan_rejection(self):
        self.prints()
        raw = self.plan.read_bytes()
        for data in (raw.replace(b'"note":60', b'"note":61'),
                     raw.replace(b'"offline":true', b'"offline":1'),
                     raw.replace(b'"A2"', b'"B"'), b'{"job":1,' + raw[1:],
                     raw.replace(b'.wav', b'/../evil'), b'x'*4097):
            self.plan.write_bytes(data)
            self.token = daw.digest(data)
            with self.assertRaises(ValueError):
                self.run_measure()

    def test_sources_and_declaration(self):
        self.prints()
        self.cli("measure", 1, "--attest-manual-prints")
        self.a.write_bytes(b"changed")
        self.cli("measure", 1)
        self.a.write_bytes(self.b.read_bytes())
        with self.assertRaises(ValueError):
            daw.plan("0"*32, self.a, self.b, "operator-attested")
        self.assertFalse(self.receipt.exists())

    def test_audio_problems(self):
        self.prints()
        a, repeat, b = self.files
        for data in (b"", b"bad", bytes(daw.LIMIT+1), a.read_bytes(),
                     wav(tone(.1)), wav(tone(1)), wav(tone(0)), wav(tone(.3), 16)):
            repeat.write_bytes(data)
            with self.assertRaises(ValueError):
                self.run_measure()
        repeat.unlink()
        repeat.symlink_to(a)
        self.cli("measure", 1)
        self.assertFalse(self.receipt.exists())

    def test_stale_token_and_missing_print(self):
        self.cli("measure", 1)
        self.prints()
        self.token = "0"*64
        self.cli("measure", 1)
        self.assertFalse(self.receipt.exists())


    def test_duplicate_pcm_with_different_container(self):
        self.prints()
        a, repeat, _ = self.files
        original = a.read_bytes()
        extra = b"JUNK" + bytes([2, 0, 0, 0, 0, 0])
        wrapped = original[:4] + (len(original)+2).to_bytes(4, "little") + original[8:] + extra
        repeat.write_bytes(wrapped)
        with self.assertRaisesRegex(ValueError, "identical PCM"):
            self.run_measure()

    def test_signed_zero_duplicates_in_every_direction(self):
        originals = [wav(tone(g)) for g in (.300, .301, .302)]
        for src, dst in permutations(range(3), 2):
            with self.subTest(source=daw.ORDER[src], destination=daw.ORDER[dst]):
                for path, raw in zip(self.files, originals):
                    path.write_bytes(raw)
                changed = bytearray(originals[src])
                changed[47] ^= 0x80  # First float32 sample is silent.
                self.assertNotEqual(daw.digest(originals[src][44:]), daw.digest(changed[44:]))
                self.files[dst].write_bytes(changed)
                with self.assertRaisesRegex(ValueError, "identical decoded samples"):
                    self.run_measure()
                if (src, dst) == (0, 1):
                    self.cli("measure", 1)
                    self.assertFalse(self.receipt.exists())

    def test_nonzero_sample_differences_keep_exact_hashes(self):
        signal = tone()
        frame = 120001
        self.assertNotEqual(signal[frame, 1], 0)
        original = wav(signal)
        for i, path in enumerate(self.files):
            raw = bytearray(original)
            raw[44 + 8 * frame + 4] ^= i  # Low mantissa bits, right channel.
            if i:
                raw[47] ^= 0x80
            path.write_bytes(raw)
        receipt = self.cli("measure")
        self.assertFalse(receipt["fresh_capture_verified"])
        for role, path in zip(daw.ORDER, self.files):
            row = receipt["analysis"]["passes"][role]
            raw = path.read_bytes()
            self.assertEqual(row["wav_sha256"], daw.digest(raw))
            self.assertEqual(row["pcm_sha256"], daw.digest(raw[44:]))
        raw = bytearray(self.files[1].read_bytes())
        raw[47] ^= 0x80
        self.files[1].write_bytes(raw)
        self.cli("verify", 1)

    def test_declaration_cannot_be_changed(self):
        plan = daw.plan("a"*32, self.a, self.b, "operator-attested")
        self.assertEqual(plan["required_evidence"], "operator-attested")
        self.plan.write_bytes(daw.canonical(plan))
        self.token = daw.digest(self.plan.read_bytes())
        with self.assertRaisesRegex(ValueError, "declaration"):
            self.run_measure()
