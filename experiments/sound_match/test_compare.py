# FILE: experiments/sound_match/test_compare.py
# SoundMondo Bridge | render comparison tests | source signature: smbridge-render-tests-v1
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from compare import F0, FRAMES, LIMIT, RATE, decode, measure


def tone(gain=.3, harmonic=0, attack=.01, pitch=F0):
    t = np.arange(FRAMES) / RATE - 2
    phase = 2 * np.pi * pitch * t
    envelope = np.clip(np.minimum(t / attack, (1.2 - t) / .2), 0, 1)
    signal = gain * envelope * (np.sin(phase) + harmonic * np.sin(3 * phase))
    return np.column_stack((signal, signal))


def wav(x, bits=32):
    width = bits // 8
    if bits == 32:
        data = x.astype('<f4').tobytes()
    else:
        raw = np.rint(x * 2**(bits-1)).astype('<i4')
        data = raw.view('u1').reshape(-1, 4)[:, :width].tobytes()
    fmt = struct.pack('<HHIIHH', 3 if bits == 32 else 1, 2, RATE, RATE*2*width, 2*width, bits)
    chunks = b'fmt ' + struct.pack('<I', 16) + fmt + b'data' + struct.pack('<I', len(data)) + data
    return b'RIFF' + struct.pack('<I', 4 + len(chunks)) + b'WAVE' + chunks


class Comparison(unittest.TestCase):
    def cli(self, *blobs, invalid=False):
        with TemporaryDirectory() as directory:
            paths = []
            for i, blob in enumerate(blobs):
                path = Path(directory) / f'private-{i}.wav'
                path.write_bytes(blob)
                paths.append(str(path))
            if len(paths) == 3:
                paths.insert(2, '--repeat')
            run = subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('compare.py')),
                                  *paths, '--evidence', 'synthetic-test'],
                                 capture_output=True, text=True, timeout=30)
            self.assertEqual(run.returncode, 2 if invalid else 0, run.stderr + run.stdout)
            self.assertEqual(run.stderr, '')
            self.assertNotIn('private-', run.stdout)
            report = json.loads(run.stdout)
            self.assertEqual(report['status'], 'invalid' if invalid else 'comparable')
            self.assertEqual(report['declared_evidence'], 'synthetic-test')
            self.assertFalse(any(v for k, v in report.items() if k.endswith('_verified')))
            return report

    def test_gain_control(self):
        report = self.cli(wav(tone()), wav(tone(.15)), wav(tone()))
        self.assertAlmostEqual(report['B_minus_A']['sustain_db'], -6.0206, places=4)
        self.assertLess(max(report['B_minus_A']['normalized'].values()), 1e-10)
        self.assertEqual(report['A2_minus_A']['sustain_db'], 0)
        self.assertEqual(max(report['A2_minus_A']['normalized'].values()), 0)
        self.assertIsNone(report['passes']['A']['preroll_dbfs'])
        self.assertEqual(report['repeat_quality'], 'no_shape_delta_detected')
        self.assertEqual(report['warnings'], [])

    def test_spectrum_and_repeat_variation(self):
        report = self.cli(wav(tone(), 24), wav(tone(harmonic=.6), 24), wav(tone(.299), 24))
        self.assertGreater(report['B_minus_A']['normalized']['spectrum'], .25)
        self.assertLess(report['A2_minus_A']['sustain_db'], -.02)
        self.assertEqual(report['repeat_control'], 'measured')

    def test_envelope(self):
        report = self.cli(wav(tone(), 16), wav(tone(attack=.12), 16))
        self.assertGreater(report['B_minus_A']['normalized']['envelope'], .007)
        self.assertEqual(report['repeat_control'], 'missing')
        self.assertEqual(report['repeat_quality'], 'unassessed')

    def test_equal_rms_repeat_with_changed_spectrum(self):
        a = tone()
        a2 = tone(harmonic=.7)
        held = slice(210 * 480, 290 * 480)
        a2 *= np.sqrt(np.mean(a[held]**2) / np.mean(a2[held]**2))
        report = self.cli(wav(a), wav(tone(.15)), wav(a2))
        control = report['A2_minus_A']
        self.assertAlmostEqual(control['sustain_db'], 0, places=6)
        self.assertAlmostEqual(control['normalized']['spectrum'], .32886, places=5)
        self.assertEqual(report['repeat_quality'], 'indeterminate')
        self.assertIn('spectrum', report['warnings'][0])

    def test_optional_metadata(self):
        good = wav(tone())
        for tag in (b'fact', b'LIST'):
            def with_chunk(payload):
                chunk = tag + struct.pack('<I', len(payload)) + payload
                return b'RIFF' + struct.pack('<I', len(good)-8+len(chunk)) + good[8:] + chunk

            with self.assertRaisesRegex(ValueError, 'short fact or LIST'):
                decode(with_chunk(b'xx'))
            payload = struct.pack('<I', FRAMES) if tag == b'fact' else b'INFO'
            self.assertEqual(decode(with_chunk(payload))[2], decode(good)[2])

    def test_repeat_drift(self):
        self.assertIn('drift', self.cli(wav(tone()), wav(tone()), wav(tone(.2)), invalid=True)['error'])

    def test_mismatch(self):
        self.assertIn('format', self.cli(wav(tone()), wav(tone(), 16), invalid=True)['error'])
        self.assertIn('onsets', self.cli(wav(tone()), wav(np.roll(tone(), 2400, axis=0)),
                                         invalid=True)['error'])

    def test_malformed(self):
        good = wav(tone())
        for bad in (good[:-1], b'', b'X'*(LIMIT+1), wav(tone()[:-1]), good[:20]+b'\x06'+good[21:],
                    good[:22]+b'\x01'+good[23:], good[:24]+b'\0'*4+good[28:],
                    good[:40]+b'\xff'*4+good[44:]):
            with self.assertRaises(ValueError):
                decode(bad)
        self.assertIn('RIFF', self.cli(good[:-1], good, invalid=True)['error'])

    def test_signal_rejection(self):
        for x in [tone(0), tone(.95), tone(pitch=440), tone(1e-6)]:
            with self.assertRaises(ValueError):
                measure(x)
        for position, value in [(0, np.nan), (1000, .1), (110000, 0), (FRAMES-600, .1)]:
            x = tone()
            x[position:position+960] = value
            with self.assertRaises(ValueError):
                measure(x)
