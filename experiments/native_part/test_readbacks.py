# FILE: experiments/native_part/test_readbacks.py
"""Synthetic formatting and field values only. No user captures or equipment."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from legacy_m6_envelope import HEADER, FOOTER, VERSION, VERSION_120, awm2_schema
from . import readbacks as r


def rows(dusk=False, edited=False):
    n = 2 if dusk else 1
    data = {k: bytearray(size) for k, size in awm2_schema(n)
            if k[0] < 32 or (dusk and k[0] == 32)}
    data[VERSION] = bytearray(VERSION_120)
    top = 47+n
    for row, lengths in enumerate(([82, 70], [39]*8, [76]*8)):
        for i, size in enumerate(lengths):
            data[bytes([top, row, i, 0])] = bytearray(size)
    data[bytes([top, 0, 0, 0])][61] = 66 if dusk else 12
    mix = data[bytes.fromhex("10000200")]
    if dusk:
        data[bytes.fromhex("31020000")][49] = 64
        if edited:
            mix[17], mix[21] = 36, 54
            route = data[bytes.fromhex("10050000")]
            route[1], route[3], route[5], route[16], route[17] = 1, 8, 55, 1, 12
    else:
        data[bytes.fromhex("30020600")][49] = 72 if edited else 80
        mix[21] = 21 if edited else 12
    return data


def packet(k, payload=b""):
    body = b"\x0d"+k+payload
    return bytes.fromhex("f043007f1c")+bytes(divmod(len(body), 128))+body+bytes([-sum(body)%128, 247])


def dump(data):
    return packet(HEADER)+b"".join(packet(k, v) for k, v in data.items()
                                   if k not in (HEADER, FOOTER))+packet(FOOTER)


def compare(a, b, case="velvet"):
    return r.compare(a, b, original_sha256=sha256(a).hexdigest(),
                     draft_sha256=sha256(b).hexdigest(), case=case)


class Pairs(unittest.TestCase):
    def test_velvet(self):
        result = compare(dump(rows()), dump(rows(edited=True)))
        self.assertEqual(result["partial_checks"], dict(algorithm_13=True, op7=True, reverb_send=True))
        self.assertEqual(result["outside_velvet_fields"], [])
        self.assertEqual(result["changed"]["30020600"]["first_offsets"], [49])
        self.assertFalse(result["hardware_qualified"] or result["export_authorized"])

    def test_dusk(self):
        a, b = rows(True), rows(True, True)
        report = compare(dump(a), dump(b), "dusk")
        self.assertEqual(len(report["partial_checks"]), 5)
        self.assertTrue(all(report["partial_checks"].values()))
        b[bytes.fromhex("10050000")][17] = 11
        b[bytes.fromhex("10050100")][1:6] = bytes([1, 0, 9, 0, 51])
        checks = compare(dump(a), dump(b), "dusk")["partial_checks"]
        self.assertFalse(checks["assign1_volume_plus12"] or checks["assign2_variation_absent"])

    def test_expanded(self):
        a = rows(True)
        for i in range(8, 18):
            for row in range(5):
                a[bytes([32, row, i, 0])] = a[bytes([32, row, 0, 0])]
        a = {k: a[k] for k in [k for k in a if k[0] < 32] + sorted(k for k in a if k[0] >= 32)}
        report = compare(dump(a), dump(rows(True, True)), "dusk")
        self.assertTrue(report["original"]["observed_layout"])
        self.assertEqual(report["original"]["ordered_inventory"], r.PROFILES[r.DONOR][2])
        self.assertIsNone(report["original"]["known_native"])
        self.assertEqual(len(report["missing"]), 50)
        self.assertTrue(report["partial_checks"]["retained_warm_op1"])
        del a[bytes([32, 2, 8, 0])]
        self.assertFalse(compare(dump(a), dump(rows(True)), "dusk")["partial_checks"])

    def test_order(self):
        data = rows()
        result = compare(dump(data), dump(dict(reversed(data.items()))))
        self.assertTrue(result["identical_keyed_payloads"])
        self.assertFalse(result["same_order"] or result["identical_bytes"])
        self.assertEqual(result["original"]["keyed_inventory"], result["draft"]["keyed_inventory"])

    def test_incomplete(self):
        a, b = rows(), rows()
        del b[bytes.fromhex("10050100")]
        b[bytes.fromhex("70000000")] = b"x"
        b[bytes.fromhex("30020600")].pop()
        report = compare(dump(a), dump(b))
        self.assertEqual(report["missing"], ["10050100"])
        self.assertEqual(report["extra"], report["draft"]["unknown_blocks"])
        self.assertEqual(report["draft"]["wrong_sizes"], {"30020600": [76, 75]})
        self.assertFalse(report["partial_checks"])

    def test_unknown_and_collateral(self):
        b = rows(edited=True)
        b[bytes.fromhex("30020600")][3] = 9
        b[bytes.fromhex("06000000")][0] = 65
        result = compare(dump(rows()), dump(b))
        self.assertEqual(result["outside_velvet_fields"], ["06000000", "30020600"])
        b[bytes.fromhex("70000000")] = b"x"
        self.assertFalse(compare(dump(b), dump(b))["partial_checks"])

    def test_invalid_words(self):
        for addr, offset, value in (("30020600", 49, 100), ("10000200", 20, 1),
                                    ("30000000", 61, 88), ("00007f00", 1, 2)):
            b = rows()
            b[bytes.fromhex(addr)][offset] = value
            self.assertIsNone(compare(dump(rows()), dump(b))["draft_fields"])

    def test_wire(self):
        a = dump(rows())
        for bad in (packet(HEADER)+packet(FOOTER), a[:-1], a[14:], a+b"x", a[:-14]+packet(VERSION, VERSION_120)+a[-14:],
                    a[:-14]+packet(bytes.fromhex("06001100"))+a[-14:], b"x"*(r.LIMIT+1)):
            with self.assertRaises(ValueError):
                compare(a, bad)
        for i in (0, 2, 6, 7, 12, 26):
            with self.assertRaises(ValueError):
                compare(a, a[:i]+bytes([a[i]^1])+a[i+1:])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            a, b = (Path(folder)/x for x in ("before.syx", "after.syx"))
            a.write_bytes(dump(rows()))
            b.write_bytes(dump(rows(edited=True)))
            cmd = [sys.executable, "-B", "-m", "experiments.native_part.readbacks", str(a), str(b),
                   "--case", "velvet", "--original-sha256", sha256(a.read_bytes()).hexdigest(),
                   "--draft-sha256", sha256(b.read_bytes()).hexdigest()]
            p = subprocess.run(cmd, capture_output=True, check=True)
            self.assertTrue(json.loads(p.stdout)["partial_checks"]["op7"])
            self.assertNotIn(str(a).encode(), p.stdout)
            self.assertEqual(b.read_bytes(), dump(rows(edited=True)))
            self.assertEqual(set(Path(folder).iterdir()), {a, b})
            b.write_bytes(a.read_bytes())
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 2)
            b.unlink()
            b.symlink_to(a)
            cmd[-1] = cmd[-3]
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 2)
