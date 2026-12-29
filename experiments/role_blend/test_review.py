# FILE: experiments/role_blend/test_review.py
"""Loopback-only AH integration tests. Synthetic inputs only."""
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import os
from struct import pack
from threading import Thread
import unittest

import bridge
from .test_blend import layers, _assemble


class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1",0),bridge.Handler)
        cls.origin = f"http://127.0.0.1:{cls.server.server_port}"
        cls.worker = Thread(target=cls.server.serve_forever,daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join()

    def test_request_guards(self):
        for headers,body,code in [
            ({"Host":"outside.invalid"},b"",403), ({"Origin":"null"},b"",403),
            ({"Content-Type":"application/json"},b"{}",415),
            ({"Content-Length":"999999"},b"",400), ({"Content-Encoding":"gzip"},b"",400),
            ({},bytes(25),400), ({},pack(">6I",1,13473,0,23242,0,23242)+b"a",400),
            ({},pack(">6I",13,13473,0,23242,0,23242)+b'{"x":1,"x":2}'+bytes(59957),400)
        ]:
            with self.subTest(code=code,headers=headers):
                conn=HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
                conn.request("POST","/api/layer-balance",body,{"Origin":self.origin,
                    "Content-Type":"application/octet-stream",**headers})
                resp=conn.getresponse()
                self.assertEqual(resp.status,code)
                if code==400:
                    self.assertEqual(resp.getheader("Cache-Control"),"no-store")
                    self.assertIn("error",json.loads(resp.read()))
                conn.close()

    @unittest.skipUnless(os.getenv("PAIR_FORGE_HTML"), "Requires pinned Forge and Chromium")
    def test_designer(self):
        from pathlib import Path
        from playwright.sync_api import sync_playwright
        self.server.forge=bridge.prepare_forge(Path(os.environ["PAIR_FORGE_HTML"]))
        self.server.merger=b""
        with sync_playwright() as runtime:
            browser=runtime.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
            page=browser.new_page()
            page.set_default_timeout(8000)
            posts,errors,downloads=[],[],[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("download",lambda d:downloads.append(d))
            page.on("request",lambda r:posts.append(r.url) if r.method=="POST" else None)
            page.add_init_script("window.calls=0;Object.defineProperty(navigator,'requestMIDIAccess',{value:()=>{window.calls++;throw Error()}})")
            page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(self.origin+"/") else r.abort())
            page.goto(self.origin)
            page.click('.nav-btn[data-view="designer"]')
            q=page.locator
            scope=q("#plan-scope")
            panel=q("#balance-panel")
            self.assertFalse(panel.is_visible())
            scope.select_option("modify")
            self.assertTrue(panel.is_visible())
            status=q("#balance-status")
            result=q("#balance-result")
            roles=q("#balance-rows select")
            trims=q("#balance-rows input")
            def file(data,field="original"):
                q("#balance-"+field).set_input_files(dict(name="test.syx",mimeType="application/octet-stream",buffer=data))
            def load():
                q("#balance-consent").check()
                q("#balance-load").click()
                page.wait_for_function("!document.querySelector('#balance-load').disabled")
            def prepare():
                load()
                self.assertIn("levels read",status.inner_text())
                roles.first.select_option("lead-keys")
                for i in range(1,roles.count()):
                    roles.nth(i).select_option("support-pad")
                    trims.nth(i).fill("8")
            def review():
                q("#balance-review").click()
                page.wait_for_function("!document.querySelector('#balance-review').disabled")
            from hashlib import sha256
            def download(kind):
                self.assertFalse(downloads)
                q("#balance-"+kind).click()
                page.wait_for_function("document.querySelector('#balance-export-status').textContent.includes('Download requested') || document.querySelector('#balance-export').hidden")
                self.assertFalse(q("#balance-export").is_hidden(),status.inner_text())
                page.wait_for_timeout(100)
                self.assertEqual(len(downloads),1)
                d=downloads.pop()
                self.assertTrue(d.suggested_filename.startswith("Layer balance draft "))
                raw=d.path().read_bytes()
                self.assertIn(sha256(raw).hexdigest(),q("#balance-export-status").inner_text())
                return raw
            file(bytes(8682))
            load()
            self.assertIn("2–8 Part",status.inner_text())
            file(bytes(13473))
            load()
            self.assertIn("unavailable",status.inner_text())
            for n in range(2,9):
                with self.subTest(parts=n):
                    page.set_viewport_size(dict(width=390 if n%2==0 else 1280,height=900))
                    file(_assemble(layers(n)))
                    self.assertFalse(result.inner_text())
                    prepare()
                    self.assertEqual(roles.count(),n)
                    review()
                    self.assertIn("complete",status.inner_text())
                    self.assertIn("Proposed 70",result.inner_text())
                    self.assertIn(str(261+138*(n-1))+" native",result.inner_text())
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                    expected=layers(n)
                    for i in range(1,n):
                        expected[bytes((49,i,0))][36]=70
                    self.assertEqual(download("syx"),_assemble(expected))
                    lib=download("y2l")
                    self.assertEqual(lib[:11],b"YAMAHA-YSFC")
                    ep=int.from_bytes(lib[68:72],"big")
                    self.assertEqual(lib[ep+36:ep+39],bytes((0,0,(1<<n)-1)))
                    dp=int.from_bytes(lib[92:96],"big")
                    size=int.from_bytes(lib[dp+16:dp+20],"big")
                    report=json.loads(result.locator("pre").text_content())
                    self.assertEqual(sha256(lib[dp+20:dp+20+size]).hexdigest(),report["forge_sha256"][1])
            file(_assemble(layers(2)))
            previous=layers(2)
            previous[bytes.fromhex("310100")][36]=70
            file(_assemble(previous),"current")
            prepare()
            review()
            self.assertIn("Original 78 → Current 70 → Proposed 62",result.inner_text())
            previous[bytes.fromhex("310100")][36]=62
            self.assertEqual(download("syx"),_assemble(previous))
            trims.last.fill("9")
            self.assertTrue(q("#balance-export").is_hidden())
            self.assertFalse(result.inner_text())
            review()
            self.assertIn("within 16",status.inner_text())
            trims.last.fill("8")
            roles.last.select_option("")
            review()
            self.assertIn("Choose a musical role",status.inner_text())
            roles.last.select_option("support-pad")
            def tamper(route):
                report=route.fetch().json()
                report["legacy_delta"][0]["offset"]+=1
                route.fulfill(json=report)
            page.route("**/api/layer-balance",tamper,times=1)
            review()
            self.assertIn("does not match",status.inner_text())
            self.assertFalse(result.inner_text())
            def stale(route):
                response=route.fetch()
                file(_assemble(layers(3)))
                try:
                    route.fulfill(response=response)
                except Exception:
                    if not q("#balance-controls").is_hidden():
                        raise
            page.route("**/api/layer-balance",stale,times=1)
            review()
            self.assertTrue(q("#balance-controls").is_hidden())
            self.assertFalse(result.inner_text())
            q("#balance-current").set_input_files([])
            low=layers(2)
            low[bytes.fromhex("310100")][36]=17
            file(_assemble(low))
            prepare()
            trims.last.fill("16")
            review()
            self.assertIn("LOW RAW VOLUME: Part 2 (support-pad) 17 → 1",result.inner_text())
            endpoint="**/api/layer-balance-export"
            def invalid_receipt(route):
                payload=route.fetch().json()
                payload["review"]["balance"][1]["proposed"]=99
                route.fulfill(json=payload)
            page.route(endpoint,invalid_receipt,times=1)
            def blocked():
                q("#balance-y2l").click()
                q("#balance-export").wait_for(state="hidden")
                self.assertFalse(downloads)
                self.assertIn("blocked",status.inner_text())
            blocked()
            page.evaluate("""() => window.addEventListener('message',e=>{
              if(e.data?.type!=='attack-library-result') return;
              const lib=new Uint8Array(e.data.library), pos=new DataView(lib.buffer).getUint32(92)+20;
              switch(window.damage) {
                case 'record': new Uint8Array(e.data.bytes)[1]^=1; break;
                case 'mask': lib[new DataView(lib.buffer).getUint32(68)+38]^=1; break;
                case 'metadata': lib[lib.length-1]^=1; break;
                case 'substitute': lib[pos]^=1; break;
                case 'append': e.data.library=new Uint8Array([...lib,0]).buffer; break;
                case 'missing': e.data.library=null; break;
              }
            })""")
            for case in ("record","mask","metadata","substitute","append","missing"):
                page.evaluate("v=>window.damage=v",case)
                review()
                blocked()
            page.evaluate("window.damage=null")
            review()
            trims.last.evaluate("t=>t.value='15'")
            blocked()
            review()
            def revoke(route):
                payload=route.fetch()
                q("#balance-consent").uncheck()
                try:
                    route.fulfill(response=payload)
                except Exception:
                    if not q("#balance-export").is_hidden():
                        raise
            page.route(endpoint,revoke,times=1)
            q("#balance-syx").click()
            q("#balance-export").wait_for(state="hidden")
            self.assertFalse(downloads)
            scope.select_option("part")
            self.assertTrue(panel.is_hidden())
            self.assertFalse(result.inner_text())
            self.assertTrue(q("#attack-panel").is_visible())
            self.assertEqual(page.evaluate("window.calls"),0)
            self.assertFalse(downloads)
            self.assertFalse(errors,errors)
            self.assertEqual(set(posts),{self.origin+"/api/"+s for s in ("designer-inspect","designer-draft","layer-balance","layer-balance-export")})
            markup=page.request.get(self.origin).text()
            script=page.request.get(self.origin+"/layer_balance.js").text()
            page.route("https://preview.invalid/**", lambda r:
                       r.fulfill(content_type="text/html",body=markup) if r.request.url.endswith("/")
                       else r.fulfill(content_type="text/javascript",body=script)
                       if r.request.url.endswith("/layer_balance.js") else r.abort())
            previous_posts=posts.copy()
            page.goto("https://preview.invalid/")
            page.evaluate("document.querySelector('#plan-scope').value='modify';document.querySelector('#plan-scope').dispatchEvent(new Event('change'))")
            self.assertTrue(panel.is_hidden())
            self.assertEqual(posts,previous_posts)
            self.assertFalse(errors,errors)
            browser.close()
