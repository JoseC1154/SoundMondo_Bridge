# FILE: test_pitch_web.py
"""Synthetic WAVs through the local three-take form. No playback or uploads."""
import os
import unittest
import test_reference_web as ref


def note(kind, rate=48000, seconds=4, hz=261.7):
    import numpy as np
    t = np.arange(seconds*rate)/rate - (1 if seconds==4 else .1)
    hold = 1 if seconds==4 else seconds-.2
    env = .18*np.clip(np.minimum(t/.08,(hold-t)/.15),0,1)
    fundamental = np.sin(2*np.pi*hz*t)
    second = np.sin(4*np.pi*hz*t)
    v = fundamental.copy()
    if kind == 'attack':
        v += 1.2*second*np.clip((.18-t)/.09,0,1)
    elif kind in ('mixed attack','mixed tail','persistent'):
        window = t<.075 if kind=='mixed attack' else t>.85 if kind=='mixed tail' else t<.38
        v += .6*np.sin(3*np.pi*hz*t)*window
    elif kind == 'dominant':
        v += 2*second
    elif kind == 'weak':
        v += .3*second
    elif kind == 'missing':
        v = second+np.sin(6*np.pi*hz*t)
    elif kind == 'cancel':
        v += 2*second
    elif kind != 'plain':
        raise ValueError(kind)
    data = np.stack([env*v,env*(-v if kind=='cancel' else v)],axis=1)
    return ref.signal(bits=32,rate=rate,seconds=seconds,stereo=True)[:44]+data.astype('<f4').tobytes()


@unittest.skipUnless(os.getenv('CHROMIUM_PATH'),'Local Chromium required')
class Pitch(unittest.TestCase):
    setUpClass = classmethod(ref.Reference.setUpClass.__func__)
    tearDownClass = classmethod(ref.Reference.tearDownClass.__func__)
    setUp, tearDown = ref.Reference.setUp, ref.Reference.tearDown
    load, run_segment = ref.Reference.load, ref.Reference.run_segment
    fit_setup, fit_file, fit = ref.Reference.fit_setup, ref.Reference.fit_file, ref.Reference.fit

    def setup_reference(self, kind, rate=48000, seconds=4):
        p = self.page
        self.load(note(kind,rate,seconds))
        self.run_segment(end=str(seconds))
        if not p.locator('#ref-fit').evaluate('e=>e.open'):
            p.click('#ref-fit summary')
        p.fill('#ref-note','60')
        p.fill('#ref-velocity','80')
        self.fit_file('A',note('plain',rate,seconds))
        self.fit_file('B',note('weak',rate,seconds))

    def rejected(self, message):
        self.fit(message)
        self.assertEqual(self.page.inner_text('#ref-advice'),'')
        text=self.page.inner_text('#ref-fit-status')
        self.assertIn('No ranking',text)
        self.assertIn('Re-record',text)
        return text

    def test_harmonic_attack_and_user_label(self):
        for rate in (44100,48000):
            self.setup_reference('attack',rate)
            text=self.rejected('observed periodicity')
            self.assertIn('≈ 261.', text)
            self.assertIn('Weak octave layers',text)
            self.page.fill('#ref-note','72')
            self.assertFalse(self.page.is_checked('#ref-attest'))
            self.assertEqual(self.page.inner_text('#ref-fit-status'),'')
            self.assertEqual(self.rejected('observed periodicity'),text)

    def test_conflicted_edges(self):
        for kind in ('mixed attack','mixed tail'):
            self.setup_reference(kind)
            text=self.rejected('observed periodicity')
            self.assertIn('Other parts of the note conflict',text)
            self.assertIn('≈ 261.',text)
            self.assertIn('Note identity and ranking remain unresolved',text)
        self.setup_reference('persistent')
        self.assertNotIn('Hz',self.rejected('Estimate withheld'))

    def test_ambiguity(self):
        for kind in ('dominant','missing','cancel'):
            self.setup_reference(kind)
            text=self.rejected('Estimate withheld')
            self.assertIn('cancellation' if kind=='cancel' else 'octave is ambiguous',text)
            self.assertNotIn('Hz',text)

    def test_wrong_note_candidate_and_recovery(self):
        self.fit_setup()
        for hz in (466.16,880):
            self.fit_file('B',ref.exercise(pitch=hz))
            text=self.rejected('Strict pitch differs')
            self.assertTrue(text.startswith('B ·'))
            self.assertIn('observed periodicity',text)
        self.fit_file('B',ref.exercise(.52))
        self.fit()

    def test_long_responsive_and_revoke(self):
        self.setup_reference('attack',seconds=8)
        p=self.page
        p.check('#ref-attest')
        p.evaluate("""() => {
          window.framesSeen=0;
          window.started=performance.now();
          const form=document.querySelector('#ref-exercise');
          form.requestSubmit();
          const tick=()=>{
            if(document.querySelector('#ref-fit-status').textContent.includes('Checking')){
              window.framesSeen++;
              requestAnimationFrame(tick);
            }else window.elapsed=performance.now()-window.started;
          };
          requestAnimationFrame(tick);
        }""")
        p.wait_for_function('window.elapsed>0')
        frames,ms=p.evaluate('[framesSeen,elapsed]')
        print('8 second stereo submit to next frame after rejection, ms, frames',ms,frames)
        self.assertGreater(frames,0)
        self.assertIn('observed periodicity',p.inner_text('#ref-fit-status'))
        p.evaluate("""() => {
          document.querySelector('#ref-exercise').requestSubmit();
          document.querySelector('#ref-attest').click();
        }""")
        p.wait_for_timeout(500)
        self.assertEqual(p.inner_text('#ref-fit-status'),'')
        self.assertEqual(p.inner_text('#ref-advice'),'')
