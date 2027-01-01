# FILE: test_harmonic_review.py
"""Isolated mathematical notes only. The advisory never reaches a map slot."""
import json
import os
import subprocess
import unittest

import test_session_map as session
from test_reference_web import signal


def note(kind='decay', rate=48000, seconds=2):
    import numpy as np
    t=np.arange(round(rate*seconds))/rate
    f=440*2**(-9/12)
    if kind=='low':
        f/=8
    if kind=='upper':
        f*=2
    if kind=='wrong':
        f*=2**(1/12)
    phi=2*np.pi*f*t
    if kind in ('first','middle','last','step','late'):
        at={'first':0,'middle':.91,'last':seconds-.015,'step':1.214,'late':seconds-.32}[kind]
        delta=2**(1/12)-1 if kind=='step' else 1
        phi+=2*np.pi*f*delta*np.clip(t-at,0,.32 if kind=='late' else .015)
    strength=1.4*np.exp(-1.6*t)
    if kind=='dominant':
        strength=1.4
    if kind=='clean':
        strength=0
    stretch=2.001 if kind=='stretch' else 2
    x=.3*(np.sin(phi)+strength*np.sin(stretch*phi)+.15*np.sin(3*phi))
    if kind=='mixed':
        x+=.22*np.sin(1.5*phi)
    if kind=='gap':
        x[(t>.7)&(t<.95)]=0
    if kind=='tail':
        x[t>1.8]=.0003*np.sin(2*phi[t>1.8])
    if kind=='even':
        x=.25*(np.sin(2*phi)+np.sin(4*phi))
    if kind=='clip':
        x[-1]=-1
    if kind=='quiet':
        x*=.0005
    if kind=='silence':
        x.fill(0)
    y={'split':.35*np.sin(2*phi),'cancel':-x}.get(kind,.91*x)
    header=signal(rate=rate,seconds=seconds,stereo=True)[:44]
    return header+np.rint(np.column_stack((x,y))*32768).astype('<i2').tobytes()


def inspect(raw):
    # Run the real message path and compare against the strict-only response.
    script="""
const fs=require('fs'),assert=require('assert/strict'),self={};
Function('self',fs.readFileSync('reference_worker.js','utf8'))(self);
const bytes=fs.readFileSync(0), file=new File([bytes],'note.wav');
async function run(reviewNote) {
  let reply;
  self.postMessage=d=>reply=d;
  await self.onmessage({data:{sampleNote:true,file,mapCheck:true,reviewNote}});
  assert.deepEqual(Buffer.from(reply.original),bytes);
  return reply;
}
(async()=>{
  const a=await run(false),b=await run(true);
  assert.deepEqual(a.sample,b.sample);
  assert(!('review' in a));
  console.log(JSON.stringify({sample:b.sample,review:b.review||null}));
})().catch(e=>{console.error(e);process.exitCode=1});
"""
    return json.loads(subprocess.check_output(['node','-e',script],input=raw,timeout=20))


class Evidence(unittest.TestCase):
    def test_controls(self):
        for rate in (44100,48000):
            for kind in ('decay','stretch','tail','upper','wrong'):
                with self.subTest(rate=rate,kind=kind):
                    row=inspect(note(kind,rate))
                    self.assertIsNone(row['sample']['hz'])
                    self.assertNotIn('longAdvice',row['sample'])
                    self.assertTrue(row['review'])
                    expected={'upper':523.25,'wrong':277.18}.get(kind,261.63)
                    self.assertAlmostEqual(row['review']['hz'],expected,delta=.4)
                    self.assertGreaterEqual(row['review']['end']-row['review']['start'],.6*rate)
            row=inspect(note('clean',rate))
            self.assertIsNotNone(row['sample']['hz'])
            self.assertIsNone(row['review'])

    def test_refuse(self):
        for rate in (44100,48000):
            for kind in ('low','dominant','even','first','middle','last','step','late',
                         'split','cancel','mixed','gap','quiet','silence','clip'):
                with self.subTest(rate=rate,kind=kind):
                    row=inspect(note(kind,rate))
                    self.assertIsNone(row['review'])
                    self.assertIsNone(row['sample']['hz'])
                    self.assertNotIn('longAdvice',row['sample'])
        for seconds in (.99,6.001):
            self.assertIsNone(inspect(note(seconds=seconds))['review'])


@unittest.skipUnless(os.environ.get('CHROMIUM_PATH'),'Requires local Chromium')
class Browser(unittest.TestCase):
    setUpClass=classmethod(session.Session.setUpClass.__func__)
    tearDownClass=classmethod(session.Session.tearDownClass.__func__)
    setUp,tearDown=session.Session.setUp,session.Session.tearDown
    choose,analyze,tile=session.Session.choose,session.Session.analyze,session.Session.tile

    def test_manual_only(self):
        p=self.p
        p.set_default_timeout(20000)
        p.set_viewport_size(dict(width=320,height=850))
        for expected in ('','60','72'):
            p.select_option('#lab-root',expected)
            report=self.analyze(note())
            self.assertIn('Manual review only',report)
            self.assertIn('nearest MIDI 60',report)
            self.assertIn('Assignment blocked',report)
            self.assertEqual('Check the declared root' in report,expected=='72')
            self.tile(60,80)
            self.assertTrue(p.is_disabled('#lab-assign'))
            self.assertTrue(p.is_disabled('#lab-export'))
            self.assertTrue(p.eval_on_selector('#lab','e=>e.scrollWidth<=e.clientWidth+1'))
        p.select_option('#lab-root','24')
        self.assertIn('Below 80 Hz',self.analyze(note('low')))
        self.assertIn('0/9 filled',p.inner_text('#lab-total'))
