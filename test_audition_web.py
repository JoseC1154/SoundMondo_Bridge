# FILE: test_audition_web.py
"""Synthetic loopback checks. CHROMIUM_PATH enables the optional UI test."""
from hashlib import sha256
from http.client import HTTPConnection
import json
from importlib.util import find_spec
import os
import struct
from threading import Thread
import unittest

from bridge import Handler, ThreadingHTTPServer


def wav(gain, frames=383998):
    import numpy as np
    samples = np.zeros((frames, 2), "<f4")
    samples[96000:144000] = gain * np.sin(2*np.pi*261.626*np.arange(48000)/48000)[:, None]
    data = samples.tobytes()
    return struct.pack("<4sI8sIHHIIHH4sII4sI", b"RIFF", len(data)+48, b"WAVEfmt ",
                       16, 3, 2, 48000, 384000, 8, 32, b"fact", 4, frames, b"data", len(data)) + data


class Web(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.http.forge = b"<html></html>"
        cls.base = "http://127.0.0.1:" + str(cls.http.server_port)
        Thread(target=cls.http.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()

    def test_guards(self):
        for body,origin,kind,status in [(bytes(64),"https://invalid.example","application/octet-stream",403),
                                        (bytes(64),self.base,"text/plain",400),
                                        (bytes(63),self.base,"application/octet-stream",400)]:
            c = HTTPConnection("127.0.0.1", self.http.server_port)
            c.request("POST","/api/audition",body,{"Origin":origin,"Content-Type":kind})
            self.assertEqual(c.getresponse().status,status)
            c.close()

    @unittest.skipUnless(find_spec("numpy"), "optional NumPy")
    def test_binding(self):
        from experiments.sound_match.web_audition import process
        sources = bytes(range(64))
        plan = json.loads(process(sources))
        prefix = sources + bytes.fromhex(plan["plan"]["job"] + plan["token"])
        files = [wav(g) for g in (.3, .301, .15)]
        sizes = struct.pack(">III", *map(len, files))
        request = prefix + bytes([1,1]) + sizes + b"".join(files)
        for offset in (0, 32, 64, 80, 112, 113, 114, 118, 122):
            changed = bytearray(request)
            changed[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                process(bytes(changed))
        with self.assertRaises(ValueError):
            process(request[:-1])

    @unittest.skipUnless(os.getenv("CHROMIUM_PATH"), "optional Chromium")
    def test_browser(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"])
            page = browser.new_page()
            page.set_default_timeout(10000)
            errors, posts = [], []
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("request",lambda r:posts.append(r.url) if r.method=="POST" else None)
            page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(self.base+"/") else r.abort())
            page.add_init_script("navigator.requestMIDIAccess=()=>{throw Error('MIDI forbidden')}")
            page.goto(self.base)
            page.click('.nav-btn[data-view="sound-match"]')
            def field(key):
                return page.locator("#ay-"+key)
            def upload(name,data):
                return dict(name=name,mimeType="application/octet-stream",buffer=data)
            def download(key):
                with page.expect_download() as pending:
                    field(key).click()
                return pending.value.path().read_bytes()
            for name in ("a","b"):
                field(name).set_input_files(upload(name+".Y2L",b"YAMAHA-YSFC"+name.encode()*100))
            field("prepare").click()
            field("guide").wait_for()
            self.assertEqual(sha256(download("midi")).hexdigest(),
                             "ad86f2fcd134df90bc572a642f0ee8911f787758341b61a949f5e15df8af8980")
            plan = json.loads(download("plan"))["plan"]
            paths = [p["file"] for p in plan["prints"]]
            self.assertEqual(paths,field("names").locator("code").all_text_contents())
            def compare(files,short=True):
                field("wavs").set_input_files(files)
                field("short").set_checked(short)
                field("attest").check()
                field("run").click()
                page.wait_for_function("!document.querySelector('#ay-run').disabled")
                return field("feedback").inner_text()
            files = [upload(name,wav(g)) for name,g in zip(paths,(.3,.301,.15))]
            self.assertIn("filenames",compare([*files[:2],upload("wrong.wav",wav(.15))]))
            self.assertIn("identical",compare([*files[:2],upload(paths[2],wav(.3))]))
            self.assertIn("measured twice",compare(files[::-1]))
            saved = download("save")
            receipt = json.loads(saved)
            self.assertEqual(receipt["plan"],plan)
            self.assertFalse(receipt["gain_authorized"] or receipt["fresh_capture_verified"])
            self.assertIn("-6.02060",field("summary").inner_text())
            field("prior").set_input_files(upload("old.json",saved+b" "))
            self.assertFalse(field("results").is_visible())
            self.assertIn("mismatch",compare(files))
            field("prior").set_input_files(upload("saved.json",saved))
            self.assertIn("matches",compare(files))
            self.assertIn("mismatch",compare([*files[:2],upload(paths[2],wav(.16))]))
            field("prepare").click()
            field("guide").wait_for()
            self.assertIn("filenames",compare(files))
            paths = field("names").locator("code").all_text_contents()
            standard = [upload(name,wav(g,384000)) for name,g in zip(paths,(.3,.301,.15))]
            self.assertIn("measured twice",compare(standard,False))
            # An 80 ms shift on all three files can pass relative manual checks.
            field("prepare").click()
            field("guide").wait_for()
            paths = field("names").locator("code").all_text_contents()
            def late(gain, repeat=False):
                raw = bytearray(wav(gain,384000))
                shift = 3840*8
                raw[56:] = bytes(shift)+raw[56:-shift]
                if repeat:
                    raw[56:60] = struct.pack("<f",1e-8)
                return bytes(raw)
            shifted = [upload(name,late(g,i==1)) for i,(name,g) in enumerate(zip(paths,(.25,.25,.15)))]
            self.assertIn("measured twice",compare(shifted,False))
            measured = json.loads(download("save"))
            self.assertEqual(measured["analysis"]["passes"]["A"]["onset_ms"],2080)
            self.assertEqual(measured["analysis"]["repeat_quality"],"no_shape_delta_detected")
            self.assertNotIn("Matched",field("summary").inner_text())
            self.assertIn("Measurement only",field("summary").inner_text())
            page.set_viewport_size({"width":390,"height":844})
            self.assertTrue(field("kit").evaluate("e=>e.scrollWidth <= e.clientWidth+1"))
            field("reset").click()
            self.assertFalse(field("results").is_visible())
            self.assertEqual(set(posts),{self.base+"/api/audition"})
            self.assertFalse(errors,errors)
            browser.close()
