# FILE: test_sample_project.py
"""Local project save and atomic WAV relink via synthetic isolated tones."""
import hashlib
import json
import os
import unittest

import test_sample_trim as trim
import test_session_map as session
from test_map_pcm import wav


def encode(doc):
    return (json.dumps(doc, indent=2, ensure_ascii=False)+'\n').encode()


def amend(raw, **fields):
    doc=json.loads(raw)
    del doc['metadata_sha256']
    doc['slots'][0].update(fields)
    doc['metadata_sha256']=hashlib.sha256(encode(doc)).hexdigest()
    return encode(doc)


@unittest.skipUnless(os.environ.get('CHROMIUM_PATH'), 'Requires local Chromium')
class Project(unittest.TestCase):
    setUpClass=classmethod(trim.Trim.setUpClass.__func__)
    tearDownClass=classmethod(trim.Trim.tearDownClass.__func__)
    tearDown=trim.Trim.tearDown
    choose,analyze=trim.Trim.choose,trim.Trim.analyze
    tile,assign=session.Session.tile,session.Session.assign

    def setUp(self):
        trim.Trim.setUp(self)
        self.p.set_default_timeout(20000)
        self.p.click('#lab-project summary')
        self.takes=[]

    def add(self,root,v,bits=24):
        data=wav(root=root,bits=bits,level=v/240)
        name=f'take-{root}-{v}.wav'
        self.p.select_option('#lab-root',str(root))
        self.analyze(data,name)
        self.assign(root,v)
        self.takes.append(dict(name=name,mimeType='audio/wav',buffer=data))

    def export(self):
        with self.p.expect_download() as event:
            self.p.click('#lab-export')
        self.assertTrue(event.value.suggested_filename.endswith('.json'))
        return event.value.path().read_bytes()

    def select(self,raw,takes):
        p=self.p
        p.set_input_files('#lab-json',dict(name='saved.json',mimeType='application/json',buffer=raw))
        p.set_input_files('#lab-wavs',takes)
        self.assertTrue(p.is_disabled('#lab-resume'))
        p.check('#lab-consent')

    def restore(self,raw,takes,expected='unchanged',confirm=None):
        self.select(raw,takes)
        if confirm is not None:
            self.p.once('dialog',lambda d:d.accept() if confirm else d.dismiss())
        self.p.click('#lab-resume')
        self.p.wait_for_function('text=>document.querySelector("#lab-progress").textContent.includes(text)',arg=expected)

    def test_round_trip(self):
        p=self.p
        self.assertTrue(p.is_disabled('#lab-export'))
        for r in (48,60,72):
            for v in (40,80,120):
                self.add(r,v)
        raw=self.export()
        doc=json.loads(raw)
        self.assertEqual(len(doc['slots']),9)
        self.assertEqual(doc['library_files'],[])
        self.assertEqual(set(row['sha256'] for row in doc['slots']),
                         {hashlib.sha256(f['buffer']).hexdigest() for f in self.takes})
        p.once('dialog',lambda d:d.accept())
        p.click('#lab-empty')
        self.restore(raw,self.takes[::-1],'Reopened 9')
        self.assertEqual(self.export(),raw)
        self.assertEqual(p.locator('#lab-grid .filled').count(),9)
        for width in (320,1280):
            p.set_viewport_size(dict(width=width,height=800))
            self.assertTrue(p.eval_on_selector('#lab','e=>e.scrollWidth<=e.clientWidth+1'))

    def test_atomic(self):
        self.add(60,40,16)
        self.add(60,80,16)
        raw=self.export()
        takes=self.takes.copy()
        self.add(72,40,16)
        prior=self.export()
        changed=dict(takes[1],buffer=wav(bits=16))
        for data,files in [(raw,takes[:1]),(raw,[takes[0],changed]),(raw,[takes[0]]*2),
                           (raw,[takes[0],dict(changed,buffer=b'x'*64)]),
                           (amend(raw,frames=12345),takes),(amend(raw,notes=[0,127]),takes),
                           (amend(raw,rights='unknown'),takes),(amend(raw,name='../x.wav'),takes),
                           (amend(raw,pitch_hint_hz=100),takes),(amend(raw,extra=True),takes)]:
            self.restore(data,files)
            self.assertIn('3/9',self.p.inner_text('#lab-total'))
        self.restore(raw,takes,confirm=False)
        self.assertEqual(self.export(),prior)
        self.restore(raw,[dict(takes[0],name='other.wav'),takes[1]],'Reopened 2',True)
        self.tile(60,40)
        self.assertIn('other.wav',self.p.inner_text('#lab-stored'))

    def test_schema_bounds(self):
        self.add(60,40)
        raw=self.export()
        for invalid in (raw+b' ',b'{}',b'\xff',b' '*32769,b'['*12000+b']'*12000,
                        raw.replace(b'"schema"',b'"schema":0,"schema"'),
                        raw.replace(b'/1"',b'/9"'),raw.replace(b'user-declared',b'user-reported'),
                        raw.replace(b'null',b'['*10000+b']'*10000)):
            self.restore(invalid,self.takes)
        self.restore(raw,self.takes*10)
        self.restore(raw,[dict(self.takes[0],buffer=bytes(8640045))])
        self.assertEqual(self.export(),raw)

    def test_fresh_measurement_required(self):
        self.add(60,40)
        raw=self.export()
        for changed in [wav(mode='rail'),wav(level=0),wav(root=72),wav(mode='change',frames=3*44100)]:
            forged=amend(raw,sha256=hashlib.sha256(changed).hexdigest(),bytes=len(changed))
            self.restore(forged,[dict(self.takes[0],buffer=changed)])
            reason=self.p.inner_text('#lab-progress')
            self.assertTrue('reliable' in reason or 'outside' in reason,reason)
        self.assertEqual(self.export(),raw)

    def test_stale(self):
        self.add(60,40)
        raw=self.export()
        p=self.p
        p.evaluate("""()=>{window.Worker=class{
          postMessage(){window.late=()=>this.onmessage({data:{error:'late'}})}
          terminate(){window.stopped=true}
        }}""")
        for action in ['cancel','rights','files','tile']:
            p.evaluate('()=>{window.late=null;window.stopped=false}')
            self.select(raw,self.takes)
            p.click('#lab-resume')
            p.wait_for_function('()=>!!window.late')
            if action=='cancel':
                p.click('#lab-cancel')
            elif action=='rights':
                p.uncheck('#lab-consent')
            elif action=='files':
                p.set_input_files('#lab-wavs',[])
            else:
                self.tile(72,80)
            p.evaluate('late()')
            self.assertTrue(p.evaluate('stopped'))
            self.assertIn('1/9',p.inner_text('#lab-total'))
            self.assertNotIn('Reopened',p.inner_text('#lab-progress'))
        self.assertEqual(self.export(),raw)
