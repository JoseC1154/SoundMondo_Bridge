# FILE: test_designer_sources.py
"""Local source selection with synthetic VST3 fixtures and test-only pins."""
import io
import os
from pathlib import Path
import unittest
from unittest.mock import patch
import zipfile

import test_designer_dusk as dusk
from experiments import ax_op1 as ax, ax_web

SCRIPT = "designer_sources.js"


class Sources(unittest.TestCase):
    def test_production_scope(self):
        js = Path(SCRIPT).read_text()
        for pin in (ax.BASE, ax.WARM, ax.SONG, dusk.dg.PAD):
            self.assertEqual(js.count(pin), 1)
        for forbidden in (ax.BRIGHT, ax.EXPECTED, dusk.dg.CANONICAL, "fetch(", "XMLHttpRequest",
                          "localStorage", "sessionStorage", "indexedDB", "requestMIDIAccess"):
            self.assertNotIn(forbidden, js)

    @unittest.skipUnless(os.getenv("CHROMIUM_PATH"), "Requires Chromium")
    def test_collection(self):
        from playwright.sync_api import sync_playwright, expect
        dusk.Designer.setUpClass()
        self.addCleanup(dusk.Designer.tearDownClass)
        fixture = dusk.Designer()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        url = fixture.url
        bright = fixture.base[:24251] + bytes([76]) + fixture.base[24252:]
        buf = io.BytesIO()
        name = "Presets/Synths/Test.vstpreset"
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(name, fixture.base)
            z.comment = bytes(48663 - buf.tell() - 46 - len(name) - 22)
        song = buf.getvalue()
        pins = dict(zip(dusk.PINS, fixture.pins))
        pins.update({ax.BRIGHT:ax.digest(bright), ax.SONG:ax.digest(song)})
        ax_web._PENDING.clear()
        with patch.multiple(ax, BRIGHT=ax.digest(bright), SONG=ax.digest(song)), sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"])
            page = browser.new_page()
            page.set_default_timeout(12000)
            posts, downloads, external, errors = [], [], [], []
            page.on("download",lambda d:downloads.append(d))
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("request",lambda r:posts.append(r.url) if r.method=="POST" else None)
            def local(r):
                if r.request.url.startswith(url+"/"):
                    return r.continue_()
                external.append(r.request.url)
                r.abort()
            page.route("**/*",local)
            for path in [SCRIPT, "designer_op1.js", "designer_dusk.js"]:
                script = Path(path).read_text()
                for old,new in pins.items():
                    script = script.replace(old,new)
                page.route("**/"+path,lambda r,*,s=script:r.fulfill(body=s,content_type="text/javascript"))
            page.goto(url)
            page.click('.nav-btn[data-view="designer"]')
            def q(key):
                return page.locator("#"+key)
            def file(data,n="source.vstpreset"):
                return dict(name=n,mimeType="application/octet-stream",buffer=data)
            def load(*items):
                q("sources-files").set_input_files(list(items))
                expect(q("sources-list").locator("li")).to_have_count(len(items))
            def ask(text):
                q("sources-brief").fill(text)
            def use():
                q("sources-use").click()
            original = file(fixture.base,"<img>.vstpreset")
            warm, pad = file(fixture.warm,"warm.vstpreset"),file(fixture.pad,"pad.vstpreset")
            layer = "Create a warm electric piano with an atmospheric pad"
            ask("Warmer EP")
            load(file(bright),file(fixture.base,"bad.song"),file(bytes(999999)),file(fixture.base[:-1]))
            expect(q("sources-use")).to_be_disabled()
            # A slow hash must not repopulate a replacement collection.
            page.evaluate("""() => {
              const read = File.prototype.arrayBuffer;
              File.prototype.arrayBuffer = async function() {
                if (this.name === 'slow.vstpreset') {
                  await new Promise(resolve => window.finishRead = resolve);
                }
                return read.call(this);
              };
            }""")
            q("sources-files").set_input_files(file(fixture.base,"slow.vstpreset"))
            page.wait_for_function("typeof window.finishRead === 'function'")
            load(pad)
            page.evaluate("window.finishRead()")
            page.evaluate("() => new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
            expect(q("sources-list")).to_contain_text("Dark Atmo Pad")
            expect(q("sources-use")).to_be_disabled()
            load(original,original)
            expect(q("sources-list")).to_contain_text("Duplicate")
            expect(q("sources-use")).to_be_disabled()
            q("sources-files").set_input_files([original]*9)
            expect(q("sources-status")).to_contain_text("up to eight")
            load(warm,pad)
            expect(q("sources-use")).to_be_disabled()
            ask(layer)
            expect(q("sources-use")).to_be_enabled()
            load(original,warm,pad)
            expect(q("sources-choice")).to_be_visible()
            expect(q("sources-use")).to_be_disabled()
            expect(q("sources-list").locator("img")).to_have_count(0)
            for bad in ["bright and warm EP","warmer EP with delay","more bite","like that song",layer+"!"]:
                ask(bad)
                expect(q("sources-use")).to_be_disabled()
            ask(layer)
            q("sources-host").select_option("warm")
            use()
            expect(q("dusk-auth")).not_to_be_checked()
            expect(q("dusk-review")).to_be_disabled()
            self.assertFalse(posts or downloads)
            q("dusk-auth").check()
            q("dusk-review").click()
            expect(q("dusk-result")).to_contain_text("warm.vstpreset")
            q("dusk-ack").check()
            with page.expect_response("**/api/designer-dusk") as revoked:
                q("sources-host").select_option("original")
            self.assertTrue(revoked.value.ok)
            self.assertFalse(dusk.web._PENDING)
            expect(q("dusk-download")).to_be_disabled()
            use()
            q("dusk-auth").check()
            q("dusk-review").click()
            expect(q("dusk-result")).to_contain_text("original")
            q("dusk-ack").check()
            self.assertFalse(downloads)
            with page.expect_download() as d:
                q("dusk-download").click()
            self.assertEqual(d.value.path().read_bytes(),fixture.out)
            for phrase,expected in [("Warmer EP",fixture.warm),("Brighter electric piano",bright)]:
                ask(phrase)
                use()
                expect(q("op1-ack")).not_to_be_checked()
                q("op1-review").click()
                expect(q("op1-ready")).to_be_visible()
                q("op1-ack").check()
                with page.expect_download() as d:
                    q("op1-download").click()
                self.assertEqual(d.value.path().read_bytes(),expected)
            load(original,file(song,"baseline.song"))
            expect(q("sources-use")).to_be_disabled()
            q("sources-host").select_option("song")
            use()
            q("op1-review").click()
            expect(q("op1-result")).to_contain_text("baseline.song")
            q("op1-ack").check()
            with page.expect_response("**/api/designer-op1") as revoked:
                load(original)
            self.assertTrue(revoked.value.ok)
            self.assertFalse(ax_web._PENDING)
            expect(q("op1-ready")).to_be_hidden()
            page.set_viewport_size({"width":390,"height":844})
            self.assertTrue(q("sources-panel").evaluate("e=>e.scrollWidth<=e.clientWidth+1"))
            use()
            q("op1-review").click()
            expect(q("op1-ready")).to_be_visible()
            ask("other")
            expect(q("op1-ready")).to_be_hidden()
            q("sources-clear").click()
            expect(q("sources-list")).to_be_empty()
            expect(q("op1-review")).to_be_disabled()
            self.assertEqual(len(downloads),3)
            self.assertFalse(external)
            self.assertEqual(set(posts),{url+"/api/designer-dusk",url+"/api/designer-op1"})
            page.route("https://preview.invalid/**",lambda r:r.fulfill(body=Path("index.html").read_text(),
                content_type="text/html") if r.request.url.endswith("/") else r.fulfill(
                body=Path(SCRIPT).read_text(),content_type="text/javascript") if r.request.url.endswith(SCRIPT) else r.abort())
            page.goto("https://preview.invalid/#designer")
            expect(q("sources-panel")).to_be_hidden()
            self.assertFalse(errors)
            browser.close()
