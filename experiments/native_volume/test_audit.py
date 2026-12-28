# FILE: experiments/native_volume/test_audit.py
"""Tests only use authorized native data via SMBRIDGE_JOSE_EDIT."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from . import audit as subject


def edit(data, address, offset, value=None):
    """Test-only corruption with a repaired checksum. Offset relative to payload."""
    result = bytearray(data)
    start = 0
    while result[start+8:start+12] != bytes.fromhex(address):
        start = result.index(247, start) + 1
    check = result.index(247, start) - 1
    at = start + 12 + offset
    result[at] = result[at] ^ 1 if value is None else value
    result[check] = (-sum(result[start+7:check])) & 127
    return bytes(result)


class InputTests(unittest.TestCase):
    def test_range_and_types(self):
        for v in (-1, 128, True, False, None, '67', 67.0):
            with self.assertRaisesRegex(ValueError, 'integer volume'):
                subject.audit(b'', v)

    def test_no_field_or_engine_selector(self):
        for key in ('engine', 'field', 'part', 'address', 'output'):
            with self.assertRaises(TypeError):
                subject.audit(b'', 67, **{key: 'unknown'})

    def test_length(self):
        for data in (b'', bytes(subject.SIZE - 1), bytes(subject.SIZE + 1)):
            with self.assertRaisesRegex(ValueError, '82025'):
                subject.audit(data, 67)


@unittest.skipUnless(os.environ.get('SMBRIDGE_JOSE_EDIT'), 'Requires authorized Jose Edit')
class FixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = Path(os.environ['SMBRIDGE_JOSE_EDIT']).resolve()
        cls.data = cls.path.read_bytes()
        subject.audit(cls.data, 78)

    def test_every_level_and_inverse(self):
        for level in range(128):
            result = subject.audit(self.data, level)
            self.assertEqual(result['changed_bytes'], 0 if level == 78 else 2)
            self.assertTrue(result['byte_exact_reversal'])
        self.assertEqual(self.path.read_bytes(), self.data)

    def test_independent_field_location(self):
        self.assertEqual(subject._inspect(self.data, 78), (48237, 48314))
        trial = edit(self.data, '16000200', 17, 67)
        self.assertEqual(subject._verify(self.data, trial, 67), 2)
        self.assertEqual(edit(trial, '16000200', 17, 78), self.data)
        with self.assertRaisesRegex(ValueError, 'volume'):
            subject.audit(trial, 67)

    def test_missing_duplicate_reordered(self):
        head, *frames = [f + b'\xf7' for f in self.data.split(b'\xf7')[:-1]]
        with self.assertRaises(ValueError):
            subject.audit(head + b''.join(frames[1:]), 67)
        i, j = [n for n, f in enumerate(frames) if f[8:10] == bytes((22, 4))][:2]
        frames[i], frames[j] = frames[j], frames[i]
        with self.assertRaisesRegex(ValueError, 'inventory'):
            subject.audit(head + b''.join(frames), 67)
        frames[i] = frames[j]
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            subject.audit(head + b''.join(frames), 67)

    def test_repaired_unapproved_changes(self):
        for address, offset in [('06000000', 0), ('16000200', 21), ('36020000', 1)]:
            bad = edit(self.data, address, offset)
            with self.assertRaisesRegex(ValueError, 'fingerprint'):
                subject.audit(bad, 67)
            with self.assertRaisesRegex(ValueError, 'Unexpected byte changes'):
                subject._verify(self.data, edit(bad, '16000200', 17, 67), 67)

    def test_repaired_engine_address(self):
        bad = edit(self.data, '36020000', -4, 0x46)
        with self.assertRaisesRegex(ValueError, 'inventory'):
            subject.audit(bad, 67)

    def test_bad_wire(self):
        for index, mask in [(0, 1), (2, 1), (6, 1), (7, 1), (12, 1),
                            (13, 1), (48237, 128), (-1, 1)]:
            bad = bytearray(self.data)
            bad[index] ^= mask
            with self.assertRaises(ValueError):
                subject.audit(bytes(bad), 67)

    def test_cli(self):
        def run(*args):
            return subprocess.run([sys.executable, '-B', '-m', 'experiments.native_volume.audit',
                                   str(self.path), '--volume', *args], capture_output=True, text=True)
        result = run('67')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout), dict(part=7, field='volume', start=78,
                         trial=67, restored=78, packets=1191, changed_bytes=2, byte_exact_reversal=True))
        for args in [('128',), ('-1',), ('67', '--field', 'pan'), ('67', '--engine', 'unknown')]:
            result = run(*args)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, '')
