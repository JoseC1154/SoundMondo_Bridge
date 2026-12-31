# FILE: test_stereo_web.py
"""Three selected synthetic files via Sound Match. No recording or playback."""
import unittest
import os
import test_reference_web as ref


def stereo(kind, rate=48000):
    import numpy as np
    t = np.arange(rate)/rate
    env = .2*np.clip(np.minimum((t-.1)/.15, (.9-t)/.25), 0, 1)
    def wave(hz, phase, second, third):
        x = 2*np.pi*t*hz + phase
        return np.sin(x)+second*np.sin(2*x)+third*np.sin(3*x)
    left = wave(440,0,.15,.08)
    right = wave(440,.25,.21,.1)
    if kind == 'rich':
        left = wave(440,0,.70,.50)
        right = wave(440,.25,.74,.45)
    elif kind == 'pad':
        right = wave(440,.48,.38,.25)
    elif kind == 'tail':
        # Unequal stereo releases and a phase offset, one shared fundamental.
        right = wave(440,.72,.28,.20)*np.clip((.90-t)/.31,0,1)
    elif kind == 'split':
        right = wave(880,.25,.21,.1)
    elif kind == 'copy':
        env *= .5
    elif kind == 'weak':
        right = .05*wave(440,.31,.23,.12)
    elif kind == 'weak_copy':
        right *= .05
    elif kind == 'cancel':
        right = -left
    elif kind == 'different':
        right = .11*wave(466,0,0,0)
    elif kind == 'detune':
        right = wave(441.4,0,.15,.08)
    elif kind == 'wrong':
        left = right = wave(466,0,0,0)
    elif kind == 'octave':
        left = right = wave(440,0,.87,0)
    elif kind == 'noise':
        right = np.random.default_rng(0).normal(size=len(t))
    elif kind == 'clip':
        left *= 8
    elif kind == 'short':
        env[t>.43] = 0
    else:
        assert kind=='plain'
    return ref.signal(bits=32,rate=rate,stereo=True)[:44]+np.column_stack((left*env,right*env)).astype('<f4').tobytes()


@unittest.skipUnless(os.getenv('CHROMIUM_PATH'), 'Local Chromium required')
class Stereo(unittest.TestCase):
    setUpClass = classmethod(ref.Reference.setUpClass.__func__)
    tearDownClass = classmethod(ref.Reference.tearDownClass.__func__)
    setUp, tearDown = ref.Reference.setUp, ref.Reference.tearDown
    load, run_segment = ref.Reference.load, ref.Reference.run_segment
    fit_file, fit = ref.Reference.fit_file, ref.Reference.fit

    def prepare(self, rate):
        p = self.page
        self.load(stereo('rich',rate))
        self.run_segment(end='1')
        if not p.locator('#ref-fit').evaluate('e=>e.open'):
            p.click('#ref-fit summary')
        p.fill('#ref-note','69')
        p.fill('#ref-velocity','80')
        self.fit_file('A',stereo('plain',rate))
        self.fit_file('B',stereo('pad',rate))

    def test_consensus(self):
        for rate in (44100,48000):
            self.prepare(rate)
            self.fit()
            self.assertIn('mono agree',self.page.inner_text('#ref-fit-status'))

    def test_phase_tail_and_rescaled_copy(self):
        self.prepare(48000)
        self.fit_file('B',stereo('tail'))
        self.fit()
        self.fit_file('B',stereo('weak_copy'))
        self.fit('Unranked. Duplicate or rescaled take')
        self.fit_file('B',stereo('copy'))
        self.fit('Unranked. Duplicate or rescaled take')
        self.assertFalse(self.page.inner_text('#ref-advice'))
        self.assertNotIn('B minus reference',self.page.inner_text('#ref-fit-status'))

    def test_transformed_stereo(self):
        import numpy as np
        for rate in (44100,48000):
            self.prepare(rate)
            raw=stereo('rich',rate)
            ref_pcm=np.frombuffer(raw[44:],dtype='<f4').reshape(-1,2)
            for swap,gains,lag in [(False,[1,.55],0),(True,[1,1],0),
                                   (True,[-.65,.91],37),(False,[.81,-.55],-109)]:
                with self.subTest(rate=rate,swap=swap,gains=gains,lag=lag):
                    x=ref_pcm[:,::-1] if swap else ref_pcm
                    y=np.roll(x*gains,lag,axis=0)  # quiet margins
                    self.fit_file('B',raw[:44]+y.astype('<f4').tobytes())
                    self.fit('Unranked. Duplicate or rescaled take')
                    self.assertFalse(self.page.inner_text('#ref-advice'))
            # The last active 44.1 kHz window of this particular fade
            # crosses the weak-channel floor. Keep that veto and verify
            # recovery with a distinct balanced stereo take.
            if rate == 44100:
                self.fit_file('B',stereo('tail',rate))
                self.fit('Weak channel')
            self.fit_file('B',stereo('pad',rate))
            self.fit()

    def test_refusals(self):
        self.prepare(48000)
        p=self.page
        for kind in ('weak','cancel','different','detune','wrong','split','octave','noise','clip','short'):
            with self.subTest(kind=kind):
                self.fit_file('B',stereo(kind))
                self.assertFalse(p.is_checked('#ref-attest'))
                self.assertEqual(p.inner_text('#ref-fit-status'),'')
                p.check('#ref-attest')
                p.click('#ref-exercise button[type=submit]')
                p.wait_for_function("()=>document.querySelector('#ref-fit-status').textContent.startsWith('B ·')")
                text=p.inner_text('#ref-fit-status')
                self.assertFalse(p.inner_text('#ref-advice'))
                if kind not in ('clip','short'):
                    if kind == 'weak':
                        self.assertIn('Weak channel',text)
                    self.assertIn('Unranked',text)
                    self.assertIn('No ranking',text)
                    self.assertIn('B minus reference',text)
