# FILE: experiments/awm2_pair/test_check.py
import os
from pathlib import Path
import unittest

from .check import report


class Bounds(unittest.TestCase):
    def test_missing(self):
        with self.assertRaises(ValueError):
            report([])

    def test_oversize(self):
        with self.assertRaises(ValueError):
            report([bytes(17523)])


@unittest.skipUnless(os.getenv('AWM2_CONTROLS'), 'Six private captures required')
class SixControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = [p.read_bytes() for p in Path(os.environ['AWM2_CONTROLS']).glob('*.syx')
                    if p.stat().st_size == 17522]

    def test_matrix(self):
        result = report(self.data)
        self.assertEqual(result, report(reversed(self.data)))
        self.assertFalse(result['qualified'])
        self.assertEqual(result['reversible_init_trials'], 2)
        pairs = result['pairs']
        self.assertEqual(len(pairs), 15)
        self.assertEqual(sum(p['common'] > 0 for p in pairs), 15)
        self.assertEqual(sum(p['part'] == p['engine'] == 0 for p in pairs), 6)
        self.assertEqual(min(p['changed'] for p in pairs if p['engine']), 123)
        self.assertEqual(result['profiles']['3ffdc006']['active_waves'], [2311, 2311, 2175])

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, 'repeated'):
            report(self.data[:5] + self.data[:1])

    def test_repaired_change(self):
        bad = bytearray(self.data[0])
        start = bad.index(247)+1
        end = bad.index(247, start)
        start = end+1
        end = bad.index(247, start)
        bad[start+12] ^= 1
        bad[end-1] = -sum(bad[start+7:end-1]) % 128
        with self.assertRaisesRegex(ValueError, 'Unknown'):
            report([bytes(bad)] + self.data[1:])

    def test_reordered_equal_size_rows(self):
        frames = self.data[0].split(b'\xf7')
        i,j = [n for n,x in enumerate(frames) if x[8:10] == bytes((16,4))][:2]
        frames[i],frames[j] = frames[j],frames[i]
        with self.assertRaisesRegex(ValueError, 'inventory'):
            report([b'\xf7'.join(frames)] + self.data[1:])
