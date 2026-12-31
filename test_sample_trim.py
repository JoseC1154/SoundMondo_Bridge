# FILE: test_sample_trim.py
"""Exercise explicit browser downloads using original synthetic isolated tones."""
import os
import struct
import unittest

import test_designer_lab as lab
import test_sample_note as notes
from test_reference_web import signal


@unittest.skipUnless(os.environ.get('CHROMIUM_PATH'), 'Requires local Chromium')
class Trim(unittest.TestCase):
    setUpClass = classmethod(lab.Lab.setUpClass.__func__)
    tearDownClass = classmethod(lab.Lab.tearDownClass.__func__)
    tearDown = notes.Note.tearDown
    analyze, choose = notes.Note.analyze, notes.Note.choose

    def setUp(self):
        lab.Lab.setUp(self)
        p = self.p
        self.downloads = []
        p.on('download', lambda d: self.downloads.append(d))
        p.evaluate("""()=>{for(const [o,k] of [[navigator.mediaDevices,'getUserMedia'],
          [window,'AudioContext'],[Storage.prototype,'setItem']])
          Object.defineProperty(o,k,{value:()=>{calls++;throw Error(k)}})}""")
        p.click('[aria-controls=lab-map]')
        p.check('#lab-rights')

    def test_exact(self):
        p = self.p
        for width, rate, stereo in [(320,44100,False),(1280,48000,True)]:
            p.set_viewport_size(dict(width=width,height=800))
            source = signal('edges',rate=rate,stereo=stereo)
            report = self.analyze(source)
            self.assertTrue(p.is_disabled('#lab-save'))
            p.click('#lab-trim summary')
            self.assertEqual(p.locator('#lab-bands div').count(),10)
            self.assertIn('silence',p.inner_text('#lab-bands'))
            self.assertTrue(p.eval_on_selector('#lab','e=>e.scrollWidth<=e.clientWidth+1'))
            initial = p.eval_on_selector('#lab-wave','e=>e.toDataURL()')
            for a,b in [(3001,rate-301),(0,rate//5),(1,rate)]:
                p.fill('#lab-start',str(a))
                p.fill('#lab-end',str(b))
                self.assertIn(f'{b-a} frames',p.inner_text('#lab-span'))
                if a==3001:
                    self.assertNotEqual(initial,p.eval_on_selector('#lab-wave','e=>e.toDataURL()'))
                with p.expect_download() as item:
                    p.click('#lab-save')
                download = item.value
                self.assertTrue(download.suggested_filename.startswith(f'Sample-Trim-{a}-{b}-'))
                stride = 4 if stereo else 2
                expected = bytearray(source[:44]+source[44+stride*a:44+stride*b])
                struct.pack_into('<I',expected,4,len(expected)-8)
                struct.pack_into('<I',expected,40,len(expected)-44)
                self.assertEqual(download.path().read_bytes(),expected)
                self.assertEqual(report,p.inner_text('#lab-report'))
            self.assertTrue(p.eval_on_selector('#lab-file',"""async(e,data)=>{
                const bytes=new Uint8Array(await e.files[0].arrayBuffer());
                return bytes.length===data.length && bytes.every((x,i)=>x===data[i])
            }""",list(source)))
            p.click('#lab-full')
            self.assertTrue(p.is_disabled('#lab-save'))
        self.assertEqual(len(self.downloads),6)

    def test_limits(self):
        p = self.p
        self.analyze(signal())
        for a,b in [('','48000'),('0',''),('-1','48000'),('1.5','48000'),
                    ('0','48001'),('1','9600'),('42000','10000'),('0','48000000'),
                    ('1e3','48000'),('0','48000')]:
            p.fill('#lab-start',a)
            p.fill('#lab-end',b)
            self.assertTrue(p.is_disabled('#lab-save'))
        p.fill('#lab-start','300')
        self.assertTrue(p.is_enabled('#lab-save'))
        p.eval_on_selector('#lab-save','b=>b.click()')
        p.click('#lab-clear')
        self.assertTrue(p.is_hidden('#lab-trim'))
        self.assertFalse(self.downloads)

    def test_analysis_only(self):
        wav = signal()
        padded = bytearray(wav[:36]+b'JUNK'+struct.pack('<I',4)+b'ABCD'+wav[36:])
        struct.pack_into('<I',padded,4,len(padded)-8)
        for source in [bytes(padded),signal(bits=32)]:
            self.analyze(source)
            self.assertTrue(self.p.is_hidden('#lab-range'))
            self.assertIn('Analysis only',self.p.inner_text('#lab-limit'))
        self.analyze(wav[:-1])
        self.assertTrue(self.p.is_hidden('#lab-trim'))
        self.assertFalse(self.downloads)

    def test_invalidation(self):
        p = self.p
        for action in ['replace','root','cancel','revoke','panel','navigate']:
            self.analyze(signal())
            p.fill('#lab-start','3')
            self.assertTrue(p.is_enabled('#lab-save'))
            if action=='replace':
                self.choose(signal('higher'))
            elif action=='root':
                p.select_option('#lab-root','69')
            elif action=='cancel':
                p.dispatch_event('#lab-file','cancel')
            else:
                p.click(dict(revoke='#lab-rights',panel='[aria-controls=lab-route]',
                             navigate='.nav-btn[data-view=home]')[action])
            self.assertTrue(p.is_disabled('#lab-save'))
            self.assertFalse(p.input_value('#lab-start'))
            self.assertFalse(p.text_content('#lab-bands'))
            if action=='navigate':
                break
            if action=='panel':
                p.click('[aria-controls=lab-map]')
            p.check('#lab-rights')
        self.assertFalse(self.downloads)

    def download24(self, source, rate, channels, a, b):
        p = self.p
        p.fill('#lab-start',str(a))
        p.fill('#lab-end',str(b))
        with p.expect_download() as item:
            p.click('#lab-save')
        data = item.value.path().read_bytes()
        stride = 3*channels
        size = (b-a)*stride
        header = struct.pack('<4sI8sIHHIIHH4sI',b'RIFF',36+size+(size&1),
                             b'WAVEfmt ',16,1,channels,rate,rate*stride,stride,24,b'data',size)
        self.assertEqual(data[:44],header)
        self.assertEqual(len(data),44+size+(size&1))
        self.assertTrue(data[44:44+size]==source[44+a*stride:44+b*stride])
        self.assertEqual(data[44+size:],bytes(size&1))

    def test_pcm24_exact(self):
        import hashlib
        from test_map_pcm import wav
        p = self.p
        for rate in (44100,48000):
            for channels in (1,2):
                n = rate+1
                raw = bytearray(wav(rate=rate,frames=n,stereo=channels==2))
                if channels==1:
                    raw[-1] = 193  # RIFF padding must never enter the retained PCM.
                for frame in (0,1,2,n-1):
                    for c in range(channels):
                        offset = 44+3*(frame*channels+c)
                        value = (8388607,-8388608)[(frame+c)%2]
                        raw[offset:offset+3] = value.to_bytes(3,'little',signed=True)
                source = bytes(raw)
                report = self.analyze(source)
                self.assertIn('Possible clipping',report)
                self.assertTrue(p.is_disabled('#lab-save'))
                p.fill('#lab-end',str(rate//5-1))
                self.assertTrue(p.is_disabled('#lab-save'))
                for a,b in [(0,rate//5),(1,rate//5+2),(2,n)]:
                    self.download24(source,rate,channels,a,b)
                self.assertEqual(report,p.inner_text('#lab-report'))
                digest = p.eval_on_selector('#lab-file',"""async el=>{
                  const hash=await crypto.subtle.digest('SHA-256',await el.files[0].arrayBuffer());
                  return Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,'0')).join('');
                }""")
                self.assertEqual(digest,hashlib.sha256(source).hexdigest())
        self.assertEqual(len(self.downloads),12)

    def test_pcm24_bounds(self):
        from test_map_pcm import wav
        p = self.p
        p.set_default_timeout(22000)
        rate = 48000
        n = 30*rate
        source = wav(rate=rate,frames=n,mode='short')
        self.analyze(source)
        self.download24(source,rate,2,1,n)
        self.analyze(wav(rate=rate,frames=n+1,mode='short'))
        self.assertTrue(p.is_hidden('#lab-range'))
        self.assertIn('Analysis only',p.inner_text('#lab-limit'))
        raw = wav(stereo=False,frames=44101)
        extra = bytearray(raw[:36]+b'JUNK'+struct.pack('<I',4)+b'ABCD'+raw[36:])
        struct.pack_into('<I',extra,4,len(extra)-8)
        self.analyze(bytes(extra))
        self.assertTrue(p.is_hidden('#lab-range'))
        for index,value in [(4,len(raw)-9),(40,44101*3-1),(32,2)]:
            bad = bytearray(raw)
            struct.pack_into('<H' if index==32 else '<I',bad,index,value)
            self.assertIn('Invalid WAV',self.analyze(bytes(bad)))
            self.assertTrue(p.is_hidden('#lab-trim'))
        self.assertEqual(len(self.downloads),1)

    def test_pcm24_session(self):
        from test_map_pcm import wav
        p = self.p
        p.evaluate("""()=>{
          window.live=new Set();
          const create=URL.createObjectURL.bind(URL), revoke=URL.revokeObjectURL.bind(URL);
          URL.createObjectURL=b=>{const u=create(b); live.add(u); return u};
          URL.revokeObjectURL=u=>{live.delete(u);revoke(u)};
        }""")
        p.select_option('#lab-root','60')
        source = wav()
        self.analyze(source)
        p.click('#lab-grid button[aria-label^="Root 60 · strike 80 •"]')
        p.check('#lab-attest')
        p.click('#lab-assign')
        before = p.inner_text('#lab-total')
        self.assertIn('1/9 filled',before)
        p.fill('#lab-start','5')
        p.eval_on_selector('#lab-save','b=>b.click()')
        self.assertEqual(p.evaluate('live.size'),0)
        self.download24(source,44100,2,5,44100)
        p.fill('#lab-end','6')
        self.assertEqual(p.evaluate('live.size'),0)
        self.assertTrue(p.is_disabled('#lab-save'))
        self.assertEqual(before,p.inner_text('#lab-total'))
        p.select_option('#lab-root','72')
        self.assertTrue(p.is_hidden('#lab-trim'))
        self.assertEqual(before,p.inner_text('#lab-total'))
        self.assertEqual(len(self.downloads),1)
