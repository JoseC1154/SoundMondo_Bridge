# FILE: experiments/zone_evidence/test_tags.py
"""Original digital controls. No device, renderer or third-party samples."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from . import check, tags
from .test_check import print_note, wav


def transformed(x, rate):
    # Extra envelope and symmetric smoothing on the already resampled print.
    active = np.flatnonzero(np.any(x != 0, axis=1))
    t = np.arange(len(x))
    attack = (t-active[0])/(rate*.025)
    tail = (active[-1]-t)/(rate*.055)
    wet = x*np.clip(np.minimum(attack, tail), 0, 1)[:, None]*.51
    kernel = np.array([1, 4, 6, 4, 1])/16
    return np.column_stack([np.convolve(y, kernel, 'same') for y in wet.T])


class Tags(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = {n: tags.archive(n) for n in tags.NAMES}

    def report(self, x, note, velocity, rate=44100, processing='dry'):
        ch = x.shape[1]
        r = check.assess(self.raw[ch], wav(x, rate), note=note, velocity=velocity,
                         rate=rate, channels=ch, processing=processing)
        self.assertFalse(r['hardware_verified'] or r['source_authenticated'] or r['playback_authorized'])
        return r

    def test_unique(self):
        pairs, markers = set(), []
        for ch, raw in self.raw.items():
            self.assertEqual(check.moss.sha(raw), list(tags.PINS)[ch-1])
            self.assertEqual(raw, tags.archive(ch))
            refs, samples = check.bank(raw)
            for n in (48,60,72):
                last = 0
                for v in (40,80,120):
                    x = samples[n,v]
                    self.assertLess(abs(x).max(), .35)
                    self.assertTrue(np.all(x[0]==0) and abs(x[-1]).max()<.002)
                    self.assertGreater(np.min(np.std(x,axis=0)),last)
                    last = np.max(np.std(x,axis=0))
                    for i,y in enumerate(x.T):
                        vec = refs[n,v][i][0]
                        pairs.add(tuple(np.flatnonzero(vec.mean(axis=0)>.05)))
                        markers.append(check.marker(y,44100,check.frequency(n)))
            with self.assertRaises(ValueError):
                check.bank(raw[:-1]+b'x')
        self.assertEqual(len(pairs),27)
        self.assertGreater(min(max(abs(a-b)) for i,a in enumerate(markers)
                               for b in markers[:i]), .07)

    def test_centers(self):
        for ch, raw in self.raw.items():
            for n in (48,60,72):
                for v in (40,80,120):
                    x = print_note(raw,ch,n,v)
                    with self.subTest(ch=ch,n=n,v=v):
                        self.assertEqual(self.report(x,n,v)['status'],'pass')
                        for other in {40,80,120}-{v}:
                            self.assertNotEqual(self.report(x,n,other)['status'],'pass')
                        if ch==2:
                            self.assertNotEqual(self.report(x[:,::-1],n,v)['status'],'pass')

    def test_processed_hints(self):
        for ch, raw in self.raw.items():
            rate = 44100 if ch==1 else 48000
            for n in (48,60,72,54,55,66,67):
                for v in (40,80,120):
                    root, strike = check.zone(n,v)
                    x = print_note(raw,ch,root,strike,note=n,rate=rate)
                    r = self.report(transformed(x,rate),n,v,rate,'unknown')
                    with self.subTest(ch=ch,n=n,v=v):
                        self.assertEqual(r['status'],'uncertain')
                        self.assertEqual([o.get('marker_hint') for o in r['observations']],
                                         [[root,strike,i] for i in range(ch)])

    def test_joins(self):
        for ch, raw in self.raw.items():
            rate = 44100 if ch==1 else 48000
            for note, root, neighbor in [(54,48,60),(55,60,48),(66,60,72),(67,72,60)]:
                for v, strike in [(60,40),(61,80),(100,80),(101,120)]:
                    x = print_note(raw,ch,root,strike,note=note,rate=rate)
                    wrong = print_note(raw,ch,neighbor,strike,note=note,rate=rate)
                    with self.subTest(ch=ch,note=note,v=v):
                        self.assertEqual(self.report(x,note,v,rate)['status'],'pass')
                        self.assertNotEqual(self.report(wrong,note,v,rate)['status'],'pass')
                        self.assertNotEqual(self.report(x,note,121 if strike!=120 else 80,rate)['status'],'pass')

    def test_exclusions_and_damage(self):
        for ch, raw in self.raw.items():
            x = print_note(raw,ch,60,80)
            for note in (47,73):
                self.assertEqual(self.report(x,note,80)['status'],'fail')
                self.assertEqual(self.report(x*0,note,80)['status'],'uncertain')
            self.assertNotEqual(self.report(x,61,80)['status'],'pass')
            self.assertNotEqual(self.report(transformed(x,44100),60,80)['status'],'pass')
            # Copy a steady region over the first dip, leaving spectral windows intact.
            x[102312:104958] = x[91980:94626]
            r = self.report(x,60,80)
            self.assertNotEqual(r['status'],'pass')
            self.assertIsNone(r['observations'][0]['marker_hint'])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ch, raw in self.raw.items():
                p = Path(tmp)/tags.NAMES[ch]
                p.with_suffix('.zip').write_bytes(raw)
                p.with_suffix('.wav').write_bytes(wav(print_note(raw,ch,60,80)))
                cmd = [sys.executable,'-B','-m','experiments.zone_evidence.check',
                       str(p.with_suffix('.zip')),str(p.with_suffix('.wav')),
                       '--note','60','--velocity','80','--rate','44100',
                       '--channels',str(ch),'--processing','dry']
                r = subprocess.run(cmd,capture_output=True,timeout=30,check=True)
                self.assertEqual(json.loads(r.stdout)['status'],'pass')
