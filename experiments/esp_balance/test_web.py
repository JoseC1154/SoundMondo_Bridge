# FILE: experiments/esp_balance/test_web.py
"""Synthetic Designer integration. No ESP or MIDI."""
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
from struct import pack
from threading import Thread
import unittest
from unittest.mock import patch

import bridge
from . import cli, study, test_study, web


def packet(raw, **kw):
    info=json.dumps(dict(source=study.digest(raw),**kw)).encode()
    return pack(">I",len(info))+info+raw


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),bridge.Handler)
        cls.server.merger=b""
        cls.url=f"http://127.0.0.1:{cls.server.server_port}"
        cls.worker=Thread(target=cls.server.serve_forever,daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join()

    def test_guards(self):
        for headers,code in [({"Origin":"null"},403),({"Host":"outside.invalid"},403),
                             ({"Content-Type":"application/json"},415),({"Content-Length":"999999"},400),
                             ({"Content-Encoding":"gzip"},400),({},400)]:
            conn=HTTPConnection("127.0.0.1",self.server.server_port,timeout=4)
            conn.request("POST","/api/esp-balance",bytes(120),{"Content-Type":"application/octet-stream",
                         "Origin":self.url,**headers})
            self.assertEqual(conn.getresponse().status,code)
            conn.close()
        with self.assertRaises(ValueError):
            web.process(packet(bytes(500),action="inspect",path="any"))
        with self.assertRaisesRegex(ValueError,"JSON"):
            web.process(pack(">I",13)+b'{"a":1,"a":2}'+bytes(500))

    @unittest.skipUnless(os.getenv("PAIR_FORGE_HTML"),"Requires local Playwright and pinned Forge")
    def test_browser(self):
        from playwright.sync_api import sync_playwright
        test_study.Libraries.setUpClass()
        libs=test_study.Libraries.libs
        raw=libs[2]
        intent=test_study.Libraries().intent(raw)
        def approved():
            r=web.process(packet(raw,action="review",intent=intent))
            return dict(ticket=r["ticket"],acknowledge=r["report"]["review_sha256"],
                        action="download",intent=intent)
        key=approved()
        with patch.object(web,"monotonic",return_value=float("inf")),self.assertRaises(ValueError):
            web.process(packet(raw,**key))
        key=approved()
        intent["groups"][0]["role"]="lead"
        with self.assertRaises(ValueError):
            web.process(packet(raw,**key))
        key=approved()
        web.process(packet(raw,**key))
        with self.assertRaises(ValueError):
            web.process(packet(raw,**key))

        self.server.forge=bridge.prepare_forge(Path(os.environ["PAIR_FORGE_HTML"]))
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
            page=browser.new_page()
            page.set_default_timeout(7000)
            posts,errors,downloads,external=[],[],[],[]
            page.on("download",lambda d:downloads.append(d))
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("request",lambda r:posts.append(r.url) if r.method=="POST" else None)
            page.add_init_script("window.calls=0;Object.defineProperty(navigator,'requestMIDIAccess',{value:()=>{window.calls++;throw Error()}})")
            def local_only(route):
                if route.request.url.startswith(self.url+"/"):
                    route.continue_()
                else:
                    external.append(route.request.url)
                    route.abort()
            page.route("**/*",local_only)
            page.goto(self.url)
            page.click('.nav-btn[data-view="designer"]')
            q=lambda name:page.locator("#esp-"+name)
            scope=page.locator("#plan-scope")
            self.assertTrue(q("panel").is_hidden())
            scope.select_option("modify")
            def select(data):
                q("source").set_input_files(dict(name="<i>demo.Y2L",mimeType="application/octet-stream",buffer=data))
            def click(action):
                q(action).click()
                page.wait_for_function("!document.querySelector('#esp-inspect').disabled")
            def load(data):
                select(data)
                q("consent").check()
                click("inspect")
            roles=page.locator("#esp-rows select")
            trims=page.locator("#esp-rows input")
            def prepare(data):
                load(data)
                self.assertIn("Choose",q("status").inner_text())
                roles.first.select_option("lead-keys")
                for i in range(1,roles.count()):
                    roles.nth(i).select_option("support-pad")
                    trims.nth(i).fill("4")
                click("review")
                self.assertIn("complete",q("status").inner_text())
                self.assertTrue(q("download").is_disabled())
                q("ack").check()
            select(raw)
            click("inspect")
            self.assertIn("Listen to this original",q("status").inner_text())
            self.assertFalse(posts)
            self.assertFalse(q("consent").is_checked())
            load(bytes(500))
            self.assertTrue(q("controls").is_hidden())
            blocked=bytearray(raw)
            blocked[study._index(raw)[1]+6701+5765+1524]=55
            load(bytes(blocked))
            self.assertTrue(q("controls").is_hidden())
            self.assertIn("Part Volume",q("findings").inner_text())
            for n,data in libs.items():
                page.set_viewport_size(dict(width=390 if n%2==0 else 1280,height=900))
                prepare(data)
                self.assertIn("Element Level",q("findings").inner_text())
                self.assertFalse(q("findings").locator("i").count())
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                self.assertFalse(downloads)
                with page.expect_download() as download:
                    click("download")
                expected=study.review(data,test_study.Libraries().intent(data))[1]
                self.assertEqual(download.value.path().read_bytes(),expected)
                downloads.clear()
                self.assertTrue(q("export").is_hidden())
            # Requests use the same original and reviewed draft as manual reductions.
            load(raw)
            q("method").select_option("request")
            roles.first.select_option("lead-keys")
            roles.last.select_option("support-pad")
            self.assertTrue(q("example").is_hidden())
            q("brief").fill("Lower part 2 by one volume step")
            q("confirm").check()
            click("review")
            self.assertIn("−1 raw step",q("result").inner_text())
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
            q("method").select_option("manual")
            self.assertTrue(q("export").is_hidden())
            self.assertEqual(trims.last.input_value(),"0")
            load(libs[8])
            q("method").select_option("request")
            self.assertTrue(trims.first.is_hidden())
            pads="Make the supporting pads a little quieter, keep the piano as it is."
            q("brief").fill(pads)
            for i in range(8):
                roles.nth(i).select_option("support-pad" if i else "lead-keys")
            before=len(posts)
            click("review")
            self.assertIn("Confirm",q("status").inner_text())
            self.assertEqual(before,len(posts))
            q("confirm").check()
            click("review")
            self.assertIn(pads,q("result").inner_text())
            self.assertTrue(q("download").is_disabled())
            q("ack").check()
            with page.expect_download() as d:
                click("download")
            self.assertEqual(d.value.path().read_bytes(),study.review(libs[8],test_study.Libraries().intent(libs[8]))[1])
            downloads.clear()
            # Synthetic control and dormant arp fields in a pinned Forge library.
            fixture=test_study.Libraries()
            four=bytearray(fixture.package(fixture.reference_rows,412))
            start=study._index(bytes(four))[1]
            third=start+6701+2*5765
            other=fixture.package(fixture.reference_rows,183,slot=3)
            four[third:third+5765]=other[third:third+5765]
            # Synthetic four-Part levels. Preserve all other fixture bytes.
            offsets=[start+6701+i*5765+130 for i in range(4)]
            for pos,value in zip(offsets,[65,89,81,89]):
                four[pos]=value
            four=bytes(four)
            bad=bytearray(four)
            bad[start+116]=1
            load(bytes(bad))
            self.assertTrue(q("controls").is_hidden())
            self.assertIn("Common variation sidechain word 1",q("findings").inner_text())
            load(four)
            for text in ("Common sidechain words","dormant","Ribbon","Variation","Insert B","release"):
                self.assertIn(text,q("findings").inner_text())
            self.assertEqual(q("rows").inner_text().count("reduction locked at 0"),2)
            for i in range(4):
                self.assertEqual(trims.nth(i).is_disabled(),i in (0,2))
                roles.nth(i).select_option("texture" if i%2 else "lead")
                if i%2:
                    trims.nth(i).fill("3")
            roles.first.select_option("texture")
            before=len(posts)
            click("review")
            self.assertIn("reference-only",q("status").inner_text())
            self.assertEqual(len(posts),before)
            self.assertTrue(q("export").is_hidden())
            forged=cli.roles(four,["texture:3","texture:3","lead:0","texture:3"])
            with self.assertRaisesRegex(ValueError,"unchanged reference"):
                web.process(packet(four,action="review",intent=forged))
            roles.first.select_option("lead")
            click("review")
            self.assertIn("complete",q("status").inner_text())
            q("ack").check()
            trims.last.fill("2")
            self.assertTrue(q("export").is_hidden())
            trims.last.fill("3")
            click("review")
            self.assertFalse(q("ack").is_checked())
            q("ack").check()
            with page.expect_request("**/api/esp-balance") as sent, page.expect_download() as download:
                click("download")
            expected=bytearray(four)
            for i in (1,3):
                expected[start+6701+5765*i+130]-=3
            self.assertEqual(download.value.path().read_bytes(),bytes(expected))
            with self.assertRaisesRegex(ValueError,"expired or used"):
                web.process(sent.value.post_data_buffer)
            downloads.clear()
            self.assertTrue(q("export").is_hidden())
            q("method").select_option("request")
            numbered="lower parts 2 and 4 by four volume steps"
            def reject(text,reason):
                before=len(posts)
                q("brief").fill(text)
                q("confirm").check()
                click("review")
                self.assertIn(reason,q("status").inner_text())
                self.assertEqual(before,len(posts))
                self.assertTrue(q("export").is_hidden())
            for bad in ("raise part 2 by 4 volume steps",numbered+" and boost bass",
                        numbered.replace("four","17"),numbered.replace("four","0"),
                        numbered+" "*160+"extra","<b>"+numbered+"</b>",numbered+" in dB"):
                reject(bad,"Use digits")
            reject(numbered.replace("4","2"),"once")
            reject(numbered.replace("4","5"),"once")
            reject("lower part 2 by 1 volume step","same reduction")
            reject("lower part 1 by 4 volume steps","reference-only")
            reject(pads,"support pad")
            self.assertIn("Review requested changes",q("next").inner_text())
            self.assertEqual(q("review").inner_text(),"Review requested changes")
            self.assertTrue(q("example").is_visible())
            roles.first.select_option("texture")
            self.assertTrue(q("example").is_hidden())  # shared with a locked Part
            for i in range(4):
                roles.nth(i).select_option("texture" if i%2==0 else "support-pad")
            self.assertIn("reference only",roles.first.get_attribute("aria-label"))
            reject("lower volume part two and four by four volume steps","Use digits")
            self.assertIn("Insert example",q("status").inner_text())
            before=len(posts)
            q("example").press("Enter")
            canonical="Lower parts 2 and 4 by four volume steps"
            self.assertEqual(q("brief").input_value(),canonical)
            self.assertTrue(q("brief").evaluate("e=>e===document.activeElement"))
            self.assertFalse(q("confirm").is_checked())
            self.assertTrue(q("export").is_hidden())
            self.assertFalse(downloads)
            click("review")
            self.assertEqual(before,len(posts))
            q("confirm").check()
            click("review")
            self.assertEqual(len(posts),before+1)
            for i,(old,new) in enumerate(zip([65,89,81,89],[65,85,81,85])):
                role="texture" if i%2==0 else "support-pad"
                self.assertIn(f"Part {i+1} · {role} · {old} → {new}",q("result").inner_text())
            self.assertTrue(q("download").is_disabled())
            q("ack").check()
            q("example").click()
            self.assertEqual(len(posts),before+1)
            self.assertTrue(q("export").is_hidden())
            self.assertFalse(q("ack").is_checked())
            self.assertFalse(q("confirm").is_checked())
            self.assertFalse(downloads)
            q("confirm").check()
            click("review")
            q("ack").check()
            with page.expect_download() as d:
                click("download")
            exact=bytearray(four)
            exact[offsets[1]]=exact[offsets[3]]=85
            self.assertEqual(d.value.path().read_bytes(),bytes(exact))
            downloads.clear()
            q("method").select_option("manual")
            self.assertTrue(q("example").is_hidden())
            self.assertIn("Review ESP balance",q("next").inner_text())
            q("method").select_option("request")
            for i in (1,3):
                roles.nth(i).select_option("support-pad")
            reject(pads,"lead keys")
            for i in (0,2):
                roles.nth(i).select_option("lead-keys")
            q("brief").fill(numbered)
            q("confirm").check()
            with page.expect_request("**/api/esp-balance") as review:
                click("review")
            self.assertNotIn(numbered.encode(),review.value.post_data_buffer)
            self.assertIn("Proposed Part Volume",q("result").inner_text())
            self.assertTrue(q("download").is_disabled())
            q("ack").check()
            q("brief").fill(numbered.replace("four","16"))
            self.assertTrue(q("export").is_hidden())
            self.assertFalse(q("confirm").is_checked())
            q("confirm").check()
            click("review")
            self.assertTrue(q("export").is_visible())
            roles.first.select_option("lead")
            self.assertTrue(q("export").is_hidden())
            q("brief").fill(numbered)
            q("confirm").check()
            click("review")
            self.assertFalse(q("ack").is_checked())
            q("ack").check()
            with page.expect_download() as d:
                click("download")
            expected=bytearray(four)
            for i in (1,3):
                expected[start+6701+5765*i+130]-=4
            self.assertEqual(d.value.path().read_bytes(),bytes(expected))
            downloads.clear()
            click("review")
            self.assertTrue(q("export").is_visible())
            page.click('.nav-btn[data-view="sound-match"]')
            page.click('.nav-btn[data-view="designer"]')
            self.assertTrue(q("controls").is_hidden())
            self.assertTrue(q("export").is_hidden())
            self.assertFalse(q("consent").is_checked())
            prepare(raw)
            trims.last.fill("6")
            self.assertTrue(q("export").is_hidden())
            def false_warning(route):
                data=route.fetch().json()
                data["report"]["warnings"][0]="<svg/onload=alert(1)>"
                route.fulfill(json=data)
            page.route("**/api/esp-balance",false_warning,times=1)
            click("review")
            self.assertIn("mismatch",q("status").inner_text())
            self.assertTrue(q("export").is_hidden())
            prepare(raw)
            def tamper(route):
                r=route.fetch()
                buf=bytearray(r.body())
                buf[-1]^=1
                route.fulfill(response=r,body=bytes(buf))
            api="**/api/esp-balance"
            page.route(api,tamper,times=1)
            click("download")
            self.assertIn("mismatch",q("status").inner_text())
            prepare(raw)
            def stale(route):
                r=route.fetch()
                select(libs[3])
                try:
                    route.fulfill(response=r)
                except Exception:
                    if q("export").is_visible():
                        raise
            page.route(api,stale,times=1)
            click("download")
            self.assertTrue(q("export").is_hidden())
            self.assertFalse(downloads)
            self.assertEqual(page.evaluate("window.calls"),0)
            self.assertEqual(set(posts),{self.url+"/api/esp-balance"})
            self.assertFalse(external,external)
            markup=page.request.get(self.url).text()
            script=page.request.get(self.url+"/esp_balance.js").text()
            page.route("https://preview.invalid/**",lambda r:
                       r.fulfill(content_type="text/html",body=markup) if r.request.url.endswith("/")
                       else r.fulfill(content_type="text/javascript",body=script)
                       if r.request.url.endswith("/esp_balance.js") else r.abort())
            prior=posts.copy()
            page.goto("https://preview.invalid/")
            scope.evaluate("e=>{e.value='modify';e.dispatchEvent(new Event('change'))}")
            self.assertTrue(q("panel").is_hidden())
            self.assertEqual(prior,posts)
            self.assertFalse(errors,errors)
            browser.close()
