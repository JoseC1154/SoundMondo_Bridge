# FILE: test_guided_sound.py
"""Synthetic, loopback-only coverage of the musical sketch and source handoff."""
import json
import os
import unittest
from http.client import HTTPConnection
from threading import Thread

import bridge
from synth_intelligence.guided_sound import guide

URL = "/api/sound-sketch"


def ask(brief, *answers):
    return guide(dict(brief=brief, answers=list(answers)))


class Sketch(unittest.TestCase):
    def test_explicit(self):
        for instrument, engine in [('keys', 'AWM2'), ('pad', 'AWM2'), ('EP', 'FM-X')]:
            for tone in ('warm', 'bright'):
                with self.subTest(instrument=instrument, tone=tone):
                    plan = ask(f"I’d like a {tone} {instrument}.")
                    self.assertFalse(plan["sound_created"])
                    part, = plan["parts"]
                    self.assertEqual(part["engine"], engine)
                    self.assertEqual(len(part["steps"]), 1)
                    self.assertNotIn('address', json.dumps(plan))

    def test_layer(self):
        lead, pad = ask("Warm electric piano with an atmospheric pad and longer release")["parts"]
        self.assertEqual((lead["part"], pad["part"]), (2, 1))
        self.assertEqual([s["goal"] for s in lead["steps"]], ["warm electric piano", "longer release"])
        self.assertTrue(pad["backing"])
        self.assertEqual(len(pad["steps"]), 1)

    def test_followup(self):
        text = "Something glassy with a soft attack, more space and an expressive controller"
        self.assertEqual(ask(text)["status"], "clarify")
        self.assertIn('shape', ask(text, "ep")["question"])
        steps = ask(text, "ep", "wheel")["parts"][0]["steps"]
        self.assertEqual([s["goal"] for s in steps],
                         ["bright electric piano", "softer attack", "vibrato", "reverb", "wheel_vibrato"])
        self.assertIn("shared return", steps[3]["check"])
        self.assertIn("receive switches", steps[-1]["check"])
        self.assertEqual(ask(text, "pad", "color")["parts"][0]["steps"][-1]["goal"], "super_knob_brightness")

    def test_conflicts(self):
        for text, choice in [('warm and bright EP', 'warm'), ('warm EP with soft attack and crisp attack', 'sharper'),
                             ('warm EP with long and short release', None), ('warm pad with gentle movement', 'width'),
                             ('warm piano with shorter release and longer release', 'longer')]:
            with self.subTest(text=text):
                if choice:
                    self.assertEqual(ask(text)["status"], "clarify")
                    self.assertEqual(ask(text, choice)["status"], "proposed")
                else:
                    self.assertEqual(ask(text)["status"], "unsupported")

    def test_rejections(self):
        for text in ["not bright EP", "warm EP with delay", "copy that song", "glassy organ",
                     "warm EP and", "bright EP + bass", "warm EP <script>", "bright EP and piano"]:
            self.assertEqual(ask(text)["status"], "unsupported")
        for params in [('bright EP','warm'), ('ep','piano'), ('glassy','ep','color'), (False,), ('x'*181,)]:
            with self.assertRaises(ValueError):
                ask(*params)


class Local(unittest.TestCase):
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

    def post(self, data, status=400, **headers):
        c = HTTPConnection("127.0.0.1", self.server.server_port, timeout=4)
        try:
            c.request("POST", URL, data, {"Origin":self.url, "Content-Type":"application/json", **headers})
            r = c.getresponse()
            self.assertEqual(r.status, status)
            if status == 200:
                self.assertEqual(r.getheader("Cache-Control"), "no-store")
            return r.read()
        finally:
            c.close()

    def test_api(self):
        good = b'{"brief":"glassy EP","answers":[]}'
        self.assertEqual(json.loads(self.post(good,200)), ask("glassy EP"))
        self.post(good,403,Host="bad.invalid")
        self.post(good,403,Origin="https://bad.invalid")
        self.post(good,415,**{"Content-Type":"text/plain"})
        for raw in [b'x'*1025, b'[]', b'{"brief":"EP","brief":"pad","answers":[]}',
                    b'{"brief":"EP","answers":[null]}', b'{"brief":"EP","answers":[],"source":"file"}']:
            self.post(raw)

    @unittest.skipUnless(os.getenv("CHROMIUM_PATH"), "Requires local Chromium")
    def test_designer(self):
        from playwright.sync_api import sync_playwright, expect
        import test_designer_velvet as velvet
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"])
            page = browser.new_page(viewport={"width":390, "height":844})
            posts, bad = [], []
            page.on("pageerror", lambda e:bad.append(str(e)))
            page.on("download", lambda e:bad.append("download"))

            def route(r):
                req = r.request
                if not req.url.startswith(self.url+"/"):
                    bad.append(req.url)
                    return r.abort()
                if req.method == "POST":
                    posts.append((req.url, req.post_data))
                r.continue_()

            page.route("**/*",route)
            page.route("**/designer_velvet.js",lambda r:r.fulfill(body=velvet.synthetic(),content_type="text/javascript"))
            page.goto(self.url)
            page.click('[data-view="designer"]')
            field = page.locator("#sources-brief")
            button = page.locator("#sketch-start")
            out = page.locator("#sketch-output")
            status = page.locator('#sketch-message')
            use = page.locator("#sources-use")
            field.fill("Glassy EP with a soft attack, longer release and gentle movement")
            self.assertFalse(posts)
            button.click()
            expect(status).to_contain_text("movement")
            out.get_by_text("A wider shimmer").click()
            expect(out).to_contain_text("FM-X")
            expect(out).to_contain_text("linger")
            expect(out).to_contain_text("Other Parts can share these effects")
            expect(use).to_be_disabled()
            self.assertTrue(out.evaluate("e=>e.scrollWidth<=e.clientWidth+1"))
            field.fill("warm and bright EP")
            expect(out).to_be_empty()
            button.click()
            out.get_by_text("Clear and glassy").click()
            out.get_by_role("button",name="Replace description",exact=False).click()
            expect(field).to_have_value("Brighter EP")
            expect(use).to_be_disabled()
            expect(out).to_be_empty()
            field.fill("like a song with a delay")
            button.click()
            expect(status).to_contain_text("whole request")
            expect(field).to_have_value("like a song with a delay")
            field.fill("warm EP with a dreamy pad")
            button.click()
            expect(out).to_contain_text("Suggested backing")
            page.locator("#sources-files").set_input_files(dict(name="private.vstpreset",
                mimeType="application/octet-stream",buffer=velvet.ORIGINAL))
            expect(out).to_be_empty()
            field.fill("Mellow EP with a big hall")
            expect(use).to_be_enabled()
            button.click()
            expect(out).to_contain_text("Part 1")
            use.click()
            expect(page.locator("#velvet-ack")).not_to_be_checked()
            expect(page.locator("#velvet-download")).to_be_disabled()
            page.locator("#sources-restart").click()
            expect(status).to_be_empty()
            field.fill("bright piano")
            with page.expect_request("**"+URL):
                button.click()
            field.fill("warm pad")
            expect(status).to_be_empty()
            button.click()
            expect(out).to_contain_text("warm pad")
            page.click('[data-view="home"]')
            expect(out).to_be_empty()
            self.assertTrue(posts)
            for url, data in posts:
                self.assertEqual(url,self.url+URL)
                self.assertEqual(set(json.loads(data)), {"brief","answers"})
                self.assertNotIn("private",data)
            self.assertFalse(bad)
            browser.close()
