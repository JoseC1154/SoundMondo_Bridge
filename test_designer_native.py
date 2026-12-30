# FILE: test_designer_native.py
"""Synthetic packets only. Test substitutions never modify files on disk."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import unittest

import test_offline

SOURCE = '4fed25b9643a690a49b51a1e22e57a2f6a35a6a8d22c209f8cb60f23089d6a9a'
TARGET = 'c3b4a81dc1d275df2e27409762a496b6fc9ee1f3e977519abcae5dc9ecebff12'
JS = Path('designer_native.js').read_text()


def packet(key, body):
    data = bytes([13, *key]) + body
    return bytes([240,67,0,127,28,*divmod(len(data),128)]) + data + bytes([-sum(data)%128,247])


def fixture(level=80, send=12, algorithm=12, count=241, name=b"Classic 80's DX7 EP",
            engine=48, op=6, duplicate=False, reverse=False):
    # Arbitrary padding and dummy addresses, no captured packet inventory.
    rows = [packet([4,4,0,0], b''),
            packet([6,0,0,0], name.ljust(20,b'\0')),
            packet([engine,0,0,0], bytes(60)+bytes(divmod(algorithm,128))),
            packet([48,2,op,0], bytes(48)+bytes(divmod(level,128))),
            packet([16,0,2,0], bytes(20)+bytes(divmod(send,128)))]
    if reverse:
        rows[2], rows[3] = rows[3], rows[2]
    n = count-len(rows)-1
    width, extra = divmod(15942-sum(map(len,rows))-14*(n+1), n)
    for i in range(n):
        key = [6,0,0,0] if duplicate and i==0 else [6,4+i//128,i%128,0]
        rows.append(packet(key, bytes([i%128])*(width+(i<extra))))
    return b''.join(rows)+packet([5,4,0,0], b'')


A, B = fixture(), fixture(72,21)


def synthetic(data=A, expected=B):
    return JS.replace(SOURCE,sha256(data).hexdigest()).replace(TARGET,sha256(expected).hexdigest())


class Native(unittest.TestCase):
    def probe(self, script, data, expected=None):
        code = script+"""
const assert=require('node:assert/strict');
const data=Buffer.from(process.argv[1],'hex'), before=Buffer.from(data);
module.exports.build(data).then(result=>console.log(Buffer.from(result).toString('hex')),
  ()=>console.log('reject')).finally(()=>assert.deepEqual(data,before));
"""
        result = subprocess.run(['node','-e',code,data.hex()], check=True, capture_output=True, text=True)
        self.assertEqual(result.stdout.strip(), expected.hex() if expected else 'reject')

    def test_exact(self):
        self.assertEqual(len(A),15942)
        self.assertEqual(sum(x!=y for x,y in zip(A,B)),4)
        self.assertEqual(JS.count(SOURCE),1)
        self.assertEqual(JS.count(TARGET),1)
        self.assertIn(TARGET,Path('midi_preview.js').read_text())
        self.probe(synthetic(), A, B)
        self.probe(JS, A)
        self.probe(synthetic(expected=A), A)
        for data in (B, A[:-1], A+b'x', fixture(reverse=True), fixture(level=79)):
            self.probe(synthetic(),data)

    def test_structural_guards_even_with_test_pins(self):
        for change in [dict(name=b'Other'),dict(engine=32),dict(algorithm=13),dict(op=7),
                       dict(level=81),dict(send=11),dict(level=208),dict(send=140),
                       dict(duplicate=True),dict(count=240)]:
            # Independently pin what a blind low-byte rewrite would produce.
            data=fixture(**change)
            expected=fixture(**{**change,'level':72,'send':21})
            with self.subTest(change=change):
                self.probe(synthetic(data,expected),data)
        for at in [0,2,6,12,-1]:
            def flip(data):
                return data[:at]+bytes([data[at]^1])+data[(at%len(data))+1:]
            self.probe(synthetic(flip(A),flip(B)),flip(A))

    @unittest.skipUnless(os.getenv("CHROMIUM_PATH"), "Requires Chromium")
    def test_browser(self):
        from playwright.sync_api import sync_playwright, expect
        server = test_offline.Offline("test_runtime")
        server.setUp()
        self.addCleanup(server.doCleanups)
        with server.launched() as (url,_), sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"])
            p = browser.new_page(viewport=dict(width=390,height=844))
            p.set_default_timeout(7000)
            errors, downloads = [], []
            p.on("pageerror",lambda e:errors.append(str(e)))
            p.on("download",lambda d:downloads.append(d))
            p.add_init_script("Object.defineProperty(navigator,'requestMIDIAccess',{value:undefined})")

            def local(route):
                req=route.request
                if req.method!='GET' or not req.url.startswith(url+'/'):
                    errors.append(req.url)
                    return route.abort()
                if req.url.endswith(('/designer_native.js','/midi_preview.js')):
                    res=route.fetch()
                    body=res.text()
                    if req.url.endswith('/designer_native.js'):
                        self.assertEqual(body,JS)
                        body=synthetic()
                    else:
                        body=body.replace(TARGET,sha256(B).hexdigest())
                    return route.fulfill(response=res,body=body)
                route.continue_()
            p.route('**/*',local)
            p.goto(url)
            def nav(name):
                p.click('.nav-btn[data-view="'+name+'"]')
            def q(key):
                return p.locator('#native-relay-'+key)
            def file(data):
                return dict(name='exercise.syx',mimeType='application/octet-stream',buffer=data)
            def review(data=A):
                q('file').set_input_files(file(data))
                self.assertFalse(q('auth').is_checked())
                q('auth').check()
                q('review').click()
            nav('designer')
            review(B)
            expect(q('status')).to_contain_text('factory')
            expect(q('save')).to_be_disabled()
            review()
            expect(q('ready')).to_be_visible()
            self.assertTrue(q('panel').evaluate('e=>e.scrollWidth<=e.clientWidth+1'))
            expect(q('save')).to_be_disabled()
            q('ack').check()
            q('save').evaluate('e=>e.click()')
            q('auth').uncheck()
            expect(q('save')).to_be_disabled()
            review()
            q('ack').check()
            q('file').set_input_files(file(B))
            expect(q('ready')).to_be_hidden()
            review()
            q('ack').check()
            p.evaluate("""() => {window.orig=File.prototype.arrayBuffer;
              File.prototype.arrayBuffer=function(){return new Promise(resolve=>{
                window.releaseRead=()=>resolve(orig.call(this))})}}""")
            q('save').click()
            nav('library')
            p.evaluate("File.prototype.arrayBuffer=orig; releaseRead()")
            nav('designer')
            expect(q('ready')).to_be_hidden()
            review()
            q('ack').check()
            # A changed file on disk after review cannot use the approved bytes.
            p.evaluate("File.prototype.arrayBuffer=async()=>new ArrayBuffer(15942)")
            q('save').click()
            expect(q('status')).to_contain_text('Choose the exact factory')
            p.evaluate("() => {File.prototype.arrayBuffer=orig}")
            review()
            q('ack').check()
            self.assertEqual(downloads,[])
            with p.expect_download() as event:
                q('save').click()
            self.assertEqual(event.value.path().read_bytes(), B)
            self.assertEqual(event.value.suggested_filename,'Velvet Relay EP - native draft.syx')
            expect(q('save')).to_be_disabled()
            nav('library')
            p.set_input_files('#local-syx',file(event.value.path().read_bytes()))
            p.locator('#collection').get_by_text('Check & Sync',exact=True).click()
            expect(p.locator('#collection')).to_contain_text('Velvet Relay EP')
            expect(p.locator('#collection')).to_contain_text('No sound sent')
            p.click('.settings-btn')
            p.get_by_label('Verified capture for audition').set_input_files(file(B))
            expect(p.locator('#midi-panel')).to_contain_text('Candidate ready. Nothing sent.')
            self.assertEqual(len(downloads),1)
            self.assertEqual(errors,[])
            browser.close()
