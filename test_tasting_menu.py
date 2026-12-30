# FILE: test_tasting_menu.py
"""Synthetic source pins and actual browser review/export paths. No devices."""
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import test_designer_dusk as dusk
import test_designer_velvet as velvet
import test_reference_web as ref
from experiments import ax_op1 as ax, ax_web


def upload(data, name):
    return dict(name=name+'.vstpreset', mimeType="application/octet-stream", buffer=data)


@unittest.skipUnless(os.environ.get("CHROMIUM_PATH"), "Requires local Chromium")
class Menu(unittest.TestCase):
    def setUp(self):
        from playwright.sync_api import sync_playwright, expect
        self.expect = expect
        dusk.Designer.setUpClass()
        self.addCleanup(dusk.Designer.tearDownClass)
        f = self.fixture = dusk.Designer()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.server.offline = True
        self.bright = f.base[:24251] + bytes([76]) + f.base[24252:]
        pins = dict(zip(dusk.PINS, f.pins))
        pins[ax.BRIGHT] = ax.digest(self.bright)
        mock = patch.object(ax, "BRIGHT", ax.digest(self.bright))
        mock.start()
        self.addCleanup(mock.stop)
        ax_web._PENDING.clear()
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        browser = pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"])
        self.addCleanup(browser.close)
        p = self.page = browser.new_page(accept_downloads=True)
        p.set_default_timeout(9000)
        self.errors, self.downloads, self.posts = [], [], []
        p.on("pageerror", lambda e: self.errors.append(str(e)))
        p.on("download", lambda d: self.downloads.append(d))

        def route(r):
            req = r.request
            if not req.url.startswith(f.url+"/"):
                self.errors.append(req.url)
                return r.abort()
            path = req.url[len(f.url)+1:]
            if req.method != "GET":
                self.posts.append(path)
                if path not in ("api/designer-dusk", "api/designer-op1", "api/audition"):
                    self.errors.append(path)
                    return r.abort()
            if path in ("designer_sources.js", "designer_op1.js", "designer_dusk.js"):
                script = Path(path).read_text()
                for old, new in pins.items():
                    script = script.replace(old, new)
                return r.fulfill(body=script, content_type="text/javascript")
            if path == "designer_velvet.js":
                return r.fulfill(body=velvet.synthetic(), content_type="text/javascript")
            r.continue_()
        p.route("**/*", route)
        p.goto(f.url)
        p.click('.nav-btn[data-view="designer"]')
        p.click("#sources-menu summary")
        self.original = upload(f.base,"<img>")
        self.pad = upload(f.pad,"pad")
        self.classic = upload(velvet.ORIGINAL,"classic")

    def tearDown(self):
        self.assertFalse(self.errors)

    def load(self,*files):
        self.page.set_input_files("#sources-files",list(files))
        self.expect(self.page.locator("#sources-list li")).to_have_count(len(files))
        self.expect(self.page.locator("#sources-cards article")).to_have_count(4)

    def pick(self,key):
        return self.page.locator(f'#sources-cards [data-candidate="{key}"] button')

    def approve(self,key,kind):
        p = self.page
        self.pick(key).click()
        self.expect(p.locator("#sources-cards article").first).to_have_attribute("data-candidate",key)
        p.click("#sources-use")
        self.expect(p.locator(f"#{kind}-ack")).not_to_be_checked()
        self.expect(p.locator(f"#{kind}-download")).to_be_disabled()
        if kind != 'op1':
            self.expect(p.locator(f"#{kind}-auth")).not_to_be_checked()
            p.check(f"#{kind}-auth")
        p.click(f"#{kind}-review")
        self.expect(p.locator(f"#{kind}-ready")).to_be_visible()
        self.expect(p.locator(f"#{kind}-download")).to_be_disabled()
        p.check(f"#{kind}-ack")

    def test_four_outputs(self):
        p = self.page
        self.load(self.original,self.pad,self.classic)
        self.assertFalse(p.locator("#sources-cards img").count())
        self.assertFalse(self.posts or self.downloads)
        for i,(key,kind,target) in enumerate([
                ("W","op1",self.fixture.warm), ("B","op1",self.bright),
                ("pad","dusk",self.fixture.out), ("hall","velvet",velvet.EXPECTED)]):
            self.approve(key,kind)
            self.assertEqual(len(self.downloads),i)
            with p.expect_download() as event:
                p.click("#velvet-audition" if key=="hall" else f"#{kind}-download")
            self.assertEqual(event.value.path().read_bytes(),target)
            if key=="hall":
                self.expect(p.locator("#ay-guide")).to_be_visible()
                self.expect(p.locator("#ay-identities")).to_contain_text(ax.digest(target))
                p.click("#taste-browse button")
            else:
                p.click(f"#{kind}-panel [data-taste-back]")
            self.expect(p.locator("#sources-cards")).to_be_visible()
        self.assertEqual(len({item.suggested_filename for item in self.downloads}),4)
        self.assertEqual(self.posts.count("api/audition"),1)
        self.expect(p.locator("#sources-list li")).to_have_count(3)

    def test_boundaries(self):
        p = self.page
        p.set_viewport_size({"width":390,"height":844})
        self.assertEqual(p.locator("#sources-cards button:disabled").count(),4)
        self.load(self.original,self.original,upload(self.bright,"wrong"))
        self.assertEqual(p.locator("#sources-cards button:disabled").count(),4)
        self.load(self.original)
        self.assertIn("Dark Atmo",p.inner_text("#taste-source-pad"))
        self.assertTrue(self.pick("hall").is_disabled())
        self.pick("W").evaluate("e=>e.click()")
        self.assertEqual(p.input_value("#sources-brief"),"")
        self.assertTrue(p.locator("#sources-menu").evaluate("e=>e.scrollWidth<=e.clientWidth+1"))
        self.approve("W","op1")
        with p.expect_response("**/api/designer-op1") as revoked:
            self.pick("B").click()
        self.assertTrue(revoked.value.ok)
        self.assertFalse(ax_web._PENDING)
        self.assertTrue(p.is_disabled("#op1-download"))
        self.assertFalse(p.is_checked("#op1-ack"))
        p.click("#sources-refine")
        p.fill("#sources-brief","Make it warmer")
        self.expect(p.locator("#sources-intent")).to_contain_text("rounder")
        self.load(self.original,upload(self.fixture.warm,"warm"),self.pad)
        self.pick("pad").click()
        self.assertTrue(p.is_disabled("#sources-use"))
        p.select_option("#sources-host","warm")
        p.click("#sources-use")
        p.check("#dusk-auth")
        p.click("#dusk-review")
        p.check("#dusk-ack")
        with p.expect_response("**/api/designer-dusk") as revoked:
            self.load(self.classic)
        self.assertTrue(revoked.value.ok)
        self.assertFalse(dusk.web._PENDING)
        self.assertTrue(p.is_disabled("#dusk-download"))
        self.assertTrue(self.pick("pad").is_disabled())
        self.approve("hall","velvet")
        p.click("#sources-clear")
        self.assertTrue(p.is_disabled("#velvet-download"))
        self.assertFalse(self.downloads)

    def test_navigation_and_recheck(self):
        p = self.page
        p.set_viewport_size({"width":390,"height":780})
        self.load(self.original,self.pad,self.classic)
        self.approve("hall","velvet")
        p.click('[data-view="sound-match"]')
        p.click("#taste-browse button")
        self.expect(p.locator("#sources-menu summary")).to_be_in_viewport()
        self.expect(p.locator("#velvet-ack")).not_to_be_checked()
        self.expect(p.locator("#velvet-audition")).to_be_disabled()
        self.pick("B").focus()
        p.keyboard.press("Enter")
        self.expect(p.locator("#sources-use")).to_be_focused()
        self.expect(p.locator("#sources-brief")).to_have_value("Brighter EP")
        # A stale FileList without a change event cannot transfer old sources.
        p.evaluate("document.getElementById('sources-files').value=''")
        p.click("#sources-use")
        self.assertTrue(p.is_disabled("#sources-use"))
        self.assertTrue(self.pick("B").is_disabled())
        self.assertFalse(self.posts or self.downloads)

    def test_refusal_is_separate(self):
        p = self.page
        self.load(self.classic)
        p.fill("#sources-brief","unknown song with delay")
        before = p.inner_text("#sources-menu")
        p.click('[data-view="sound-match"]')
        p.click("#ref-panel summary")
        fixture = ref.Reference()
        fixture.page, fixture.status = p, p.locator("#ref-status")
        fixture.fit_setup()
        fixture.fit_file("B",ref.exercise(pitch=880))
        p.select_option("#ref-B-recipe","hall")
        fixture.fit("No ranking")
        self.assertEqual(p.inner_text("#ref-advice"),"")
        p.click("#taste-browse button")
        self.assertEqual(p.inner_text("#sources-menu"),before)
        self.assertEqual(p.input_value("#sources-brief"),"unknown song with delay")
        self.assertTrue(p.is_disabled("#sources-use"))
        self.assertFalse(self.posts or self.downloads)
