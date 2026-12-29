# FILE: test_designer_op1.py
"""Synthetic VST3 and ZIP only. Replace pins exclusively inside tests."""
from http.client import HTTPConnection
import io
import json
import os
from pathlib import Path
from threading import Thread
import unittest
from unittest.mock import patch
import zipfile

import bridge
from experiments import ax_op1 as ax, ax_web as web
from test_ax_op1 import SyntheticPreset

PINS = (ax.BASE, ax.EXPECTED, ax.SONG, ax.WARM, ax.BRIGHT)
API = "/api/designer-op1"
PAGE = bytes(range(32))


class Designer(SyntheticPreset, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = bridge.ThreadingHTTPServer(("127.0.0.1", 0), bridge.Handler)
        cls.server.forge = (bridge.prepare_forge(Path(os.environ["PAIR_FORGE_HTML"]))
                            if os.getenv("PAIR_FORGE_HTML") else b"<html></html>")
        cls.url = "http://127.0.0.1:" + str(cls.server.server_port)
        Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        super().setUp()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("Presets/Synths/Test.vstpreset", self.start)
            z.comment = bytes(48663 - buf.tell() - 46 - len("Presets/Synths/Test.vstpreset") - 22)
        self.song = buf.getvalue()
        self.assertEqual(len(self.song), 48663)
        pin = patch.object(ax, "SONG", ax.digest(self.song))
        pin.start()
        self.addCleanup(pin.stop)
        self.warm = self.start[:24251]+bytes([64])+self.start[24252:]
        self.bright = self.start[:24251]+bytes([76])+self.start[24252:]
        tones = patch.multiple(ax, WARM=ax.digest(self.warm), BRIGHT=ax.digest(self.bright))
        tones.start()
        self.addCleanup(tones.stop)
        web._PENDING.clear()

    def post(self, data, status=200, path=API, **headers):
        c = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        c.request("POST", path, data, {"Origin": self.url, "Content-Type":"application/octet-stream", **headers})
        r = c.getresponse()
        self.assertEqual(r.status, status)
        if status == 200:
            self.assertEqual(r.getheader("Cache-Control"), "no-store")
        out = r.read()
        c.close()
        return out

    def test_listening_only(self):
        def sketch(data, status=200, **headers):
            return self.post(data, status, "/api/ep-plan", **{"Content-Type":"application/json", **headers})
        body = b'{"brief":"A warm EP with soft attack"}'
        out = json.loads(sketch(body))
        self.assertEqual(set(out), {"schema", "status", "goals"})
        self.assertEqual([g["choice"] for g in out["goals"]], ["warm", "soft attack"])
        self.assertEqual(json.loads(sketch(b'{"brief":"warm bright EP"}'))["status"], "clarify")
        for bad in [b'{"brief":true}', b'{"brief":"EP","brief":"EP"}',
                    b'{"brief":"EP","file":"path"}', b'{"brief":"' + b'a'*161 + b'"}', b'x'*1025]:
            sketch(bad, 400)
        sketch(body, 403, Origin="null")
        sketch(body, 403, Host="other")
        sketch(body, 415, **{"Content-Type":"text/plain"})
        self.assertFalse(web._PENDING)

    def test_transport(self):
        review = b"R" + PAGE + bytes(32) + self.start
        for headers, code in [({"Origin":"null"},403), ({"Host":"bad"},403),
                              ({"Content-Length":"500000"},400), ({"Content-Type":"text/plain"},400),
                              ({"Content-Encoding":"gzip"},400), ({"Transfer-Encoding":"chunked"},400)]:
            self.post(review, code, **headers)
        for bad in [review[:-1], review+b"X", review[:-1]+b"x", b"path", b"D"+review[1:],
                    b"R"+bytes(64)+self.start, b"R"+PAGE+bytes(32)+self.end]:
            self.post(bad, 400)

    def test_tones(self):
        for source in [self.start, self.song]:
            def review(action):
                return bytes.fromhex(json.loads(self.post(action+PAGE+bytes(32)+source))["ticket"])
            for action, expected in [(b"W",self.warm),(b"B",self.bright)]:
                token = review(action)
                self.assertEqual(self.post(b"D"+PAGE+token+source),expected)
                self.post(b"D"+PAGE+token+source,400)
            warm = review(b"W")
            bright = review(b"B")
            self.post(b"D"+PAGE+warm+source,400)
            self.assertEqual(self.post(b"D"+PAGE+bright+source),self.bright)
            self.post(b"L"+PAGE+bytes(32)+source,400)
            with patch.object(ax,"WARM",ax.BRIGHT):
                self.post(b"W"+PAGE+bytes(32)+source,400)
        for preset in [self.warm,self.bright,self.end]:
            self.post(b"B"+PAGE+bytes(32)+preset,400)

    def test_binding(self):
        for source in [self.start, self.song]:
            def ticket():
                return bytes.fromhex(json.loads(self.post(b"R"+PAGE+bytes(32)+source))["ticket"])
            old, new = ticket(), ticket()
            self.post(b"D"+PAGE+old+source, 400)
            self.post(b"X"+PAGE+old, 400)
            self.post(b"D"+PAGE[::-1]+new+source, 400)
            with self.assertRaises(ValueError):
                web.process(b"D"+PAGE+new+source, "other")
            self.assertEqual(self.post(b"D"+PAGE+new+source), self.end)
            self.post(b"D"+PAGE+new+source, 400)
            token = ticket()
            self.post(b"X"+PAGE+token)
            self.post(b"D"+PAGE+token+source, 400)
            token = ticket()
            self.post(b"D"+PAGE+token+source[:-1]+b"x", 400)
            self.post(b"D"+PAGE+token+source, 400)
            token = ticket()
            with patch.object(web, "monotonic", return_value=float("inf")):
                self.post(b"D"+PAGE+token+source, 400)

    @unittest.skipUnless(os.getenv("CHROMIUM_PATH"), "Set CHROMIUM_PATH")
    def test_browser(self):
        from playwright.sync_api import sync_playwright, expect
        script = Path("designer_op1.js").read_text()
        for old, new in zip(PINS, (ax.BASE, ax.EXPECTED, ax.SONG, ax.WARM, ax.BRIGHT)):
            self.assertIn(old, script)
            script = script.replace(old, new)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"])
            page = browser.new_page()
            page.set_default_timeout(6000)
            errors, downloads, posts = [], [], []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("download", lambda d: downloads.append(d))
            page.on("request", lambda r: posts.append(r.url) if r.method == "POST" else None)
            page.add_init_script("window.calls=0; navigator.requestMIDIAccess=()=>{window.calls++;throw Error()}")
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(self.url+"/") else r.abort())
            page.route("**/designer_op1.js", lambda r: r.fulfill(body=script, content_type="text/javascript"))
            page.goto(self.url)
            page.click('.nav-btn[data-view="designer"]')
            def q(key):
                return page.locator("#op1-"+key)
            def choose(data, name="x.vstpreset"):
                wording = q("brief").input_value()
                q("source").set_input_files(dict(name=name, mimeType="application/octet-stream", buffer=data))
                if wording:
                    q("brief").fill(wording)
                q("review").click()
            scope = page.locator("#plan-scope")
            expect(q("panel")).to_be_hidden()
            scope.select_option("modify")
            expect(q("panel")).to_be_visible()
            for bad in ["", "make it warmer", "more bite", "warm and bright EP", "brighter EP with reverb", "warmer piano",
                        "OP1 64", "rounder EP and louder", "more bite EP"+100*" "]:
                q("brief").fill(bad)
                choose(self.start)
                expect(q("status")).to_contain_text("unsupported")
            self.assertFalse(posts)
            q("brief").fill("Make the EP warmer")
            for bad in [self.end, self.start[:-1], bytes(50000)]:
                choose(bad)
                expect(q("status")).to_contain_text("exact AX")
                expect(q("ready")).to_be_hidden()
            self.assertFalse(posts)
            page.set_viewport_size({"width":390,"height":844})
            for phrase, data, name, label, expected in [
                    ("Make the EP warmer",self.start,"a.vstpreset","Warmer",self.warm),
                    ("Give the electric piano more bite.",self.song,"a.song","Brighter",self.bright)]:
                q("brief").fill(phrase)
                choose(data,name)
                expect(q("result")).to_contain_text(label)
                expect(q("ready")).to_contain_text("fully clockwise")
                expect(q("download")).to_be_disabled()
                self.assertFalse(downloads)
                q("ack").check()
                self.assertFalse(downloads)
                with page.expect_download() as event:
                    q("download").click()
                self.assertEqual(event.value.path().read_bytes(),expected)
                downloads.clear()
            for phrase in ["less bright EP","rounder EP","brighter EP"]:
                q("brief").fill(phrase)
                choose(self.start)
                expect(q("result")).to_contain_text("Brighter" if phrase=="brighter EP" else "Warmer")
                q("ack").check()
                q("brief").fill("warmer EP")
                expect(q("ready")).to_be_hidden()
                expect(q("ack")).not_to_be_checked()
            choose(self.start)
            expect(q("ready")).to_be_visible()
            q("ack").check()
            q("mode").select_option("trial")
            expect(q("ready")).to_be_hidden()
            expect(q("ack")).not_to_be_checked()
            self.assertFalse(downloads)
            choose(self.start)
            expect(q("ready")).to_be_visible()
            q("ack").check()
            scope.select_option("part")
            expect(q("ready")).to_be_hidden()
            scope.select_option("modify")
            expect(q("review")).to_be_disabled()
            choose(self.start)
            expect(q("ready")).to_be_visible()
            q("ack").check()
            choose(self.end)
            expect(q("ready")).to_be_hidden()
            self.assertFalse(downloads)
            for data, name in [(self.start, "<img>.vstpreset"), (self.song, "baseline.song")]:
                choose(data, name)
                expect(q("ready")).to_be_visible()
                expect(q("result").locator("img")).to_have_count(0)
                expect(q("download")).to_be_disabled()
                page.set_viewport_size({"width":390,"height":844})
                self.assertTrue(q("panel").evaluate("e=>e.scrollWidth<=e.clientWidth+1"))
                q("ack").check()
                with page.expect_download() as event:
                    q("download").click()
                self.assertEqual(event.value.path().read_bytes(), self.end)
                expect(q("ready")).to_be_hidden()
            choose(self.start)
            expect(q("ready")).to_be_visible()
            q("ack").check()
            page.route("**"+API, lambda r:r.fulfill(body=self.start,content_type="application/octet-stream"))
            q("download").click()
            expect(q("status")).to_contain_text("Verification failed")
            self.assertEqual(len(downloads), 2)
            self.assertEqual(set(posts), {self.url+API})
            self.assertEqual(page.evaluate("window.calls"), 0)
            page.unroute("**"+API)
            # A new turn always takes its bytes from the same original.
            downloads.clear()
            q("mode").select_option("tone")
            q("brief").fill("I’d like a warmer electric piano.")
            choose(self.start)
            expect(q("history")).to_contain_text("Warmer")
            q("ack").check()
            q("refine").click()
            expect(q("brief")).to_be_focused()
            expect(q("brief")).to_have_value("")
            expect(q("ack")).not_to_be_checked()
            expect(q("history")).to_contain_text("Warmer")
            for bad in ["make it warmer and brighter", "more bite with delay", "not warmer"]:
                q("brief").fill(bad)
                q("review").click()
                expect(q("status")).to_contain_text("unsupported")
                expect(q("ready")).to_be_hidden()
                expect(q("ack")).not_to_be_checked()
            for turn, data, label in [("More bite.", self.bright, "Brighter"),
                                      ("Can you make it warmer?", self.warm, "Warmer")]:
                q("brief").fill(turn)
                q("review").click()
                expect(q("history")).to_contain_text(turn)
                expect(q("result")).to_contain_text(label)
                expect(q("ack")).not_to_be_checked()
                q("ack").check()
                self.assertFalse(downloads)
                with page.expect_download() as event:
                    q("download").click()
                self.assertEqual(event.value.path().read_bytes(), data)
                expect(q("history")).to_contain_text("Last download requested: " + label)
                expect(q("history")).to_contain_text("Audition unconfirmed")
                downloads.clear()
            q("review").click()
            expect(q("status")).to_contain_text("never stack")
            q("ack").check()
            q("language").locator("summary").click()
            q("brief").fill("A warm EP with soft attack and short release")
            with page.expect_request("**/api/ep-plan") as req:
                q("sketch").click()
            self.assertEqual(req.value.post_data_json, {"brief": q("brief").input_value()})
            expect(q("goals").locator("li")).to_have_count(3)
            expect(q("ready")).to_be_hidden()
            expect(q("download")).to_be_disabled()
            q("source").set_input_files(dict(name="draft.vstpreset",mimeType="application/octet-stream",buffer=self.warm))
            expect(q("history")).to_be_empty()
            expect(q("brief")).to_have_value("")
            expect(q("goals")).to_be_empty()
            expect(q("refine")).to_be_hidden()
            q("brief").fill("More bite")
            q("review").click()
            expect(q("status")).to_contain_text("unsupported")
            q("brief").fill("Brighter EP")
            q("review").click()
            expect(q("status")).to_contain_text("exact AX")
            choose(self.start)
            expect(q("ready")).to_be_visible()
            q("ack").check()
            q("reset").click()
            expect(q("history")).to_be_empty()
            expect(q("download")).to_be_disabled()
            expect(q("review")).to_be_disabled()
            q("brief").fill("Make it warmer")
            choose(self.start)
            expect(q("status")).to_contain_text("unsupported")
            self.assertFalse(downloads)
            self.assertEqual(page.evaluate("window.calls"), 0)
            q("mode").select_option("trial")
            # Hold the response until the user leaves this workflow.
            held = []
            page.route("**"+API, lambda r: held.append(r))
            with page.expect_request("**"+API):
                choose(self.start)
            expect(q("status")).to_contain_text("Checking")
            self.assertTrue(held)
            page.click('.nav-btn[data-view="library"]')
            held[0].abort()
            page.click('.nav-btn[data-view="designer"]')
            expect(q("ready")).to_be_hidden()
            expect(q("review")).to_be_disabled()
            post_count = len(posts)
            page.route("https://preview.invalid/**", lambda r: r.fulfill(
                body=Path("index.html").read_text(), content_type="text/html")
                if r.request.url.endswith("/") else
                r.fulfill(body=Path("designer_op1.js").read_text(), content_type="text/javascript")
                if r.request.url.endswith("/designer_op1.js") else r.abort())
            page.goto("https://preview.invalid/#designer")
            scope.select_option("modify", force=True)
            expect(q("panel")).to_be_hidden()
            self.assertEqual(len(posts), post_count)
            self.assertEqual(errors, [])
            browser.close()
