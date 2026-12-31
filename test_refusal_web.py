# FILE: test_refusal_web.py
"""Original synthetic stereo triplets through the local Sound Match form."""
import os
import unittest
from itertools import permutations
import test_stereo_web as st


def delayed(ms=50):
    import numpy as np
    raw = st.stereo('cancel')
    pcm = np.frombuffer(raw[44:], dtype='<f4').reshape(-1, 2).copy()
    # Move just the release ramp, retaining the original phase and quiet tail.
    t = np.arange(len(pcm))/48000
    end = .9+ms/1000
    phase = 880*np.pi*t
    wave = np.sin(phase)+.15*np.sin(2*phase)+.08*np.sin(3*phase)
    env = .2*np.clip((end-t)/.25, 0, 1)
    pcm[31200:,0] = (env*wave)[31200:]
    pcm[:,1] = -pcm[:,0]
    return raw[:44]+pcm.tobytes()


@unittest.skipUnless(os.getenv('CHROMIUM_PATH'), 'Local Chromium required')
class Refusal(unittest.TestCase):
    setUpClass = classmethod(st.Stereo.setUpClass.__func__)
    tearDownClass = classmethod(st.Stereo.tearDownClass.__func__)
    setUp, tearDown = st.Stereo.setUp, st.Stereo.tearDown
    load, run_segment = st.Stereo.load, st.Stereo.run_segment
    prepare, fit_file, fit = st.Stereo.prepare, st.Stereo.fit_file, st.Stereo.fit

    def test_six_orders(self):
        p = self.page
        p.set_default_timeout(15000)
        for order in permutations(('rich','plain','late')):
            with self.subTest(order=order):
                ref,a,b = [delayed() if k=='late' else st.stereo(k) for k in order]
                self.load(ref)
                self.run_segment()
                if not p.locator('#ref-fit').evaluate('e=>e.open'):
                    p.click('#ref-fit summary')
                p.fill('#ref-note','69')
                p.fill('#ref-velocity','80')
                self.fit_file('A',a)
                self.fit_file('B',b)
                self.fit('Note edges')
                text = p.inner_text('#ref-fit-status')
                name = ['Reference','A','B'][order.index('late')]
                self.assertIn(name+' · Pitch could not be confirmed',text)
                self.assertRegex(text,name+r' sounds [45]0 ms later .*at the end')
                self.assertIn('hold length and release',text)
                self.assertNotIn('minus reference',text)
                self.assertFalse(p.inner_text('#ref-advice'))
                p.uncheck('#ref-attest')
                self.assertFalse(p.inner_text('#ref-fit-status'))

    def test_bad_last_take_overrides_earlier_conflict(self):
        self.prepare(48000)
        self.fit_file('A',delayed())
        for kind,reason in [('clip','clipping'),('rich','Duplicate')]:
            self.fit_file('B',st.stereo(kind))
            self.fit(reason)
            text = self.page.inner_text('#ref-fit-status')
            self.assertIn('Unranked.',text)
            for term in ('later','Pitch could','minus reference','Hz'):
                self.assertNotIn(term,text)
            self.assertFalse(self.page.inner_text('#ref-advice'))
