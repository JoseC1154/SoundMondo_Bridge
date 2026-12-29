# FILE: test_offline.py
"""Synthetic converter stand-ins only. No upstream fixtures or live catalog."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from hashlib import sha256
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from unittest.mock import patch

import bridge

FORGE = b"<body><script>window.test=1</script></body>"
MERGER = b"<body><script>  window.__libRefresh = refreshAll;</script></body>"


@unittest.skipUnless(os.name == "posix", "strict local file handling requires POSIX")
class Offline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.forge = self.root / "forge.html"
        self.merger = self.root / "merger.html"
        self.forge.write_bytes(FORGE)
        self.merger.write_bytes(MERGER)
        self.args = ["--offline", "--port", "0", "--cache-dir", str(self.root)]
        for name, value in (("FORGE_SHA", sha256(FORGE).hexdigest()),
                            ("MERGER_SHA", sha256(MERGER).hexdigest())):
            self.start_patch(patch.object(bridge, name, value))
        self.network = self.start_patch(patch.object(bridge, "get", side_effect=AssertionError))
        self.addCleanup(self.network.assert_not_called)
        bridge.startup_build.cache_clear()
        self.addCleanup(bridge.startup_build.cache_clear)

    def start_patch(self, obj):
        self.addCleanup(obj.stop)
        return obj.start()

    def reject(self, args):
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors), self.assertRaises(SystemExit) as failure:
            bridge.main(args)
        self.assertEqual(failure.exception.code, 2)
        self.assertNotIn(str(self.root), errors.getvalue())

    def test_no_fallback(self):
        self.reject(["--offline", "--port", "0"])
        for file, data in [(self.forge, FORGE), (self.merger, MERGER)]:
            file.unlink()
            self.reject(self.args)
            for bad in (b"", data+b"!", b"x"*(bridge.MAX+1)):
                file.write_bytes(bad)
                self.reject(self.args)
            file.write_bytes(data)
        self.reject(self.args + ["--forge-html", str(self.root/"missing")])

    def test_unsafe_paths(self):
        other = self.root / "alias"
        other.symlink_to(self.root, target_is_directory=True)
        self.reject(self.args[:-1]+[str(other)])
        self.reject(self.args[:-1]+[str(self.root/".."/self.root.name)])
        self.forge.unlink()
        self.forge.symlink_to(self.merger)
        with self.assertRaises((ValueError, OSError)):
            bridge.local_bytes(self.forge, bridge.MAX)
        self.forge.unlink()
        os.mkfifo(self.forge)
        self.reject(self.args)
        self.reject(self.args+["--forge-html", str(self.root)])

    def test_unsigned_manifest(self):
        path = self.root / "pair.json"
        doc = {"schema":"bridge-pair/1"}
        for name in ("index.html","bridge.py"):
            doc[name] = sha256((bridge.ROOT/name).read_bytes()).hexdigest()
        path.write_text(json.dumps(doc))
        self.assertRegex(bridge.package_pair(path), r"^unsigned-match-[a-f0-9]{12}$")
        for bad in [json.dumps(dict(doc, revision="f"*40, state="clean")),
                    json.dumps({**doc, "index.html":"0"*64}),
                    '{"schema":"bridge-pair/1",'+json.dumps(doc)[1:],
                    str(self.root), "{"*513, "null"]:
            path.write_text(bad)
            self.assertEqual(bridge.package_pair(path),"unverified")
        path.unlink()
        self.assertEqual(bridge.package_pair(path),"unverified")
        self.assertEqual(bridge.package_pair(None),"absent")

    def test_default_and_cache_only(self):
        with patch.object(bridge,"startup_revision",return_value=("a"*12,"dirty")), \
                patch.object(bridge,"get",return_value=FORGE) as upstream, \
                patch.object(bridge.LoopbackServer,"serve_forever",autospec=True) as serve, \
                contextlib.redirect_stdout(io.StringIO()):
            bridge.main(["--port","0"])
            server = serve.call_args.args[0]
            upstream.assert_called_once_with(bridge.FORGE)
            self.assertFalse(server.offline)
            self.assertEqual(server.build["state"],"dirty")
            self.assertEqual(bridge.capabilities(server)["merger"],"not-loaded")
            bridge.main(self.args[1:])
            server = serve.call_args.args[0]
            self.assertFalse(server.offline)
            self.assertEqual(bridge.capabilities(server)["merger"],"verified-cache")
            upstream.assert_called_once_with(bridge.FORGE)

    def test_explicit_paths(self):
        with patch.object(bridge.LoopbackServer,"serve_forever",autospec=True) as serve, \
                patch.dict(sys.modules, {"numpy":None}), contextlib.redirect_stdout(io.StringIO()):
            bridge.main(["--offline","--port","0","--forge-html",str(self.forge),
                         "--merger-html",str(self.merger),"--build-manifest",str(self.root/"bad")])
            caps = bridge.capabilities(serve.call_args.args[0])
            self.assertEqual(caps,dict(offline=True,forge="verified-file",merger="verified-file",
                                       package="unverified",numpy=False))

    @contextlib.contextmanager
    def launched(self):
        # Instrument a separate Python process so the browser and test client
        # can connect to loopback while the server cannot initiate connections.
        code = """
import sys
def guard(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.gethostbyaddr',
                 'socket.gethostbyname','subprocess.Popen','urllib.Request'):
        print('BLOCKED',event,file=sys.stderr,flush=True)
        raise AssertionError(event)
sys.addaudithook(guard)
import bridge
bridge.FORGE_SHA,bridge.MERGER_SHA=sys.argv[1:3]
bridge.main(sys.argv[3:])
"""
        with tempfile.TemporaryFile() as errors, subprocess.Popen(
                [sys.executable,"-B","-c",code,bridge.FORGE_SHA,bridge.MERGER_SHA,*self.args],
                cwd=bridge.ROOT, stdout=subprocess.PIPE, stderr=errors, text=True) as proc:
            try:
                url = proc.stdout.readline().strip()
                self.assertRegex(url, r"^Open http://127\.0\.0\.1:[1-9][0-9]*$")
                self.assertIn("revision unknown",proc.stdout.readline())
                label = proc.stdout.readline().strip()
                self.assertIn("Offline",label)
                self.assertNotIn(str(self.root),label)
                yield url[5:], label
            finally:
                proc.terminate()
                proc.wait(timeout=5)
                errors.seek(0)
                self.assertNotIn(b"BLOCKED",errors.read())

    def test_runtime(self):
        with self.launched() as (url,label):
            port = int(url.rsplit(":",1)[1])
            def get(route, code=200, hosts=()):
                with contextlib.closing(HTTPConnection("127.0.0.1",port,timeout=5)) as client:
                    client.putrequest("GET",route,skip_host=bool(hosts))
                    for host in hosts:
                        client.putheader("Host",host)
                    client.endheaders()
                    resp=client.getresponse()
                    self.assertEqual(resp.status,code)
                    if code!=403:
                        self.assertEqual(resp.getheader("Cache-Control"),"no-store")
                    if route.startswith("/forge"):
                        self.assertEqual(resp.getheader("Content-Security-Policy"),bridge.FORGE_CSP)
                    return resp.read()
            self.forge.unlink()
            self.merger.unlink()
            caps=json.loads(get("/api/capabilities"))
            self.assertEqual(caps,dict(offline=True,forge="verified-cache",merger="verified-cache",
                                       package="absent",numpy=bridge.numpy_ready()))
            get("/api/capabilities",403,["outside.invalid"])
            get("/api/capabilities",403,[f"localhost:{port}"]*2)
            self.assertEqual(json.loads(get("/api/build"))["state"],"unknown")
            self.assertIn(label.encode(),get("/"))
            self.assertNotIn(str(self.root).encode(),get("/api/capabilities"))
            self.assertIn(b"bridgeStorage",get("/forge"))
            self.assertIn(b"__libRefresh",get("/forge-merge"))
            for route in ("performance?sound=1","sysex?user=2&sound=3","sounds?user=1"):
                self.assertEqual(json.loads(get("/api/"+route,503))["error"],bridge.OFFLINE_CATALOG)

    @unittest.skipUnless(os.getenv("CHROMIUM_PATH"),"optional Chromium")
    def test_browser(self):
        from playwright.sync_api import sync_playwright,expect
        with self.launched() as (url,label), sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"])
            p=browser.new_page()
            bad=[]
            def intercept(route):
                if route.request.url.startswith(url+"/"):
                    route.continue_()
                else:
                    bad.append(route.request.url)
                    route.abort()
            p.route("**/*",intercept)
            p.on("pageerror",lambda e:bad.append(str(e)))
            p.goto(url)
            p.click('.nav-btn[data-view="bridge"]')
            p.fill("#user-id","12")
            with p.expect_response("**/api/sounds?*") as catalog:
                p.click("#find")
            self.assertEqual(catalog.value.status,503)
            expect(p.locator("#status")).to_contain_text("Offline mode")
            p.click('.settings-btn[data-view="settings"]')
            expect(p.locator("#runtime-details")).to_have_text(label)
            expect(p.locator("#build-details")).to_contain_text("revision unknown")
            self.assertEqual(p.locator('a[href^="https:"]').count(),0)
            p.click('.nav-btn[data-view="designer"]')
            p.click('#plan-form button')
            expect(p.locator("#plan-status")).to_contain_text("Server-validated plan")
            expect(p.locator("#plan-result")).to_contain_text("Proposed scenes")
            self.assertFalse(bad,bad)
            browser.close()
