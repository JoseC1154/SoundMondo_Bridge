# FILE: test_map_pcm.py
"""PCM assignment through local Sample Kitchen, only isolated mathematical notes."""
import hashlib
import os
import struct
import unittest

import test_session_map as session
from test_long_sample import inspect


def wav(root=60, rate=44100, frames=None, bits=24, stereo=True, level=.36, mode='steady'):
    import numpy as np
    t=np.arange(frames or rate)/rate
    f=440*2**((root-69)/12)
    x=level*np.sin(2*np.pi*f*t)
    if mode=='decay':
        x=(x+.06*np.sin(4*np.pi*f*t))*np.exp(-.38*t)
    elif mode=='change':
        x[-900:]=level*np.sin(4*np.pi*f*t[-900:])
    elif mode=='short':
        x[t>=1]=0
    if stereo:
        x=np.column_stack((x,.85*x)).ravel()
    pcm=np.rint(x*2**(bits-1)).astype('<i4')
    if mode=='rail':
        pcm[-1]=-2**(bits-1)
    payload=pcm.view('u1').reshape(-1,4)[:,:bits//8].tobytes()
    n=len(payload)
    stride=(1+stereo)*bits//8
    return struct.pack('<4sI8sIHHIIHH4sI',b'RIFF',36+n+(n&1),b'WAVEfmt ',16,1,
                       1+stereo,rate,rate*stride,stride,bits,b'data',n)+payload+bytes(n&1)


class Worker(unittest.TestCase):
    def test_signed_edges(self):
        raw=bytearray(wav(level=0))
        raw[44:56]=bytes.fromhex('000080 ffff7f ffffff 010000')
        s=inspect(raw)
        self.assertEqual((s['length'],s['channels'],s['rails'],s['peak']),(44100,2,2,1))
        self.assertAlmostEqual(s['rms'],((1+(1-2**-23)**2+2*2**-46)/88200)**.5,places=14)


@unittest.skipUnless(os.environ.get('CHROMIUM_PATH'),'Requires local Chromium')
class Browser(unittest.TestCase):
    setUpClass=classmethod(session.Session.setUpClass.__func__)
    tearDownClass=classmethod(session.Session.tearDownClass.__func__)
    tearDown=session.Session.tearDown
    choose,analyze=session.Session.choose,session.Session.analyze
    tile,assign=session.Session.tile,session.Session.assign

    def setUp(self):
        session.Session.setUp(self)
        self.p.set_default_timeout(22000)
        self.p.select_option('#lab-root','60')

    def blocked(self,data,reason):
        self.analyze(data)
        self.tile(60,80)
        self.assertIn(reason,self.p.inner_text('#lab-candidate'))
        self.assertTrue(self.p.is_disabled('#lab-attest'))

    def test_realistic(self):
        p=self.p
        data=wav(frames=801389,mode='decay')
        p.evaluate("""()=>{window.Worker=class extends Worker {
          constructor(...args){super(...args);this.addEventListener('message',({data})=>{
            window.digest=crypto.subtle.digest('SHA-256',data.original)
              .then(b=>Array.from(new Uint8Array(b),v=>v.toString(16).padStart(2,'0')).join(''));
          },{once:true})}
        }}""")
        result=self.analyze(data)
        self.assertEqual(p.evaluate('window.digest'),hashlib.sha256(data).hexdigest())
        self.assertIn('Pitch hint only',result)
        self.assertTrue(p.is_visible('#lab-range'))
        self.assign(60,80)
        self.assertIn('801389 frames',p.inner_text('#lab-stored'))
        self.assertIn('4,808,378 bytes WAV',p.inner_text('#lab-total'))
        self.blocked(wav(rate=48000),'sample rate')
        self.blocked(wav(stereo=False),'channel')
        self.blocked(wav(bits=16,frames=3*44100),'bit depth')
        self.analyze(wav(frames=3*44100))
        self.assign(60,40)
        self.assertIn('2/9',p.inner_text('#lab-total'))
        self.assertEqual(len(data),4808378)

    def test_refusals(self):
        raw=wav()
        extra=bytearray(raw[:36]+b'JUNK'+struct.pack('<I',4)+b'ABCD'+raw[36:])
        struct.pack_into('<I',extra,4,len(extra)-8)
        discord=bytearray(raw)
        wrong=wav(root=72)
        for i in range(47,50):
            discord[i::6]=wrong[i::6]
        for data,why in [(bytes(discord),'reliable'),(raw[:-1],'Analyze'),(bytes(extra),'plain PCM16'),(wav(level=0),'reliable'),
                         (wav(mode='rail'),'reliable'),(wav(root=72),'outside'),
                         (wav(mode='change',frames=5*44100),'reliable'),
                         (wav(frames=30*44100+1,stereo=False,mode='short'),'30 seconds')]:
            self.blocked(data,why)
        self.assertIn('0/9',self.p.inner_text('#lab-total'))

    def test_duplicates(self):
        data=wav(stereo=False,frames=44101)
        self.analyze(data)
        self.assign(60,40)
        self.assertIn('132,303 bytes raw PCM',self.p.inner_text('#lab-total'))
        self.blocked(data[:-1]+b'X','Identical PCM')
        self.blocked(wav(bits=16,stereo=False),'bit depth')
        self.tile(60,40)
        self.p.click('#lab-remove')
        self.analyze(wav(bits=16,frames=3*44100))
        self.assign(60,40)

    def test_budget(self):
        p=self.p
        for i in range(8):
            root=48+12*(i//3)
            p.select_option('#lab-root',str(root))
            data=wav(root,48000,1440000,level=.28+.01*i,mode='steady' if i==3 else 'short')
            if i<7:
                result=self.analyze(data)
                if i==3:
                    self.assertIn('703 overlapping windows',result)
                self.assign(root,40+40*(i%3))
            else:
                self.blocked_for_budget(data)
        self.assertIn('60,480,308 bytes WAV',p.inner_text('#lab-total'))
        self.assign(72,40)
        self.assertIn('7/9',p.inner_text('#lab-total'))
        self.assertIn('60,480,308 bytes WAV',p.inner_text('#lab-total'))

    def blocked_for_budget(self,data):
        self.analyze(data)
        self.tile(72,80)
        self.assertIn('64 MiB',self.p.inner_text('#lab-candidate'))
        self.assertTrue(self.p.is_disabled('#lab-attest'))
