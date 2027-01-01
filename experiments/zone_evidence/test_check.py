# FILE: experiments/zone_evidence/test_check.py
"""Digital transformations only. No instrument or converter."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave
from zipfile import ZipFile

import numpy as np

from . import check as c


def wav(x, rate=44100):
    out = io.BytesIO()
    with wave.open(out, 'wb') as stream:
        stream.setparams((x.shape[1], 2, rate, 0, "NONE", ""))
        stream.writeframes(np.rint(x*32768).clip(-32768, 32767).astype('<i2').tobytes())
    return out.getvalue()


def print_note(raw, channels, root, strike, note=None, rate=44100):
    with ZipFile(io.BytesIO(raw)) as z:
        data = z.read(f'SK{root}v{strike}.wav')
    samples = np.frombuffer(data[44:], '<i2').reshape(-1, channels)/32768
    step = 2**(((note or root)-root)/12)*44100/rate
    pos = np.arange(0, len(samples), step)
    tone = np.column_stack([np.interp(pos, np.arange(len(y)), y) for y in samples.T])
    x = np.zeros((rate*8, channels))
    x[2*rate:2*rate+len(tone)] = tone*.43
    return x


class Logic(unittest.TestCase):
    def test_every_zone(self):
        for n in range(128):
            for v in range(1, 128):
                expected = None
                if 48 <= n <= 72:
                    expected = (48 if n <= 54 else 60 if n <= 66 else 72,
                                40 if v <= 60 else 80 if v <= 100 else 120)
                self.assertEqual(c.zone(n,v), expected)

    def test_invalid_declaration(self):
        for pair in [(True,40), (128,80), (60,0), (60,128), (60,80.)]:
            with self.assertRaises(ValueError):
                c.zone(*pair)
        with self.assertRaises(ValueError):
            c.bank(b'invalid')

    def test_near_identical_competitor(self):
        a = np.zeros((3,11))
        a[:,0] = .08
        refs = {(48,40): [(a,None,None,None)], (48,80): [(a+.0001,None,None,None)]}
        self.assertIsNone(c.identify(a, refs)[0])

    def test_bad_wave(self):
        raw = wav(np.zeros((44100*8,2)))
        for bad in [raw[:-8], raw+b'0', b'invalid']:
            with self.assertRaises(ValueError):
                c.decode(bad,44100,2)
        with self.assertRaises(ValueError):
            c.decode(raw,48000,2)


@unittest.skipUnless(os.getenv('SK_FC_ARCHIVE') and os.getenv('SK_STEREO_ARCHIVE'),
                     'requires original FC and FR diagnostic archives')
class Original(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.maps = {i: Path(os.environ[k]).read_bytes() for i,k in
                    [(1,'SK_FC_ARCHIVE'),(2,'SK_STEREO_ARCHIVE')]}
        for i, raw in cls.maps.items():
            assert c.PINS[c.moss.sha(raw)] == i

    def evaluate(self, x, n=60, v=40, rate=44100, processing='dry', source=None):
        count = x.shape[1]
        report = c.assess(self.maps[source or count], wav(x,rate), note=n, velocity=v,
                          rate=rate, channels=count, processing=processing)
        self.assertFalse(report['hardware_verified'] or report['source_authenticated'])
        return report['status']

    def test_centers_gain_delay(self):
        for ch, raw in self.maps.items():
            for n in (48,60,72):
                for v in (40,80,120):
                    x = print_note(raw,ch,n,v)
                    with self.subTest(ch=ch,n=n,v=v):
                        self.assertEqual(self.evaluate(np.roll(x,180,axis=0),n,v),
                                         'uncertain' if (ch,n,v)==(1,60,80) else 'pass')

    def test_boundaries(self):
        for n,v in [(54,60),(55,61),(66,100),(67,101)]:
            x = print_note(self.maps[2],2,*c.zone(n,v),note=n,rate=48000)
            self.assertEqual(self.evaluate(x,n,v,48000),'pass')

    def test_wrong_same_pitch(self):
        for ch, raw in self.maps.items():
            for n in (48,60,72):
                for v in (40,80,120):
                    x = print_note(raw,ch,n,v)
                    for wrong in {40,80,120}-{v}:
                        self.assertNotEqual(self.evaluate(x,n,wrong),'pass')

    def test_channels(self):
        x = print_note(self.maps[2],2,60,40)
        for bad in [x[:,::-1],x[:,[0,0]],x[:,[1,1]], x*[0,1]]:
            self.assertEqual(self.evaluate(bad),'fail')
        for bad in [x*[-1,1], x*[1,.5]]:
            self.assertEqual(self.evaluate(bad),'uncertain')
        self.assertEqual(self.evaluate(x[:,0:1],source=2),'uncertain')

    def test_masking(self):
        x = print_note(self.maps[2],2,60,40)
        self.assertEqual(self.evaluate(x,processing='unknown'),'uncertain')
        filtered = (x+np.roll(x,16,axis=0))/2
        self.assertNotEqual(self.evaluate(filtered),'pass')
        x[88200:92610] *= np.linspace(0,1,4410)[:,None]
        self.assertEqual(self.evaluate(x),'uncertain')
        sine = print_note(self.maps[1],1,60,80)
        self.assertEqual(self.evaluate(sine,60,40),'uncertain')

    def test_integrity(self):
        x = print_note(self.maps[2],2,60,40)
        for bad in [x*20, x*0, print_note(self.maps[2],2,60,40,note=61),
                    np.roll(x,44100,axis=0)]:
            self.assertEqual(self.evaluate(bad),'fail')
        x[120000:]=0
        self.assertEqual(self.evaluate(x),'fail')
        with self.assertRaises(ValueError):
            c.bank(self.maps[2][:-1]+b'x')

    def test_exclusions(self):
        x = print_note(self.maps[2],2,60,40)
        for n in (47,73):
            self.assertEqual(self.evaluate(x,n),'fail')
            self.assertEqual(self.evaluate(x*0,n),'uncertain')

    def test_quiet_boundaries(self):
        for ch, raw in self.maps.items():
            for rate in ([44100] if ch == 1 else [44100, 48000]):
                note = print_note(raw, ch, 60, 40, rate=rate)
                note *= .85/np.max(abs(note))
                shift = rate//40
                for offset in (-shift, shift-1):
                    self.assertEqual(self.evaluate(np.roll(note, offset, axis=0), rate=rate), 'pass')
                # Adjacent PCM16 levels straddle 0.001. Check both quiet edges,
                # including one-sided contamination in either stereo channel.
                for frame in (2*rate-shift-1, 3*rate+shift+3*rate//1000):
                    for side in range(ch):
                        for code, status in [(32, 'pass'), (-33, 'fail')]:
                            x = note.copy()
                            x[frame, side] = code/32768
                            with self.subTest(rate=rate, ch=ch, frame=frame, side=side, code=code):
                                self.assertEqual(self.evaluate(x, rate=rate), status)

    def test_cli_extra_note(self):
        for ch, key in [(1, 'SK_FC_ARCHIVE'), (2, 'SK_STEREO_ARCHIVE')]:
            a = print_note(self.maps[ch], ch, 60, 40)
            b = print_note(self.maps[ch], ch, 72, 120)
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder)/'probe.wav'
                args = [sys.executable, '-B', '-m', 'experiments.zone_evidence.check',
                        os.environ[key], str(path), '--note', '60', '--velocity', '40',
                        '--rate', '44100', '--channels', str(ch), '--processing', 'dry']
                for second in (0, 5):
                    for amplitude, code in [(.00095, 0), (.006, 2)]:
                        x = .85*a/abs(a).max() + amplitude*np.roll(b, (second-2)*44100, axis=0)/abs(b).max()
                        path.write_bytes(wav(x))
                        result = subprocess.run(args, capture_output=True, timeout=20)
                        self.assertEqual(result.returncode, code, result.stderr)
                        report = json.loads(result.stdout)
                        self.assertFalse(report['hardware_verified'])
                        self.assertEqual(report['status'], 'fail' if code else 'pass')
                        peaks = report['quiet_check']['tail_peaks' if second else 'lead_peaks']
                        self.assertAlmostEqual(max(peaks), amplitude, delta=1/65536)
                        if code:
                            self.assertEqual(report['reason'], 'activity outside permitted note window')

    def test_cli(self):
        x = print_note(self.maps[2],2,60,40)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'diagnostic.wav'
            path.write_bytes(wav(x))
            args = [sys.executable,'-B','-m','experiments.zone_evidence.check',
                    os.environ['SK_STEREO_ARCHIVE'],str(path),'--note','60',
                    '--velocity','40','--rate','44100','--channels','2']
            for index, option in enumerate((['--processing','dry'], [], ['--processing','dry'])):
                if index == 2:
                    path.write_bytes(wav(x)[:-32])
                result = subprocess.run(args+option,capture_output=True,timeout=15)
                self.assertEqual(result.returncode,index,result.stderr)
                self.assertEqual(json.loads(result.stdout)['status'],['pass','uncertain','fail'][index])
