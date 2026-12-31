# FILE: test_sample_note.py
"""Synthetic WAVs through the local Sound Designer entry point."""
import os
import unittest

import test_designer_lab as lab
from test_reference_web import signal


@unittest.skipUnless(os.environ.get('CHROMIUM_PATH'), 'Requires local Chromium')
class Note(unittest.TestCase):
    setUpClass = classmethod(lab.Lab.setUpClass.__func__)
    tearDownClass = classmethod(lab.Lab.tearDownClass.__func__)

    def setUp(self):
        lab.Lab.setUp(self)
        p = self.p
        p.on('download', lambda _: self.errors.append('download'))
        p.evaluate("""()=>{for(const [o,k] of [[navigator.mediaDevices,'getUserMedia'],
          [window,'AudioContext'],[Storage.prototype,'setItem']])
          Object.defineProperty(o,k,{value:()=>{calls++;throw Error(k)}})}""")
        p.get_by_role('button', name='Sample Kitchen', exact=True).click()
        self.assertTrue(p.is_disabled('#lab-file'))
        p.check('#lab-rights')

    def tearDown(self):
        # Only the existing local worker script may load during analysis.
        self.errors[:] = [e for e in self.errors if e != self.base + "/reference_worker.js"]
        lab.Lab.tearDown(self)

    def choose(self, data, name='test.wav'):
        self.p.set_input_files('#lab-file', dict(name=name, mimeType='audio/wav', buffer=data))

    def analyze(self, data, name='test.wav'):
        self.choose(data, name)
        self.p.click('#lab-run')
        self.p.wait_for_selector('#lab-run:enabled')
        return self.p.inner_text('#lab-report')

    def test_root(self):
        p = self.p
        p.select_option('#lab-root','60')
        for width, bits, rate in [(320,16,44100),(1280,24,48000),(375,32,48000)]:
            p.set_viewport_size(dict(width=width,height=800))
            result = self.analyze(signal(bits=bits,rate=rate))
            for phrase in [str(bits), str(rate), 'Mono', '1.000 s', '-6.02', '-9.03',
                           'nearest MIDI 69', 'Check root', 'from MIDI 60']:
                self.assertIn(phrase, result)
            self.assertTrue(p.eval_on_selector('#lab','e=>e.scrollWidth<=e.clientWidth+1'))
        p.select_option('#lab-root','69')
        self.assertNotIn('MIDI 60', p.inner_text('#lab-report'))
        self.assertNotIn('Check root', self.analyze(signal()))

    def test_quality(self):
        for kind, phrase in [('silence','Digital silence'),('clip','Possible clipping'),
                             ('noise','Pitch withheld'),('unstable','Pitch withheld')]:
            result = self.analyze(signal(kind))
            self.assertIn(phrase,result)
            self.assertIn('Pitch withheld',result)
        self.assertIn('Pitch withheld', self.analyze(signal(seconds=.3)))
        self.assertIn('Pitch withheld', self.analyze(signal(stereo=True)))
        stereo = bytearray(signal(stereo=True))
        for i in (0,1):
            stereo[46+i::4] = signal('higher')[44+i::2]
        self.assertIn('Pitch withheld', self.analyze(bytes(stereo)))
        for i in (0,1):
            stereo[46+i::4] = stereo[44+i::4]
        self.assertIn('nearest MIDI 69', self.analyze(bytes(stereo)))

    def test_continuous_pitch_coverage(self):
        import numpy as np

        self.p.select_option('#lab-root', '69')
        for rate in (44100, 48000):
            steady = signal(rate=rate, seconds=60)
            octave = np.rint(16384*np.sin(2*np.pi*880*np.arange(rate)/rate)).astype('<i2')
            # The first old gap starts after 4096 frames and ends after 1.27 s.
            changed = bytearray(steady)
            start = 44 + 2*(rate//5)
            changed[start:44+2*rate] = octave[rate//5:].tobytes()
            # Hide one second of 880 Hz in each of the former 47 gaps.
            gaps = bytearray(steady)
            for j in range(47):
                offset = 44 + 2*(round(j*(60*rate-4096)/47) + 5000)
                gaps[offset:offset+2*rate] = octave.tobytes()
            for data in (steady, bytes(changed), bytes(gaps)):
                result = self.analyze(data)
                for expected in (str(rate), '60.000 s', '-6.02', '-9.03',
                                 'Pitch withheld', 'shorter WAV'):
                    self.assertIn(expected, result)
                self.assertNotIn('MIDI', result)
                self.assertNotIn('cents', result)
            self.assertIn('nearest MIDI 69', self.analyze(signal(rate=rate, seconds=2)))

    def test_invalid(self):
        for data, phrase in [(signal()[:-1],'Invalid WAV'),(signal(rate=22050),'44.1'),
                             (signal('nan',bits=32),'Invalid float'),(signal(seconds=.1),'0.2')]:
            self.assertIn(phrase,self.analyze(data))
        self.assertIn('valid .wav',self.analyze(signal(),'invalid.aif'))
        self.p.evaluate("""()=>{let d=new DataTransfer();d.items.add(new File([new Uint8Array(33554433)],'big.wav'));
          let f=document.querySelector('#lab-file');f.files=d.files;f.dispatchEvent(new Event('change'))}""")
        self.p.click('#lab-run')
        self.assertIn('32 MiB',self.p.inner_text('#lab-report'))

    def test_disposal(self):
        p = self.p
        p.evaluate("""()=>{window.count=0;window.Worker=class{
          postMessage(){window.old=()=>this.onmessage({data:{error:'STALE'}})}
          terminate(){count++}}}""")
        for action in ('replace','root','consent','clear','panel','leave'):
            self.choose(signal())
            p.click('#lab-run')
            if action=='replace':
                self.choose(signal('higher'),'different.wav')
            elif action=='root':
                p.select_option('#lab-root','60')
            else:
                p.click(dict(consent='#lab-rights',clear='#lab-clear',panel='[aria-controls=lab-route]',
                             leave='.nav-btn[data-view=home]')[action])
                self.assertFalse(p.is_checked('#lab-rights'))
                self.assertFalse(p.input_value('#lab-file'))
                if action=='leave':
                    break
                if action=='panel':
                    p.click('[aria-controls=lab-map]')
                p.check('#lab-rights')
            p.evaluate('old()')
            self.assertNotIn('STALE',p.inner_text('#lab-report'))
        self.assertEqual(p.evaluate('count'),6)
