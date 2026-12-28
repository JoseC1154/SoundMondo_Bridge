# FILE: experiments/native_part/test_audit.py
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from legacy_sync_probe import parse_dump
from . import audit as a


def repaired(frame, index):
    result = bytearray(frame)
    result[index] ^= 1
    result[-2] = -sum(result[7:-2]) % 128
    return bytes(result)


class Bounds(unittest.TestCase):
    def test_no_missing_input(self):
        for data in (b'', bytes(29172), bytearray(29171)):
            with self.assertRaises(ValueError):
                a.audit(data, b'')

    def test_no_other_slot(self):
        with self.assertRaises(ValueError):
            a._part({}, 0x10)


@unittest.skipUnless(os.getenv('DONOR') and os.getenv('REF'), 'Requires authorized captures')
class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(os.environ['DONOR']).read_bytes()
        cls.r = Path(os.environ['REF']).read_bytes()
        cls.frames = a._parse(cls.d, a.DONOR)
        cls.target = a._part(a._parse(cls.r, a.REFERENCE), 22)

    def test_independent_parser(self):
        donor = parse_dump(self.d, 13)
        reference = parse_dump(self.r, 13)
        source = {k: v for k, v in donor.items() if k[0] in (17, 49)}
        self.assertEqual(len(source), 116)
        diff = {}
        for k, value in source.items():
            other = reference[bytes([k[0]+5]) + k[1:]]
            self.assertEqual(len(value), len(other))
            if value != other:
                diff[k] = [i for i, (x, y) in enumerate(zip(value, other)) if x != y]
        self.assertEqual(len(diff.pop(bytes((17, 0, 0, 0)))), 19)
        self.assertEqual(diff, {bytes((17, 0, 1, 0)): [10], bytes((17, 0, 2, 0)): [17, 21, 23]})

    def test_roundtrip(self):
        for frame in a._part(self.frames, 17).values():
            trial = a._relocate(frame)
            self.assertEqual([i for i, (x, y) in enumerate(zip(frame, trial)) if x != y],
                             [8, len(frame)-2])
            self.assertEqual(a._relocate(trial, True), frame)

    def test_cli(self):
        run = subprocess.run([sys.executable, '-B', '-m', 'experiments.native_part.audit',
                              os.environ['DONOR'], os.environ['REF']], text=True, capture_output=True)
        self.assertEqual(run.returncode, 0)
        self.assertEqual(json.loads(run.stdout), dict(relocated=116, identical=113,
                         preserved_exceptions=3, unrelated=1075, exact_reference=True,
                         exact_inverse=True, single_part_host_qualified=False))

    def test_repaired_edits(self):
        for data, key in ((self.d, (49, 2, 0, 0)), (self.r, (6, 0, 3, 0))):
            frame = (self.frames if data == self.d else a._parse(self.r, a.REFERENCE))[key]
            bad = data.replace(frame, repaired(frame, 12), 1)
            with self.assertRaisesRegex(ValueError, 'identity'):
                a.audit(bad, self.r) if data == self.d else a.audit(self.d, bad)

    def test_unapproved_exceptions(self):
        moved = {tuple(f[8:12]): f for f in map(a._relocate, a._part(self.frames, 17).values())}
        for key in ((22, 0, 2, 0), (22, 3, 0, 0), (22, 5, 0, 0), (54, 2, 0, 0)):
            with self.assertRaisesRegex(ValueError, 'payload'):
                a._compare({**moved, key: repaired(moved[key], 12)}, self.target)

    def test_duplicate_order_and_truncation(self):
        x, y = [self.frames[17, 4, i, 0] for i in (0, 1)]
        for bad in (self.d.replace(x, y, 1), self.d.replace(x+y, y+x, 1), self.d[:-1],
                    bytes([0]) + self.d[1:], self.d[:-2] + bytes([128, 247])):
            self.assertNotEqual(bad, self.d)
            with self.assertRaises(ValueError):
                a.audit(bad, self.r)

    def test_incomplete_or_mixed(self):
        for key in ((49, 2, 7, 0), (17, 5, 31, 0)):
            frames = self.frames.copy()
            frames.pop(key)
            with self.assertRaises(ValueError):
                a._part(frames, 17)
        with self.assertRaises(ValueError):
            a._part({**self.frames, (33, 0, 0, 0): b''}, 17)
        with self.assertRaises(ValueError):
            a._relocate(self.frames[32, 0, 0, 0])
