# FILE: test_session_map.py
"""Original isolated test tones through the local Sample Kitchen entry point."""
import os
import unittest

import test_sample_note as note
from test_reference_web import signal


def tone(root=60, strike=80, rate=48000, seconds=1, stereo=False):
    import numpy as np
    raw = bytearray(signal(rate=rate, seconds=seconds, stereo=stereo))
    t = np.arange(round(rate*seconds))/rate
    hz = 440*2**((root-69)/12)
    samples = np.rint(strike*140*np.sin(2*np.pi*t*hz)).astype('<i2')
    raw[44:] = (samples.repeat(2) if stereo else samples).tobytes()
    return bytes(raw)


@unittest.skipUnless(os.environ.get('CHROMIUM_PATH'), 'Requires local Chromium')
class Session(unittest.TestCase):
    setUpClass = classmethod(note.Note.setUpClass.__func__)
    tearDownClass = classmethod(note.Note.tearDownClass.__func__)
    setUp, tearDown = note.Note.setUp, note.Note.tearDown
    analyze, choose = note.Note.analyze, note.Note.choose

    def tile(self, root, strike):
        self.p.click(f'#lab-grid button[aria-label^="Root {root} · strike {strike} •"]')

    def assign(self, root, strike):
        self.tile(root, strike)
        self.assertTrue(self.p.is_disabled('#lab-assign'))
        self.assertIn(f'MIDI {root}, strike {strike}',self.p.inner_text('#lab-declaration'))
        self.p.check('#lab-attest')
        self.p.click('#lab-assign')
        self.assertFalse(self.p.is_checked('#lab-attest'))

    def test_nine(self):
        p = self.p
        for i in range(9):
            root, strike = 48+12*(i//3), 40+40*(i%3)
            self.analyze(tone(root,strike,seconds=2,stereo=True),f'{root}-{strike}.wav')
            self.assertNotIn('Ready for mapping',p.inner_text('#lab-total'))
            self.assign(root,strike)
            self.assertIn(f'{i+1}/9 filled',p.inner_text('#lab-total'))
            self.assertIn('PCM16 · 48000 Hz · stereo',p.inner_text('#lab-stored'))
        self.assertIn('Ready for mapping review only',p.inner_text('#lab-total'))
        self.assertIn('3,456,396 bytes WAV',p.inner_text('#lab-total'))
        self.assertEqual(p.locator('#lab-grid .filled').count(),9)
        for width in (320,1280):
            p.set_viewport_size({'width':width,'height':850})
            self.assertTrue(p.eval_on_selector('#lab','e=>e.scrollWidth<=e.clientWidth+1'))
        p.click('#lab-remove')
        self.assertIn('8/9 filled',p.inner_text('#lab-total'))
        self.assertNotIn('Ready for mapping',p.inner_text('#lab-total'))
        p.once('dialog',lambda d:d.dismiss())
        p.click('#lab-empty')
        self.assertIn('8/9 filled',p.inner_text('#lab-total'))
        p.once('dialog',lambda d:d.accept())
        p.click('#lab-empty')
        self.assertIn('0/9 filled',p.inner_text('#lab-total'))

    def test_blocked(self):
        p = self.p
        self.analyze(tone())
        self.assign(60,80)
        for data, reason in [(tone(),'Identical'),(tone(72),'outside'),(tone(rate=44100),'sample rate'),
                             (tone(stereo=True),'channel'),(signal('clip'),'reliable'),
                             (signal('silence'),'reliable'),(signal('noise'),'reliable'),
                             (tone(seconds=2.01),'2 seconds'),(signal(bits=24),'plain PCM16'),
                             (signal(bits=32),'plain PCM16'),(tone()[:-4],'Analyze')]:
            self.analyze(data,'renamed.wav')
            self.tile(60,40)
            self.assertIn(reason,p.inner_text('#lab-candidate'))
            self.assertTrue(p.is_disabled('#lab-attest'))
        p.select_option('#lab-root','72')
        self.analyze(tone(strike=40))
        self.tile(60,40)
        self.assertIn('Expected MIDI',p.inner_text('#lab-candidate'))
        self.assertIn('1/9 filled',p.inner_text('#lab-total'))

    def test_replacement(self):
        p = self.p
        self.analyze(tone(),'first.wav')
        self.assign(60,80)
        self.analyze(tone(strike=81),'second.wav')
        self.tile(60,80)
        self.assertIn('Replace',p.inner_text('#lab-assign'))
        p.check('#lab-attest')
        self.tile(60,120)
        self.assertFalse(p.is_checked('#lab-attest'))
        self.tile(60,80)
        self.assertIn('first.wav',p.inner_text('#lab-stored'))
        p.check('#lab-attest')
        p.eval_on_selector('#lab-assign','b=>b.click()')
        self.assertIn('first.wav',p.inner_text('#lab-stored'))
        p.click('#lab-assign')
        self.assertIn('second.wav',p.inner_text('#lab-stored'))
        self.assertIn('1/9 filled',p.inner_text('#lab-total'))
        p.click('#lab-clear')
        self.assertIn('1/9 filled',p.inner_text('#lab-total'))
        p.click('.nav-btn[data-view=home]')
        self.assertIn('0/9 filled',p.text_content('#lab-total'))

    def test_stale(self):
        p = self.p
        self.analyze(tone())
        self.tile(60,80)
        p.check('#lab-attest')
        self.choose(tone(72))
        self.assertTrue(p.is_disabled('#lab-assign'))
        p.evaluate("""()=>{window.Worker=class{
          postMessage(){window.late=()=>this.onmessage({data:{error:'STALE'}})}
          terminate(){}}}""")
        p.click('#lab-run')
        p.dispatch_event('#lab-file','cancel')
        p.evaluate('late()')
        self.assertNotIn('STALE',p.inner_text('#lab-report'))
        self.tile(72,80)
        self.assertTrue(p.is_disabled('#lab-attest'))
        self.assertFalse(p.is_checked('#lab-rights'))
        self.assertIn('0/9 filled',p.inner_text('#lab-total'))
