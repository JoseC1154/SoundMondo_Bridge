# FILE: test_home_snapshot.py
"""Real local inspector with synthetic native frames and mock Web MIDI only."""
from hashlib import sha256
import os
import unittest

from experiments.native_part.test_readbacks import dump
from legacy_m6_envelope import VERSION, VERSION_120, awm2_schema
from synth_intelligence.inspect_performance import inspect_capture
from test_dusk_sync import FAKE
import test_reference_web as ref


def snapshot():
    blocks = {addr: bytearray(size) for addr, size in awm2_schema(1)}
    blocks[VERSION] = VERSION_120
    blocks[bytes.fromhex('06000000')] = b'Synthetic'.ljust(20)
    blocks[bytes.fromhex('10000000')] = b'<img>'.ljust(20)
    blocks[bytes.fromhex('06000200')][7:10] = bytes([93, 0, 64])
    blocks[bytes.fromhex('10000200')][17:26:2] = bytes([72, 13, 0, 127, 40])
    blocks[bytes.fromhex('10000100')][2:4] = b'\1\1'
    return dump(blocks)


RAW = snapshot()


@unittest.skipUnless(os.getenv('CHROMIUM_PATH'), 'Requires Chromium')
class Home(unittest.TestCase):
    setUpClass = classmethod(ref.Reference.setUpClass.__func__)
    tearDownClass = classmethod(ref.Reference.tearDownClass.__func__)

    def setUp(self):
        from playwright.sync_api import expect
        self.expect = expect
        self.server.offline = True
        self.server.inputs = dict(forge='cache')
        self.server.merger = None
        self.server.numpy = False
        self.server.package = 'unknown'
        self.errors, self.posts = [], []
        self.p = p = self.browser.new_page()
        self.addCleanup(p.close)
        p.set_default_timeout(5000)
        p.on('pageerror', lambda err: self.errors.append(str(err)))
        p.add_init_script(FAKE.replace('async()=>accessMock', 'async()=>{calls++;return accessMock}') +
                          'Object.assign(window,{calls:0,output1,input1,accessMock,port});')
        def local(route):
            r = route.request
            if not r.url.startswith(self.base + '/') or (r.method != 'GET' and
                    r.url != self.base + '/api/editor-inspect'):
                self.errors.append(r.url)
                return route.abort()
            if r.method == 'POST':
                self.posts.append(r.post_data_buffer)
            route.continue_()
        p.route('**/*', local)
        p.goto(self.base + '/#home')
        self.loc = p.locator
        self.expect(self.loc('#home-runtime')).to_contain_text('Offline · Forge verified from cache')
        self.expect(self.loc('#home-capture')).to_be_disabled()
        self.assertEqual(p.evaluate('calls'), 0)
        self.assertFalse(self.posts)

    def tearDown(self):
        self.assertFalse(self.errors)
        self.assertEqual(self.p.evaluate('[sent.length,port4,prompts.length]'), [0, 0, 0])

    def nav(self, page):
        self.p.click('[data-view="' + page + '"]')

    def library(self, raw):
        self.nav('library')
        self.p.set_input_files('#local-syx', dict(name='<img>.syx', mimeType='application/octet-stream', buffer=raw))
        self.expect(self.loc('#collection li')).to_have_count(1)
        self.nav('editor')
        self.p.select_option('#inspect-source', index=1)
        self.p.click('#inspect-run')

    def test_import_and_remove(self):
        self.library(RAW)
        self.expect(self.loc('#inspect-status')).to_contain_text('Stored settings')
        self.nav('home')
        self.expect(self.loc('#home-origin')).to_contain_text(sha256(RAW).hexdigest()[:12])
        self.expect(self.loc('#home-age')).to_contain_text('File capture time unknown')
        self.expect(self.loc('#home-common')).to_contain_text('Synthetic · Common volume 93')
        self.expect(self.loc('#home-slots article')).to_have_count(16)
        for text in ('<img>', 'AWM2 · Muted · Keyboard on', 'Volume 72 · Raw pan 13',
                     'Reverb 0 · Variation 127 · Dry 40', 'Part 16 · Unknown'):
            self.expect(self.loc('#home-slots')).to_contain_text(text)
        self.assertFalse(self.loc('#home-snapshot img').count())
        for width in (1440, 390, 320):
            self.p.set_viewport_size(dict(width=width, height=840))
            self.assertTrue(self.loc('#workspace').evaluate('e=>e.scrollWidth<=e.clientWidth+1'))
        self.nav('library')
        self.loc('#collection').get_by_text('Remove', exact=True).click()
        self.nav('home')
        self.expect(self.loc('#home-slots article')).to_have_count(0)
        self.assertEqual(self.p.evaluate('calls'), 0)
        self.assertEqual(self.posts, [RAW])

    def test_malformed(self):
        self.library(bytes(len(RAW)))
        self.expect(self.loc('#inspect-status')).to_contain_text('malformed')
        self.nav('home')
        self.expect(self.loc('#home-origin')).to_contain_text('malformed')
        self.expect(self.loc('#home-mix')).to_be_hidden()

    def test_eight_part_display_stub(self):
        raw = bytes(82025)
        report = inspect_capture(RAW)
        report['parts'] = [dict(report['parts'][0], part=i, engine_family='FM-X' if i==8 else 'AWM2',
                                mute=False, keyboard_control=False, volume=i) for i in range(1, 9)]
        self.p.route('**/api/editor-inspect', lambda r: r.fulfill(
            json=dict(sha256=sha256(raw).hexdigest(), report=report)))
        self.library(raw)
        self.expect(self.loc('#inspect-status')).to_contain_text('8 Parts')
        self.nav('home')
        self.expect(self.loc('#home-slots article[data-present]')).to_have_count(8)
        self.expect(self.loc('#home-slots article').nth(7)).to_contain_text('FM-X · Unmuted · Keyboard off')
        self.p.click('#home-clear')
        self.expect(self.loc('#home-slots article')).to_have_count(0)

    def capture(self):
        self.nav('settings')
        self.p.click('#midi-connect')
        frames = [list(data+b'\xf7') for data in RAW.split(b'\xf7')[:-1]]
        self.p.evaluate("""frames=>{output1.send=d=>{
          if(d[2]!==32)throw Error('unexpected write');
          reads.push(1);
          for(const f of frames)input1.dispatchEvent(Object.assign(new Event('midimessage'),{data:new Uint8Array(f)}));
        }}""", frames)
        self.p.get_by_role('button', name='Read current sound', exact=True).click()
        self.nav('home')
        self.expect(self.loc('#home-capture')).to_be_enabled()
        self.assertFalse(self.posts)
        self.loc('#home-capture').evaluate('el=>el.click()')
        self.assertFalse(self.posts)
        self.loc('#home-capture').press('Enter')

    def test_capture_and_same_label_replacement(self):
        self.capture()
        self.expect(self.loc('#home-origin')).to_contain_text('#1 · Manual read')
        self.expect(self.loc('#home-age')).to_contain_text('Captured')
        self.expect(self.loc('#home-common')).to_contain_text('Synthetic')
        self.assertEqual(self.posts, [RAW])
        self.p.evaluate("""()=>{accessMock.inputs.set('in',port(input1.name,'in'));
            accessMock.dispatchEvent(new Event('statechange'))}""")
        self.expect(self.loc('#home-capture')).to_be_disabled()
        self.expect(self.loc('#home-slots article')).to_have_count(0)
        self.assertEqual(self.p.evaluate('[calls, reads.length]'), [1, 1])

    def test_pair_digest_mismatch(self):
        def wrong(route):
            data = route.fetch().json()
            data['sha256'] = '0'*64
            route.fulfill(json=data)
        self.p.route('**/api/editor-inspect', wrong)
        self.capture()
        self.expect(self.loc('#home-origin')).to_contain_text('mismatch')
        self.expect(self.loc('#home-slots article')).to_have_count(0)

    def delay(self):
        self.p.evaluate("""()=>{const f=window.fetch;window.fetch=async(...args)=>{
          const response=await f(...args);
          if(String(args[0]).endsWith('/api/editor-inspect')){
            const data=await response.json();
            await new Promise(r=>{window.release=r;document.body.dataset.delayed='yes'});
            return Response.json(data);
          }return response;
        }}""")

    def test_late_reply_after_clear(self):
        self.delay()
        self.library(RAW)
        self.expect(self.loc('body')).to_have_attribute('data-delayed', 'yes')
        self.nav('home')
        self.p.click('#home-clear')
        self.p.evaluate('release()')
        self.expect(self.loc('#inspect-status')).to_contain_text('Stored settings')
        self.expect(self.loc('#home-slots article')).to_have_count(0)
        self.expect(self.loc('#home-origin')).to_contain_text('cleared')

    def test_late_reply_after_disconnect(self):
        self.delay()
        self.capture()
        self.expect(self.loc('body')).to_have_attribute('data-delayed', 'yes')
        self.nav('settings')
        self.p.click('#midi-disconnect')
        self.p.evaluate('release()')
        self.nav('home')
        self.expect(self.loc('#home-pair')).to_contain_text('disconnected')
        self.expect(self.loc('#home-origin')).to_contain_text('no longer available')
        self.expect(self.loc('#home-slots article')).to_have_count(0)
