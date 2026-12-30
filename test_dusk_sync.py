# FILE: test_dusk_sync.py
"""Synthetic layout and mock ports only. Never request real Web MIDI."""
from hashlib import sha256
import os
from pathlib import Path
import unittest
from experiments.native_part.test_readbacks import dump, rows
import test_reference_web as ref

PIN = '5547e454c3ae686d1de0c7ff65cf5ea8669cb024d08cad7a5d38b4755b2741f4'
LABEL = 'Dusk Glass EP (two-engine draft)'
SCRIPT = Path('midi_preview.js').read_text()


def sample():
    data = rows(dusk=True, edited=True)
    data[bytes.fromhex('06000000')][:] = b'Dusk Glass EP'.ljust(20,b'\0')
    for top in (16,17):
        data[bytes([top,0,1,0])][2] = 1
    return data


RAW = dump(sample())
FAKE = """
const port=(name,id)=>Object.assign(new EventTarget(),{
 name,id,state:'connected',manufacturer:'Yamaha',open:async()=>{}});
const input1=port('MONTAGE M6 Port 1','in'),output1=port(input1.name,'out');
const out4=port('MONTAGE M6 Port 4','4');
const accessMock=Object.assign(new EventTarget(),{
 inputs:new Map([['in',input1]]), outputs:new Map([['out',output1],['4',out4]])});
Object.defineProperty(navigator,'requestMIDIAccess',{value:async()=>accessMock});
window.sent=[];window.reads=[];window.port4=0;window.prompts=[];
out4.send=()=>port4++;
output1.send=d=>{
 if(d[2]!==32){sent.push(Array.from(d));return}
 reads.push(sent.length);
 for(const frame of sent){
   if(window.omit && frame[8]===49)continue;
   input1.dispatchEvent(Object.assign(new Event('midimessage'),{data:new Uint8Array(frame)}));
 }
};
window.confirm=msg=>{
 prompts.push(msg);
 if(window.stale){
   accessMock.outputs.set('out',port(output1.name,'out'));
   accessMock.dispatchEvent(new Event('statechange'));
 }
 return !!window.accept;
};
"""


@unittest.skipUnless(os.getenv('CHROMIUM_PATH'), 'Requires local Chromium')
class Dusk(unittest.TestCase):
    setUpClass = classmethod(ref.Reference.setUpClass.__func__)
    tearDownClass = classmethod(ref.Reference.tearDownClass.__func__)

    def setUp(self):
        from playwright.sync_api import expect
        self.expect = expect
        self.server.offline = True
        self.assertEqual(len(RAW),25541)
        self.assertEqual(RAW.count(b'\xf7'),379)
        self.assertEqual(SCRIPT.count(PIN),1)
        self.errors = []
        self.p = p = self.browser.new_page()
        self.addCleanup(p.close)
        p.set_default_timeout(10000)
        p.add_init_script(FAKE)
        p.on('pageerror',lambda e:self.errors.append(str(e)))
        self.script = SCRIPT.replace(PIN,sha256(RAW).hexdigest())

        def local(route):
            req=route.request
            if req.method!='GET' or not req.url.startswith(self.base+'/'):
                self.errors.append(req.url)
                return route.abort()
            if req.url.endswith('/midi_preview.js'):
                response=route.fetch()
                self.assertEqual(response.text(),SCRIPT)
                return route.fulfill(response=response,body=self.script)
            route.continue_()
        p.route('**/*',local)

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertEqual(self.p.evaluate('port4'),0)

    def open(self):
        self.p.goto(self.base)
        self.p.click('.settings-btn')
        self.p.click('#midi-connect')
        self.expect(self.p.locator('#midi-status')).to_contain_text('MIDI connected')

    def upload(self, data):
        return dict(name='untrusted.syx',mimeType='application/octet-stream',buffer=data)

    def library(self):
        self.open()
        self.p.click('[data-view="library"]')
        self.p.set_input_files('#local-syx',self.upload(RAW))
        self.assertEqual(self.p.evaluate('[sent.length,reads.length,prompts.length]'),[0,0,0])
        return self.p.locator('#collection').get_by_text('Check & Sync',exact=True)

    def test_library(self):
        button=self.library()
        button.click()
        self.expect(self.p.locator('#collection')).to_contain_text('cancelled')
        self.assertEqual(self.p.evaluate('[sent.length,reads.length]'),[0,0])
        self.p.evaluate('window.accept=true')
        button.click()
        self.expect(self.p.locator('#collection')).to_contain_text('379 / 379 exact blocks',timeout=18000)
        prompts=self.p.evaluate('prompts')
        self.assertEqual(len(prompts),2)
        for prompt in prompts:
            self.assertIn(LABEL+' to MONTAGE M6 Port 1 (Yamaha)',prompt)
            self.assertIn('will not Store',prompt)
        self.assertEqual(bytes(self.p.evaluate('sent.flat()')),RAW)
        self.assertEqual(self.p.evaluate('reads'),[379])
        with self.p.expect_download() as dl:
            self.p.locator('#collection').get_by_text('Download readback #').click()
        self.assertEqual(dl.value.path().read_bytes(),RAW)

    def test_missing_fm(self):
        button=self.library()
        self.p.evaluate('window.accept=true;window.omit=true')
        button.click()
        self.expect(self.p.locator('#collection')).to_contain_text('No download',timeout=18000)
        self.assertFalse(self.p.locator('#collection').get_by_text('Download readback #').count())
        self.assertTrue(self.p.get_by_text('Download capture .syx',exact=True).is_disabled())

    def test_settings(self):
        self.open()
        self.p.get_by_label('Verified capture for audition').set_input_files(self.upload(RAW))
        button=self.p.get_by_text('Audition '+LABEL,exact=True)
        self.p.select_option('#midi-out','4')
        self.expect(button).to_be_disabled()
        self.p.select_option('#midi-out','out')
        self.p.evaluate('window.stale=true;window.accept=true')
        button.click()
        self.expect(self.p.locator('#midi-panel')).to_contain_text('No sound sent')
        self.assertEqual(self.p.evaluate('[sent.length,reads.length,prompts.length]'),[0,0,1])

    def test_rejections(self):
        self.open()
        picker=self.p.get_by_label('Verified capture for audition')
        def reject(data,reason):
            picker.set_input_files(self.upload(data))
            self.expect(self.p.locator('#midi-panel')).to_contain_text(reason)
            self.assertTrue(self.p.get_by_text('Audition captured sound',exact=True).is_disabled())
            self.assertEqual(self.p.evaluate('[sent.length,reads.length,prompts.length,port4]'),[0,0,0,0])
        data=sample()
        data[bytes.fromhex('10000200')][17]+=1
        reject(dump(data),'differs')
        self.open()
        reject(RAW[:-1],'differs')
        self.open()
        data=sample()
        key=bytes.fromhex('10000200')
        data[key]=data.pop(key)
        reject(dump(data),'differs')
        self.script=SCRIPT
        self.open()
        reject(RAW,'differs')
        # Independently exercise the secondary checks with test-only digest substitutions.
        for address,index,reason in [('06000000',0,'Performance name'),('31000000',61,'Part settings'),
                ('31020000',49,'Part settings'),('10000200',21,'Part settings'),
                ('11000100',3,'Part settings'),('20000000',None,'inventory'),
                ('31000000',None,'inventory')]:
            data=sample()
            key=bytes.fromhex(address)
            if index is None:
                data[key[:2]+bytes([99,0])]=data.pop(key)
            else:
                data[key][index]^=1
            raw=dump(data)
            self.script=SCRIPT.replace(PIN,sha256(raw).hexdigest())
            self.open()
            reject(raw,reason)

    def test_previous_draft_address_rules(self):
        from test_designer_native import fixture, TARGET
        for top in (32,49):
            raw=fixture(engine=top)
            self.script=SCRIPT.replace(TARGET,sha256(raw).hexdigest())
            self.open()
            self.p.get_by_label('Verified capture for audition').set_input_files(self.upload(raw))
            self.expect(self.p.locator('#midi-panel')).to_contain_text('Unexpected native edit-buffer address')
            self.assertEqual(self.p.evaluate('[sent.length,reads.length,prompts.length,port4]'),[0,0,0,0])
