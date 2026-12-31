# FILE: test_long_sample.py
"""Long isolated mathematical tones via the actual worker and local inspector."""
import json
import os
import subprocess
import unittest

import test_sample_note as note


def make(rate=48000, bits=16, seconds=4, hz=262, mode='steady', stereo=False):
    import numpy as np
    t = np.arange(round(seconds*rate))/rate
    phase = 2*np.pi*t*hz
    x = .35*np.sin(phase)
    if mode == 'decay':
        x = (x + .1*np.sin(2*phase) + .04*np.sin(3*phase))*np.exp(-.45*t)
    elif mode == 'late':
        x[t>seconds-.4] = .35*np.sin(1.5*phase[t>seconds-.4])
    elif mode in ('first', 'last', 'middle', 'step'):
        at = {'first': 0, 'last': seconds-.015}.get(mode, seconds*.73)
        mask = (t>=at)&(t<at+.015)
        x[mask] = .35*np.sin((2 if mode!='step' else 2**(1/12))*phase[mask])
    elif mode == 'gap':
        x[(t>1)&(t<2)] = 0
        x[t>=2] = .35*np.sin(2*phase[t>=2])
    elif mode == 'silence':
        x.fill(0)
    elif mode == 'rail':
        x[-1] = -1
    elif mode == 'tail':
        x[t>3] = .0005*np.sin(2*phase[t>3])
    if stereo:
        y = {'opposite': -x, 'discord': .35*np.sin(1.5*phase)}.get(mode,.9*x)
        x = np.column_stack((x,y)).ravel()
    raw = bytearray(note.signal(rate=rate, seconds=seconds, bits=bits, stereo=stereo))
    if bits==32:
        pcm = x.astype('<f4')
        values = pcm.astype(float)
        payload = pcm.tobytes()
    else:
        scale = 2**(bits-1)
        pcm = np.rint(x*scale).astype('<i4')
        values = pcm/scale
        payload = pcm.view('u1').reshape(-1,4)[:,:bits//8].tobytes()
    raw[44:] = payload
    return bytes(raw), values


def inspect(raw):
    code = """
const fs=require('node:fs');
const self={postMessage:d=>console.log(JSON.stringify(d.sample||d))};
Function('self',fs.readFileSync('reference_worker.js','utf8'))(self);
self.onmessage({data:{sampleNote:true,file:new File([fs.readFileSync(0)],'test.wav')}});
"""
    return json.loads(subprocess.check_output(['node','-e',code],input=raw,timeout=20))


class Long(unittest.TestCase):
    def test_formats(self):
        import numpy as np
        for rate in (44100,48000):
            for bits in (16,24,32):
                raw,x = make(rate,bits,18.172 if bits==24 else 4,mode='decay',stereo=True)
                s = inspect(raw)
                self.assertEqual((rate,bits,2,None),(s['rate'],s['bits'],s['channels'],s['hz']))
                self.assertAlmostEqual(s['rms'],np.sqrt(np.mean(x*x)),places=10)
                self.assertEqual(s['peak'],max(abs(x)))
                # Independent one-second FFT on the left channel.
                f = np.argmax(abs(np.fft.rfft(x[:rate*2:2]*np.hanning(rate))))
                a = s['longAdvice']
                self.assertAlmostEqual(a['hz'],f,delta=.1)
                self.assertEqual(a['end'],np.where(abs(x)>.001)[0][-1]//2+1)
                self.assertLessEqual((a['end']-a['first']-4096)/(a['count']-1),2048)
                if bits==24:
                    self.assertLess(a['end'],s['length'])

    def test_changes(self):
        for rate in (44100,48000):
            for mode in ('late','first','last','middle','step','gap','silence','rail','opposite','discord'):
                with self.subTest(rate=rate,mode=mode):
                    s = inspect(make(rate,mode=mode,stereo=mode in ('opposite','discord'))[0])
                    self.assertIsNone(s['hz'])
                    self.assertNotIn('longAdvice',s)

    def test_limits(self):
        self.assertLessEqual(inspect(make(mode='tail')[0])['longAdvice']['end'],144001)
        self.assertEqual(inspect(make(seconds=20,stereo=True,hz=81)[0])['longAdvice']['count'],468)
        self.assertNotIn('longAdvice',inspect(make(seconds=20+1/48000)[0]))


@unittest.skipUnless(os.environ.get('CHROMIUM_PATH'), 'Requires local Chromium')
class Browser(unittest.TestCase):
    setUpClass = classmethod(note.Note.setUpClass.__func__)
    tearDownClass = classmethod(note.Note.tearDownClass.__func__)
    setUp, tearDown = note.Note.setUp, note.Note.tearDown
    analyze, choose = note.Note.analyze, note.Note.choose

    def test_inspector(self):
        self.p.set_default_timeout(20000)
        for raw in (make(44100,24,18.172,mode='decay',stereo=True)[0],
                    make(seconds=20,stereo=True,hz=81)[0]):
            result = self.analyze(raw)
            self.assertIn('Pitch hint only',result)
            self.assertIn('unverified',result)
            self.assertNotIn('nearest MIDI',result)
            self.assertTrue(self.p.is_disabled('#lab-assign'))
        self.assertIn('Pitch withheld',self.analyze(make(mode='last')[0]))
