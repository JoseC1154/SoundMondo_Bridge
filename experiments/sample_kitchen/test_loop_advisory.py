# FILE: experiments/sample_kitchen/test_loop_advisory.py
"""Synthetic isolated signals only. No playback, device or real input."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from . import loop_advisory as l


def wave(x, bits=24, rate=48000):
    # Independent little-endian packer (including odd PCM24 padding).
    if x.ndim == 1:
        x = x[:, None]
    channels = x.shape[1]
    stride = channels*bits//8
    data = np.rint(x*(1 << (bits-1))).astype('<i4').view('u1').reshape(-1, 4)
    pcm = data[:, :bits//8].tobytes()
    n = len(pcm)
    return l.HEADER.pack(b'RIFF', 36+n+n%2, b'WAVEfmt ', 16, 1, channels, rate,
                         rate*stride, stride, bits, b'data', n)+pcm+bytes(n%2)


def tone(rate=48000, hz=261.63, phase=.3):
    t = np.arange(2*rate)/rate
    z = 2*np.pi*hz*t+phase
    return .36*(np.sin(z)+.17*np.sin(2*z))*np.clip((1.7-t)*2, 0, 1)


def inspect(raw, rate=48000):
    return l.analyze(raw, rate//5, rate*6//5, authorized=True)


def options(raw, c):
    return dict(authorized=True, source_sha256=l.sha(raw), a=c['start'],
                b=c['end_exclusive'], crossfade_ms=20)


class Loops(unittest.TestCase):
    def test_formats_and_seams(self):
        for rate in (44100,48000):
            for bits in (16,24):
                for ch in (1,2):
                    with self.subTest(rate=rate,bits=bits,ch=ch):
                        t = tone(rate)
                        x = t if ch == 1 else np.column_stack((t, .63*tone(rate,phase=.55)))
                        raw = wave(x, bits, rate)
                        r = inspect(raw, rate)
                        self.assertGreaterEqual(len(r['candidates']), 2, r)
                        row = r['candidates'][-1]
                        out, rep = l.render(raw, rate//5, rate*6//5, **options(raw,row))
                        self.assertEqual(out[:44], raw[:44])
                        self.assertEqual(len(out),len(raw))
                        self.assertNotEqual(raw,out)
                        mask = np.ones(len(raw),dtype=bool)
                        for start, stop in rep['derived']['edited_ranges']:
                            mask[44+start*ch*bits//8:44+stop*ch*bits//8]=False
                        self.assertTrue(np.array_equal(np.frombuffer(out,'u1')[mask],
                                                       np.frombuffer(raw,'u1')[mask]))
                        before = l.decode(raw)[0]
                        after = l.decode(out)[0]
                        for i, (old,new) in enumerate(zip(row['channels'], rep['derived']['channels'])):
                            self.assertLess(new['relative_error'], old['relative_error'])
                            self.assertEqual(new['value_error_fs'],0)
                            self.assertEqual(new['slope_error_fs'],0)
                            self.assertAlmostEqual(l.rms(before[:,i])/l.rms(after[:,i]),1,places=4)
                            a,b=row['start'],row['end_exclusive']
                            self.assertTrue(np.array_equal(after[a-2:a+3,i],after[b-2:b+3,i]))
                            self.assertLessEqual(abs(np.diff(after[:,i])).max(),
                                                 abs(np.diff(before[:,i])).max()+.0001)

    def test_long_tail_and_low_note(self):
        rate=44100
        t=tone(rate,32.703)
        t[rate*6//5:]=.12
        x=np.r_[t,np.linspace(.12,0,28*rate-1)]
        raw=wave(x,24,rate)
        r=inspect(raw,rate)
        self.assertAlmostEqual(rate/r['period_frames'][0],32.703,places=2)
        out,_=l.render(raw,rate//5,rate*6//5,**options(raw,r['candidates'][0]))
        self.assertEqual(raw[44+rate*6//5*3:],out[44+rate*6//5*3:])
        self.assertEqual(out[-1],0)

    def test_limits_and_signed_samples(self):
        for bits in (16,24):
            x=np.array([-1.,-.125,0.,.25,1.-2**(1-bits)])
            self.assertTrue(np.array_equal(l.decode(wave(x,bits))[0][:,0],x))
        raw=wave(tone())
        for data in (raw[:-2],raw+b'x',raw[:20]+b'xx'+raw[22:],wave(tone(),rate=96000),
                     wave(np.zeros(30*44100+1),16,44100),wave(tone(),32)):
            with self.assertRaises(ValueError):
                inspect(data)
        for start,stop in ((-1,30000),(0,len(raw)),(10,10),(True,50000),(0,1.2)):
            with self.assertRaises(ValueError):
                l.analyze(raw,start,stop,authorized=True)

    def test_unreliable(self):
        x=tone()
        rng=np.random.default_rng(123)
        spike=x.copy()
        spike[35000]=.8
        clip=x.copy()
        clip[-1]=-1
        for y,msg in [(np.zeros_like(x),'quiet'),(x*.001,'quiet'),(x*0+.2,'dc'),
                      (clip,'clipped'),(x*np.exp(-np.arange(len(x))/48000),'decay'),
                      (rng.uniform(-.2,.2,len(x)),'transient'),(spike,'transient'),
                      (x+.1*tone(hz=389.21),'period'),
                      (np.column_stack((x,-x)),'phase'),
                      (np.column_stack((x,tone(hz=523.26))),'period_disagreement'),
                      (np.column_stack((x,x*0)),'quiet')]:
            r=inspect(wave(y))
            self.assertIn(msg,str(r['reasons']), r)
            self.assertFalse(r['candidates'])
        self.assertIn('short_sustain',l.analyze(wave(x),0,2000,authorized=True)['reasons'])

    def test_margins_and_phase(self):
        x=tone()
        step=x.copy()
        step[10000:16000]*=-1
        self.assertIn('phase_or_channel_disagreement',
                      inspect(wave(np.column_stack((x,step))))['reasons'])
        for hz in (27.5,32.703,110,440,880):
            raw=wave(tone(hz=hz))
            r=l.analyze(raw,0,28800,authorized=True)
            self.assertTrue(r['candidates'], r)
            for c in r['candidates']:
                opts=options(raw,c)
                opts['crossfade_ms']=40
                out,_=l.render(raw,0,28800,**opts)
                self.assertEqual(out[44+3*28800:],raw[44+3*28800:])
        raw=wave(tone())
        for start in (0,100):
            r=l.analyze(raw,start,40000,authorized=True)
            with self.assertRaises(ValueError):
                l.render(raw,start,40000,fade_in_ms=10,**options(raw,r['candidates'][0]))
        with self.assertRaises(ValueError):
            l.analyze(wave(np.zeros(5*48000)),0,4*48000+1,authorized=True)

    def test_quiet_decay_and_late_change(self):
        x=tone()
        for y in (x*np.exp(-np.arange(len(x))*.4/48000),
                  x+.05*np.convolve(np.random.default_rng(33).normal(size=len(x)),
                                     np.ones(15)/15, mode='same'),
                  np.where(np.arange(len(x))>53000,tone(hz=246.94),x)):
            self.assertFalse(inspect(wave(y))['candidates'])

    def test_invalid_edits_and_gain(self):
        raw=wave(tone())
        o=options(raw,inspect(raw)['candidates'][0])
        for bad in [dict(a=True),dict(b=o['a']),dict(b=o['b']+1),dict(authorized=1),
                    dict(crossfade_ms=0),dict(crossfade_ms=41),dict(fade_in_ms=-1),
                    dict(fade_in_ms=11),dict(source_sha256='0'*64)]:
            with self.assertRaises(ValueError):
                l.render(raw,9600,57600,**(o|bad))
        for amp in (.05,.2,1):
            data=wave(amp*tone())
            out,_=l.render(data,9600,57600,fade_in_ms=5,**options(data,inspect(data)['candidates'][0]))
            x=l.decode(out)[0]
            self.assertEqual(x[0,0],0)
            self.assertAlmostEqual(l.rms(x),amp*l.rms(tone()),places=3)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            src=Path(temp)/'source.wav'
            target=Path(temp)/'derived.wav'
            src.write_bytes(raw:=wave(tone()))
            def cli(*args,code=0):
                p=subprocess.run([sys.executable,'-B','-m',l.__name__,str(src),'9600','57600',*args],
                                 capture_output=True,timeout=10)
                self.assertEqual(p.returncode,code,p.stderr)
                return json.loads(p.stdout) if not code else None
            cli(code=2)
            r=cli('--authorized')
            self.assertFalse(target.exists())
            c=r['candidates'][-1]
            args=['--authorized','--render',str(target),'--loop',str(c['start']),str(c['end_exclusive']),
                  '--sha256',r['source_sha256'],'--crossfade-ms','20']
            link=Path(temp)/'link.wav'
            link.symlink_to(src)
            cli(*(args[:2]+[str(link)]+args[3:]),code=2)
            out=cli(*args)
            cli(*args,code=2)
            self.assertEqual(target.stat().st_mode & 0o777,0o400)
            self.assertEqual(src.read_bytes(),raw)
            self.assertEqual(l.sha(target.read_bytes()),out['derived']['sha256'])
            self.assertFalse(out['loop_inserted'])
