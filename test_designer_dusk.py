# FILE: test_designer_dusk.py
"""Synthetic two-source tests, including the real local Designer entry point."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
import json
import os
from pathlib import Path
from threading import Thread
import unittest
from unittest.mock import patch

import bridge
import test_dusk_glass as fixtures
from experiments import dusk_glass as dg, dusk_web as web
from experiments.ax_op1 import digest

API = "/api/designer-dusk"
PAGE = bytes(range(32))
TEXT = b"Create a warm electric piano with an atmospheric pad"
PINS = dg.ax_op1.BASE, dg.WARM, dg.PAD, dg.CANONICAL


class Designer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = bridge.ThreadingHTTPServer(("127.0.0.1", 0), bridge.Handler)
        cls.server.forge = b"<html></html>"
        cls.url = "http://127.0.0.1:" + str(cls.server.server_port)
        Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        f = fixtures.Structure()
        f.setUp()
        self.warm, self.pad = f.host, f.pad
        self.base = f.host[:24251] + bytes([70]) + f.host[24252:]
        self.out = dg._finish(f.swap)
        self.payload = TEXT + self.base + self.pad
        self.review = b"A" + PAGE + bytes(32) + self.payload
        self.pins = tuple(map(digest, (self.base, f.host, f.pad, self.out)))
        for mock in [patch.multiple(dg.ax_op1, BASE=self.pins[0], WARM=self.pins[1]),
                     patch.multiple(dg, WARM=self.pins[1], PAD=self.pins[2],
                                    CANONICAL=self.pins[3], SWAP=digest(f.swap))]:
            mock.start()
            self.addCleanup(mock.stop)
        web._PENDING.clear()

    def post(self, data, status=200, **headers):
        c = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            c.request("POST", API, data, {"Origin":self.url, "Content-Type":"application/octet-stream", **headers})
            r = c.getresponse()
            self.assertEqual(r.status, status)
            if status == 200:
                self.assertEqual(r.getheader("Cache-Control"), "no-store")
            return r.read()
        finally:
            c.close()

    def token(self):
        return bytes.fromhex(json.loads(self.post(self.review))["ticket"])

    def test_guard(self):
        for headers, code in [({"Host":"remote"},403), ({"Origin":"null"},403),
                              ({"Content-Type":"text/plain"},400), ({"Content-Length":"50000"},400),
                              ({"Content-Encoding":"gzip"},400), ({"Transfer-Encoding":"chunked"},400)]:
            self.post(self.review,code,**headers)
        for data in [self.review[:-1], fixtures.flip(self.review,-2+len(self.review)),
                     fixtures.flip(self.review,200), self.review[:65] + TEXT + self.pad + self.base,
                     self.review[:65] + b"x"*97 + self.base + self.pad, b"Z"+self.review[1:],
                     self.review[:65]+b"warm EP and atmospheric pad with echo"+self.base+self.pad]:
            self.post(data,400)
        with patch.object(dg, "assemble", return_value=fixtures.flip(self.out,100)):
            self.post(self.review,400)
        self.assertFalse(web._PENDING)

    def test_binding(self):
        old, token = self.token(), self.token()
        data = b"D"+PAGE+token+self.payload
        self.post(b"D"+PAGE+old+self.payload,400)
        self.post(b"D"+PAGE[::-1]+token+self.payload,400)
        with self.assertRaises(ValueError):
            web.process(data,"different origin")
        self.assertEqual(self.post(data),self.out)
        self.post(data,400)
        for changed in [TEXT+self.warm+self.pad, TEXT.lower()+self.base+self.pad,
                        fixtures.flip(self.payload,len(self.payload)-1)]:
            prefix = b"D"+PAGE+self.token()
            self.post(prefix+changed,400)
            self.post(prefix+self.payload,400)
        token = self.token()
        self.post(b"X"+PAGE+token)
        self.post(b"D"+PAGE+token+self.payload,400)
        token = self.token()
        with patch.object(web, "monotonic", return_value=float("inf")):
            self.post(b"D"+PAGE+token+self.payload,400)

    def test_concurrent(self):
        data = b"D"+PAGE+self.token()+self.payload
        def take(_):
            try:
                return web.process(data,self.url)
            except ValueError:
                return None
        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(take,range(2)),[self.out,None])

    @unittest.skipUnless(os.getenv("CHROMIUM_PATH"), "Requires Chromium")
    def test_browser(self):
        from playwright.sync_api import sync_playwright, expect
        script = Path("designer_dusk.js").read_text()
        for old,new in zip(PINS,self.pins):
            self.assertEqual(script.count(old),1)
            script = script.replace(old,new)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"])
            page = browser.new_page()
            page.set_default_timeout(5000)
            posts, errors, downloads, external = [], [], [], []
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("download",lambda d:downloads.append(d))
            page.on("request",lambda r:posts.append(r.post_data_buffer) if r.method=="POST" else None)
            page.add_init_script("window.calls=0;navigator.requestMIDIAccess=()=>{window.calls++;throw Error()}")
            def local(r):
                if r.request.url.startswith(self.url+"/"):
                    r.continue_()
                else:
                    external.append(r.request.url)
                    r.abort()
            page.route("**/*",local)
            page.route("**/designer_dusk.js",lambda r:r.fulfill(body=script,content_type="text/javascript"))
            page.goto(self.url)
            page.click('.nav-btn[data-view="designer"]')
            def q(key):
                return page.locator("#dusk-"+key)
            def select(field, data):
                q(field).set_input_files(dict(name="<img>.vstpreset",mimeType="application/octet-stream",buffer=data))
            def approve():
                q("auth").check()
                q("review").click()
                expect(q("ready")).to_be_visible()
                expect(q("ack")).not_to_be_checked()
                expect(q("download")).to_be_disabled()
                q("ack").check()
            expect(q("panel")).to_be_visible()
            select("host",self.base)
            select("pad",self.pad)
            q("auth").check()
            for bad in ["warm and bright EP with atmospheric pad", "like my favorite song",
                        "warm EP with atmospheric pad and delay", "warm EP with atmospheric pad"+" "*97]:
                q("brief").fill(bad)
                q("review").click()
                expect(q("status")).to_contain_text("Only this recipe")
            q("brief").fill(TEXT.decode())
            for field,good,warning in [("host",self.base,"CFX"),("pad",self.pad,"Dark Atmo")]:
                select(field,fixtures.flip(good,100))
                expect(q("auth")).not_to_be_checked()
                q("auth").check()
                q("review").click()
                expect(q("status")).to_contain_text(warning)
                select(field,good)
            self.assertFalse(posts)
            for h,phrase in [(self.base,TEXT.decode()),(self.warm,"Make a warm EP with an atmospheric pad.")]:
                select("host",h)
                q("brief").fill(phrase)
                approve()
                expect(q("ready")).to_contain_text("Audition required")
                expect(q("result").locator("img")).to_have_count(0)
                self.assertFalse(downloads)
                with page.expect_download() as ev:
                    q("download").click()
                self.assertEqual(ev.value.path().read_bytes(),self.out)
                self.assertEqual(ev.value.suggested_filename,"Dusk Glass EP.vstpreset")
                self.post(posts[-1],400)
                downloads.clear()
                expect(q("ready")).to_be_hidden()
                page.set_viewport_size({"width":390,"height":844})
                self.assertTrue(q("panel").evaluate("e=>e.scrollWidth<=e.clientWidth+1"))
            for change in [lambda:q("brief").fill(TEXT.decode()), lambda:select("host",self.base),
                           lambda:select("pad",self.pad),lambda:q("auth").uncheck(),lambda:q("reset").click()]:
                approve()
                with page.expect_response(lambda r:r.url.endswith(API) and r.request.post_data_buffer[:1]==b"X") as rev:
                    change()
                self.assertTrue(rev.value.ok)
                expect(q("ready")).to_be_hidden()
                self.assertFalse(web._PENDING)
            select("host",self.base)
            select("pad",self.pad)
            q("brief").fill(TEXT.decode())
            approve()
            page.route("**"+API,lambda r:r.fulfill(body=fixtures.flip(self.out,110),content_type="application/octet-stream"))
            q("download").click()
            expect(q("status")).to_contain_text("Review unavailable")
            page.unroute("**"+API)
            approve()
            held = []
            page.route("**"+API,lambda r:held.append(r) if r.request.post_data_buffer[:1]==b"D" else r.continue_())
            with page.expect_request("**"+API):
                q("download").click()
            page.click('.nav-btn[data-view="library"]')
            held[0].abort()
            page.click('.nav-btn[data-view="designer"]')
            expect(q("ready")).to_be_hidden()
            expect(q("review")).to_be_disabled()
            self.assertFalse(downloads)
            self.assertFalse(external)
            self.assertEqual(page.evaluate("window.calls"),0)
            count = len(posts)
            page.route("https://preview.invalid/**",lambda r:r.fulfill(body=Path("index.html").read_text(),
                content_type="text/html") if r.request.url.endswith("/") else
                r.fulfill(body=script,content_type="text/javascript") if r.request.url.endswith("designer_dusk.js") else r.abort())
            page.goto("https://preview.invalid/#designer")
            expect(q("panel")).to_be_hidden()
            self.assertEqual(len(posts),count)
            self.assertFalse(errors)
            browser.close()
