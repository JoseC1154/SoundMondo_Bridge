# FILE: test_designer_destinations.py
"""Real local UI with synthetic fingerprints and mock MIDI only."""
import os
import unittest

import test_designer_native as relay
import test_dusk_sync as dusk
import test_tasting_menu as menu

LAYER = 'Warm electric piano with an atmospheric pad that swells with the Super Knob'
SINGLE = 'I’d like a warm, soft EP with a spacious tone'


@unittest.skipUnless(os.getenv('CHROMIUM_PATH'), 'Requires local Chromium')
class Native(unittest.TestCase):
    setUpClass = classmethod(dusk.Dusk.setUpClass.__func__)
    tearDownClass = classmethod(dusk.Dusk.tearDownClass.__func__)
    upload = dusk.Dusk.upload

    def setUp(self):
        dusk.Dusk.setUp(self)
        p = self.p
        p.route('**/designer_native.js', lambda r: r.fulfill(
            content_type='text/javascript', body=relay.synthetic()))
        p.on('download', lambda d: self.errors.append('unexpected download'))
        p.goto(self.base)
        p.click('.nav-btn[data-view="designer"]')

    def tearDown(self):
        dusk.Dusk.tearDown(self)
        self.assertEqual(self.p.evaluate('[sent.length,reads.length,prompts.length]'), [0,0,0])

    def test_choices(self):
        p = self.p
        p.set_viewport_size(dict(width=390,height=844))
        for text in ('soft EP','not a warm soft EP','warm and bright EP','copy this song','warm EP'):
            p.fill('#sources-brief', text)
            self.expect(p.locator('#sources-destinations')).to_be_hidden()
        p.fill('#sources-brief', SINGLE)
        self.expect(p.locator('#sources-native')).to_contain_text('factory')
        p.click('#sources-native')
        self.expect(p.locator('#native-relay-file')).to_be_focused()
        p.set_input_files('#native-relay-file',self.upload(relay.A))
        p.check('#native-relay-auth')
        p.click('#native-relay-review')
        p.check('#native-relay-ack')
        self.assertTrue(p.is_enabled('#native-relay-save'))
        p.click('#native-relay-back')
        self.assertEqual(p.input_value('#sources-brief'),SINGLE)
        p.fill('#sources-brief',LAYER)
        self.assertTrue(p.is_disabled('#native-relay-save'))
        self.assertFalse(p.is_checked('#native-relay-auth'))
        self.expect(p.locator('#sources-native')).to_contain_text('Use verified')
        p.click('#sources-esp')
        self.expect(p.locator('#sources-files')).to_be_focused()
        p.click('#sources-native')
        self.assertTrue(p.locator('#sources-panel').evaluate('e=>e.scrollWidth<=e.clientWidth+1'))
        p.click('#sources-cancel')
        self.assertEqual(p.input_value('#sources-brief'),LAYER)

    def test_queue(self):
        p = self.p
        p.fill('#sources-brief','warm EP with a swelling atmospheric pad')
        p.click('#sources-native')
        p.set_input_files('#sources-capture',self.upload(dusk.RAW[:-1]+b'x'))
        self.assertTrue(p.is_disabled('#sources-queue'))
        p.check('#sources-permission')
        p.click('#sources-queue')
        self.expect(p.locator('#sources-message')).to_contain_text('Could not add')
        p.check('#sources-permission')
        p.set_input_files('#sources-capture',self.upload(dusk.RAW))
        self.assertFalse(p.is_checked('#sources-permission'))
        p.check('#sources-permission')
        p.eval_on_selector('#sources-queue','e=>e.click()')
        self.assertTrue(p.is_visible('#sources-reuse'))
        p.click('#sources-queue')
        row = p.locator('#collection')
        self.expect(row).to_contain_text('Dusk Glass EP')
        row.get_by_text('Check & Sync',exact=True).click()
        self.expect(row).to_contain_text('No sound sent')

    def test_menu_and_stale_checks(self):
        p = self.p
        p.fill('#sources-brief','my own idea')
        p.click('#sources-menu summary')
        p.click('[data-candidate="hall"] a')
        self.expect(p.locator('#native-relay-file')).to_be_focused()
        p.evaluate("""const check = window.bridgeCheckDuskDraft;
            window.bridgeCheckDuskDraft = async b => {
              await check(b); await new Promise(resolve=>window.resumeCheck=resolve);
            }; void 0""")
        for action in ('replace','revoke','edit','navigate'):
            p.click('[data-candidate="pad"] a')
            self.assertEqual(p.input_value('#sources-brief'),'my own idea')
            p.set_input_files('#sources-capture',self.upload(dusk.RAW))
            p.check('#sources-permission')
            p.click('#sources-queue')
            p.wait_for_function('!!window.resumeCheck')
            if action=='replace':
                p.set_input_files('#sources-capture',self.upload(relay.A))
            elif action=='revoke':
                p.uncheck('#sources-permission')
            elif action=='edit':
                p.fill('#sources-brief',SINGLE)
                p.fill('#sources-brief','my own idea')
            else:
                p.click('.settings-btn')
            p.evaluate('window.resumeCheck(); delete window.resumeCheck')
            self.assertTrue(p.is_disabled('#sources-queue'))
            self.expect(p.locator('#collection')).not_to_contain_text('Dusk Glass EP')


@unittest.skipUnless(os.getenv('CHROMIUM_PATH'), 'Requires local Chromium')
class Presets(unittest.TestCase):
    setUp, tearDown, load = menu.Menu.setUp, menu.Menu.tearDown, menu.Menu.load

    def test_followup(self):
        p = self.page
        p.fill('#sources-brief','warm EP')
        p.click('#sources-refine')
        p.fill('#sources-brief','add an airy pad')
        p.click('#sources-esp')
        self.load(self.original,self.pad)
        self.assertEqual(p.input_value('#sources-brief'),'add an airy pad')
        p.click('#sources-use')
        self.assertFalse(p.is_checked('#dusk-auth'))
        self.assertTrue(p.is_disabled('#dusk-review'))
        self.assertFalse(self.posts or self.downloads)

    def test_review_scope(self):
        self.load(self.original,self.pad,self.classic)
        p = self.page
        for text,kind in ((LAYER,'dusk'),(SINGLE,'velvet')):
            p.fill('#sources-brief',text)
            p.click('#sources-esp')
            self.expect(p.locator('#sources-use')).to_be_focused()
            p.click('#sources-use')
            p.check('#'+kind+'-auth')
            p.click('#'+kind+'-review')
            p.check('#'+kind+'-ack')
            self.assertTrue(p.is_enabled('#'+kind+'-download'))
            p.click('#sources-native')
            self.assertTrue(p.is_disabled('#'+kind+'-download'))
            self.assertFalse(p.is_checked('#'+kind+'-auth'))
            self.assertEqual(p.input_value('#sources-brief'),text)
            self.expect(p.locator('#sources-list li')).to_have_count(3)
        self.assertFalse(self.downloads)
