# FILE: test_designer_velvet.py
"""Synthetic data only. Substitute fingerprints in test script copies, never on disk."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import unittest
import test_offline


BASE = "734b1c69295a5426253b004b317e5ba06ba30f6c0dd978d6c37a98c4edf44480"
DRAFT = "74d972d0edad6570c4837b7a7cfe75e8384aea07d97e012fabe047e334f49d4e"
TEXT = "Create a mellow electric piano with softer tine attack and a spacious hall"
ORIGINAL = bytes([9])*6963 + bytes([12]) + bytes([9])*6622 + bytes([80]) + bytes([9])*461
EXPECTED = ORIGINAL[:6963] + bytes([21]) + ORIGINAL[6964:13586] + bytes([72]) + ORIGINAL[13587:]
JS = Path("designer_velvet.js").read_text()


def synthetic(source=ORIGINAL, draft=EXPECTED):
    return JS.replace(BASE,sha256(source).hexdigest()).replace(DRAFT,sha256(draft).hexdigest())


class Velvet(unittest.TestCase):
    def test_checks(self):
        self.assertEqual(len(ORIGINAL),14048)
        self.assertEqual(JS.count(BASE),1)
        self.assertEqual(JS.count(DRAFT),1)
        for offset in (6963,13586):
            bad = ORIGINAL[:offset]+b"x"+ORIGINAL[offset+1:]
            self.check_script(synthetic(bad),bad,False)
        self.check_script(JS,ORIGINAL,False)
        self.check_script(synthetic(draft=ORIGINAL),ORIGINAL,False)
        self.check_script(synthetic(),ORIGINAL,True)

    def check_script(self, script, source, success):
        result = subprocess.run(["node","-e",script+"""
const input = Buffer.from(process.argv[1],'hex'), before = Buffer.from(input);
module.exports.inspect(input).then(r=>console.log(r.output)).catch(()=>console.log('rejected'))
  .finally(()=>require('node:assert').deepStrictEqual(input,before));
""",source.hex()],check=True,text=True,capture_output=True)
        self.assertEqual(result.stdout.strip(),sha256(EXPECTED).hexdigest() if success else "rejected")

    @unittest.skipUnless(os.getenv("CHROMIUM_PATH"), "Requires Chromium")
    def test_browser(self):
        from playwright.sync_api import sync_playwright, expect
        server = test_offline.Offline("test_runtime")
        server.setUp()
        self.addCleanup(server.doCleanups)
        with server.launched() as (url,_), sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"])
            page = browser.new_page()
            page.set_default_timeout(10000)
            blocked, errors, downloads = [], [], []
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("download",lambda d:downloads.append(d))
            def local(route):
                req = route.request
                if req.method!="GET" or not req.url.startswith(url+"/"):
                    blocked.append(req.url)
                    return route.abort()
                if req.url.endswith("/designer_velvet.js"):
                    response = route.fetch()
                    self.assertEqual(response.text(),JS)
                    return route.fulfill(response=response,body=synthetic())
                route.continue_()
            page.route("**/*",local)
            page.goto(url)
            page.click('.nav-btn[data-view="designer"]')
            def q(key):
                return page.locator("#velvet-"+key)
            def file(data):
                return dict(name="<img>.vstpreset",mimeType="application/octet-stream",buffer=data)
            files = page.locator("#sources-files")
            brief = page.locator("#sources-brief")
            use = page.locator("#sources-use")
            files.set_input_files(file(ORIGINAL))
            for bad in ["mellow EP","warm and mellow EP","make it like a song",TEXT+" and chorus",
                        TEXT+" but brighter",TEXT+" "*99]:
                brief.fill(bad)
                expect(use).to_be_disabled()
            brief.fill(TEXT)
            expect(page.locator("#sources-status")).to_contain_text("Velvet Relay")
            use.click()
            expect(q("panel")).to_be_visible()
            expect(q("brief")).to_have_value(TEXT)
            expect(q("review")).to_be_disabled()
            def approve():
                q("auth").check()
                q("review").click()
                expect(q("ready")).to_be_visible()
                expect(q("receipt").locator("img")).to_have_count(0)
                expect(q("download")).to_be_disabled()
                q("ack").check()
            approve()
            q("download").evaluate("e=>e.click()")
            self.assertFalse(downloads)
            brief.fill("mellow EP")
            expect(q("ready")).to_be_hidden()
            expect(q("download")).to_be_disabled()
            brief.fill(TEXT)
            use.click()
            approve()
            files.set_input_files(file(EXPECTED))
            expect(q("ready")).to_be_hidden()
            expect(use).to_be_disabled()
            files.set_input_files(file(ORIGINAL))
            use.click()
            approve()
            with page.expect_download() as d:
                q("download").click()
            self.assertEqual(d.value.path().read_bytes(),EXPECTED)
            self.assertEqual(d.value.suggested_filename,"Velvet Relay EP.vstpreset")
            expect(q("download")).to_be_disabled()
            page.select_option("#plan-scope","modify")
            expect(q("panel")).to_be_hidden()
            page.select_option("#plan-scope","part")
            q("brief").fill("Mellow EP with softer tine attack and spacious hall.")
            for bad in [ORIGINAL[:-1], ORIGINAL+b"x", EXPECTED, b"x"+ORIGINAL[1:]]:
                q("source").set_input_files(file(bad))
                expect(q("auth")).not_to_be_checked()
                q("auth").check()
                q("review").click()
                expect(q("status")).to_contain_text("original")
                expect(q("ready")).to_be_hidden()
            q("source").set_input_files(file(ORIGINAL))
            approve()
            q("brief").fill("mellow EP")
            expect(q("download")).to_be_disabled()
            q("review").click()
            expect(q("status")).to_contain_text("Specify both")
            q("brief").fill(TEXT)
            approve()
            q("source").set_input_files(file(EXPECTED))
            expect(q("ack")).not_to_be_checked()
            q("source").set_input_files(file(ORIGINAL))
            approve()
            page.set_viewport_size({"width":390,"height":844})
            self.assertTrue(q("panel").evaluate("e=>e.scrollWidth<=e.clientWidth+1"))
            with page.expect_download() as d:
                q("download").click()
            self.assertEqual(d.value.path().read_bytes(),EXPECTED)
            approve()
            # Invalidate a pending download while its second file read is stalled.
            page.evaluate("""() => {
              const read = File.prototype.arrayBuffer;
              File.prototype.arrayBuffer = async function() {
                File.prototype.arrayBuffer = read;
                await new Promise(resolve => window.resumeRead = resolve);
                return read.call(this);
              };
            }""")
            q("download").click()
            page.wait_for_function("typeof window.resumeRead === 'function'")
            q("brief").fill("something else")
            page.evaluate("window.resumeRead()")
            q("brief").fill(TEXT)
            approve()
            page.evaluate("""() => {
              const now = performance.now.bind(performance);
              performance.now = () => now() + 300001;
            }""")
            q("download").click()
            expect(q("ready")).to_be_hidden()
            approve()
            page.click('.nav-btn[data-view="library"]')
            page.click('.nav-btn[data-view="designer"]')
            expect(q("ready")).to_be_hidden()
            self.assertEqual(len(downloads),2)
            self.assertFalse(blocked)
            page.route("https://preview.invalid/**",lambda r:r.fulfill(body=Path("index.html").read_text(),
                content_type="text/html") if r.request.url.endswith("/") else r.fulfill(
                body=JS,content_type="text/javascript") if r.request.url.endswith("designer_velvet.js") else r.abort())
            page.goto("https://preview.invalid/#designer")
            expect(q("panel")).to_be_hidden()
            self.assertFalse(errors)
            browser.close()
