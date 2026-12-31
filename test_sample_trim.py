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
        for source in [bytes(padded),signal(bits=24),signal(bits=32)]:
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
