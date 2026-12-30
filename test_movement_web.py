# FILE: test_movement_web.py
"""Browser-only movement checks using synthetic test signals."""
import os
import re
import unittest

import test_reference_web as ref


def texture(kind, hz=3, rate=48000, seconds=5, stereo=False):
    import numpy as np
    t = np.arange(round(seconds*rate))/rate
    phase = 2*np.pi*440*t
    mod = np.sin(2*np.pi*hz*t)
    x = .35*np.sin(phase)
    if kind == 'carrier':
        x = .35*np.sin(2*np.pi*hz*t)
    elif kind == 'pulse':
        x *= 1+.45*mod
    elif kind == 'sway':
        x = .35*np.sin(phase-8/hz*np.cos(2*np.pi*hz*t))
    elif kind in ('arch', 'tone', 'both'):
        amount = np.sin(np.pi*t/seconds) if kind == 'arch' else .5+.5*mod
        x += .21*amount*np.sin(phase*4)
        if kind != 'both':  # Isolate brightness at constant cycle energy.
            x /= np.sqrt(1+(.6*amount)**2)
    elif kind == 'complex':
        x += .3*np.sin(2*np.pi*637*t)
    elif kind == 'edges':
        x *= np.clip(np.minimum(t,seconds-t)/.9,0,1)
    elif kind == 'gap':
        x[(t>2)&(t<3)] = 0
    else:
        raise ValueError(kind)
    header = ref.signal(bits=32, rate=rate, seconds=seconds, stereo=stereo)[:44]
    if stereo:
        x = np.stack([x,-x],axis=1)
    return header+x.astype('<f4').tobytes()


@unittest.skipUnless(os.environ.get("CHROMIUM_PATH"), "requires local Chromium")
class Movement(unittest.TestCase):
    setUpClass = classmethod(ref.Reference.setUpClass.__func__)
    tearDownClass = classmethod(ref.Reference.tearDownClass.__func__)
    setUp, tearDown = ref.Reference.setUp, ref.Reference.tearDown
    load, run_segment = ref.Reference.load, ref.Reference.run_segment

    def measure(self, raw, seconds=5):
        self.load(raw)
        self.run_segment(end=str(seconds))
        p = self.page
        p.evaluate("window.begin=performance.now()")
        p.focus('#ref-motion')
        p.keyboard.press('Enter')
        p.wait_for_function("""() => !document.querySelector('#ref-motion').hasAttribute('aria-disabled') &&
            document.querySelector('#ref-traces').textContent.length""",timeout=12000)
        self.assertTrue(p.evaluate("document.activeElement.id==='ref-motion'"))
        self.elapsed = round(p.evaluate("performance.now()-window.begin"))
        return p.inner_text('#ref-traces')

    def test_rates(self):
        import numpy as np
        for hz, rate, seconds, stereo in [(.4,44100,12,True),(2.37,48000,5.013,False),(8,48000,6,True)]:
            raw = texture('pulse',hz,rate,seconds,stereo)
            text = self.measure(raw,seconds)
            # Independent rectangular 10 ms RMS + zero-padded FFT on original PCM.
            x = np.frombuffer(raw,dtype='<f4',offset=44)[::1+stereo].astype(float)
            w = rate//100
            env = np.sqrt(np.mean(x[:len(x)//w*w].reshape(-1,w)**2,axis=1))
            oracle = np.argmax(abs(np.fft.rfft((env-env.mean())*np.hanning(len(env)),10000)))/100
            measured = float(re.search(r'Level pulse · about ([\d.]+)', text)[1])
            print('AM expected, FFT, browser, ms',hz,oracle,measured,self.elapsed)
            self.assertAlmostEqual(measured,hz,delta=.03)
            self.assertAlmostEqual(measured,oracle,delta=.03)
            self.assertEqual(text.count('per second ·'),1)
            self.assertEqual(self.page.locator('#ref-traces canvas').count(),3)

    def test_other_motion(self):
        for kind, label, hz in [('tone','Tone',1.6),('sway','Pitch sway',5.2)]:
            text = self.measure(texture(kind,hz,44100))
            print(kind, text.splitlines(), self.elapsed)
            self.assertIn(f'{label} · about {hz} per second',text)
            self.assertEqual(text.count('per second ·'),1)
        self.assertEqual(self.measure(texture('both',2)).count('about 2 per second'),2)
        self.assertIn('gets brighter then gets darker',self.measure(texture('arch')))

    def test_no_rate(self):
        for i,raw in enumerate([ref.signal(seconds=5),texture('edges'),texture('pulse',.45),
                                texture('complex'),ref.signal('noise',seconds=5)]):
            text = self.measure(raw)
            self.assertIn('Sustain',text)
            self.assertNotIn('about',text)
            if i==1:
                self.assertIn('Edge rise and fall',text)
            if i>=3:
                self.assertIn('Pitch withheld',text)

    def test_limits(self):
        self.assertIn('Too short',self.measure(ref.signal(),1))
        self.assertIn('Gaps',self.measure(texture('gap')))
        for kind in ('silence','clip'):
            self.assertIn('Too quiet or near clipping',self.measure(ref.signal(kind,seconds=5)))

    def test_cancel(self):
        self.load(texture('pulse',seconds=12,stereo=True))
        self.run_segment(end='12')
        self.page.click('#ref-motion')
        self.page.fill('#ref-end','2')
        self.page.wait_for_timeout(800)
        self.assertEqual(self.page.text_content('#ref-traces'),'')
        self.assertFalse(self.page.is_visible('#ref-motion'))
        self.run_segment(end='5')
        self.page.click('#ref-motion')
        self.page.click('.nav-btn[data-view="home"]')
        self.page.wait_for_function("() => !document.querySelector('#ref-motion').hasAttribute('aria-disabled')")
        self.assertEqual(self.page.text_content('#ref-traces'),'')

    def test_frequency_edges(self):
        for hz, seconds in [(.36,8.18),(.38,8.18),(.399,12),(8.1,2.3),(8.001,4),(1,3.66)]:
            with self.subTest(hz=hz):
                text = self.measure(texture('pulse',hz,seconds=seconds),seconds)
                self.assertIn('Sustain',text)
                self.assertNotIn('about',text)
        for hz, seconds in [(.4,9),(.41,9),(7.99,4),(8,4)]:
            with self.subTest(hz=hz):
                text = self.measure(texture('pulse',hz,seconds=seconds),seconds)
                self.assertIn(f'about {hz} per second · tentative',text)

    def test_spectral_edges(self):
        for rate in (44100,48000):
            for hz in (2,3,4,rate/2-2,rate/2-4):
                with self.subTest(rate=rate,hz=hz):
                    text = self.measure(texture('carrier',hz,rate,3),3)
                    self.assertIn('Unsupported spectral extremes',text)
                    self.assertNotIn('about',text)

    def test_focus_moved(self):
        self.load(texture('pulse',seconds=12,stereo=True))
        self.run_segment(end='12')
        p=self.page
        p.focus('#ref-motion')
        p.keyboard.press('Enter')
        p.evaluate("""() => {
            const button=document.querySelector('#ref-motion');
            if (!button.hasAttribute('aria-disabled')) throw Error('job missing');
            button.click();
            document.querySelector('#ref-clear').focus();
        }""")
        p.wait_for_function("() => !document.querySelector('#ref-motion').hasAttribute('aria-disabled')")
        self.assertIn('about 3 per second',p.inner_text('#ref-traces'))
        self.assertEqual(p.evaluate('document.activeElement.id'),'ref-clear')
