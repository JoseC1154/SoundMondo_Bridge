# FILE: synth_intelligence/test_recipe_export.py
"""Loopback and optional Chromium checks using only synthetic bytes."""
from http.client import HTTPConnection
from base64 import b64encode
from hashlib import sha256
import json
from struct import pack
from threading import Thread
import unittest
from unittest.mock import patch

import bridge
from . import recipe_export as api
from .test_soft_attack import _assemble, fixture, mock_conversion

# Synthetic ancillary data in the actual six-section geometry. Only replace
# static section fingerprints in the synthetic positive tests.
def word(i):
    return pack(">I", i)


def chunk(tag, payload):
    return tag + word(len(payload)) + payload


HEADER = b"YAMAHA-YSFC" + bytes(5) + b"5.1.2" + bytes(11) + word(48) + bytes(12) + word(241) + bytes(8) + word(42)
GAP = bytes(241)
AUX = {tag:chunk(tag, word(count)+bytes(n-4)) for tag, n, count in
       ((b"ESYS",46,1), (b"EFVT",163,3), (b"DSYS",1094,1), (b"DFVT",22219,3))}


def synthetic_pins():
    return patch.multiple(api.attack_library, HEADER=sha256(HEADER).hexdigest(),
                          GAP=sha256(GAP).hexdigest(),
                          FIXED={tag:sha256(data).hexdigest() for tag, data in AUX.items()})


def record(attack):
    data = bytearray(api.RECORD)
    data[4:9] = b"Test1"
    data[6705:6710] = b"Layer"
    data[-1] = attack
    return bytes(data)


def library(data):
    entry = (word(len(data)) + word(12) + word(0x400000) + word(1) +
             bytes([2,0,1]) + word(0) + word(41) + b"256:Layer:Test1\0")
    parts = [chunk(b"EPFM", word(1)+b"Entr"+word(len(entry))+entry),
             AUX[b"ESYS"], AUX[b"EFVT"],
             chunk(b"DPFM", word(1)+b"Data"+word(len(data))+data),
             AUX[b"DSYS"], AUX[b"DFVT"]]
    catalog = b""
    payload = b""
    for section in parts:
        catalog += section[:4] + word(353+len(payload))
        payload += section
    return HEADER + catalog + GAP + payload


# Exercise the production iframe adapter. Carry the attack in the final
# byte of a structural placeholder, never a real instrument record.
STUB = """
<script>
function parseSoundmondo(){return {bulk:true}}
function exportAssessment(){return {ok:true}}
function buildY2LForItem(item){
  const out = Uint8Array.from(atob("SYNTHETIC"), c=>c.charCodeAt(0));
  out[RECORD_START+14968] = item.raw[ATTACK_INDEX];
  return out;
}
function firstDpfmBlob(data){return data.slice(RECORD_START,RECORD_START+14969)}
</script>
"""


class QuietHandler(bridge.Handler):
    def log_message(self, *args):
        pass


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = fixture()
        common = rows[bytes.fromhex("304000")]
        common[:5] = b"Test1"
        common[58] = 1
        cls.raw = _assemble(rows)
        common[58] = 0
        rows[bytes.fromhex("412000")][45] += 4
        cls.draft = _assemble(rows)
        index = next(i for i, x in enumerate(cls.raw) if x == 7 and cls.draft[i] == 11)
        cls.check = api.PREFIX + api.recipe.digest(cls.raw).encode() + cls.raw
        cls.design = cls.check + bytes([1, 0]) + record(7)
        cls.server = bridge.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        template = library(record(0))
        stub = STUB.replace("RECORD_START", str(template.index(record(0)))).replace("ATTACK_INDEX", str(index))
        cls.server.forge = (stub.replace("SYNTHETIC", b64encode(template).decode()) + bridge.INJECT).encode()
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def post(self, data, status, **extra):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            headers = {"Origin": self.base, "Content-Type": "application/octet-stream", **extra}
            conn.request("POST", "/api/attack-export", data, headers)
            res = conn.getresponse()
            self.assertEqual(res.status, status)
            if status == 200:
                self.assertEqual(res.getheader("Cache-Control"), "no-store")
            return res.read()
        finally:
            conn.close()

    def test_gate_and_bounds(self):
        self.post(self.check, 200)
        self.post(self.design, 400)  # Real gate rejects a placeholder.
        for data in (self.check[:-1], self.check+bytes(60000), b"x"+self.check[1:],
                     self.check[:-1]+bytes(1), self.check+bytes(2+api.RECORD)):
            self.post(data, 400)
        self.post(self.check, 415, **{"Content-Type": "application/json"})
        self.post(self.check, 400, **{"Content-Encoding": "gzip"})
        with patch.object(bridge.Handler, "bounded_body", side_effect=AssertionError):
            self.post(self.check, 403, Origin="https://elsewhere.invalid")
            self.post(self.check, 403, Host="elsewhere.invalid")

    @patch.object(api.recipe, "candidate", mock_conversion)
    def test_verification_bound_to_both_records_and_draft(self):
        self.assertEqual(self.post(self.design, 200), self.draft)
        data = record(11)
        request = self.design + self.draft + data
        lib = library(data)
        self.post(request, 400)
        self.post(request+lib, 400)  # Unmodified production pins reject synthetic metadata.
        with synthetic_pins():
            self.post(self.design + self.draft + record(7) + library(record(7)), 400)
            self.post(self.design + self.raw + data + lib, 400)
            bad = bytes([1])+data[1:]
            self.post(self.design + self.draft + bad + library(bad), 400)
            self.post(request+library(record(9)), 400)
            receipt = json.loads(self.post(request+lib, 200))
            self.assertEqual(receipt["library"], sha256(lib).hexdigest())

    def test_section_geometry_and_index(self):
        data = record(11)
        lib = library(data)
        offset = lib.index(data)
        with synthetic_pins():
            for i in (0, 32, 48, 60, 64, 68, 88, 92, 112, 353, 357, 361, 365, 369,
                      373, 377, 381, 385, 389, 396, 400, offset-20, offset-16,
                      offset-12, offset-8, offset-4, offset, -1):
                wrong = bytearray(lib)
                wrong[i] ^= 1
                with self.subTest(offset=i), self.assertRaises(ValueError):
                    api.attack_library.validate(bytes(wrong), data)
            for wrong in (lib[:-1], lib+b"x", lib[:92]+word(0xffffffff)+lib[96:],
                          lib[:88]+lib[64:72]+lib[96:]):
                with self.assertRaises(ValueError):
                    api.attack_library.validate(wrong, data)


if __name__ == "__main__" and __package__:
    # Explicit smoke test: python3 -m synth_intelligence.test_recipe_export
    from playwright.sync_api import sync_playwright
    from pathlib import Path
    import os

    def pinned_geometry(page, path):
        """Optional local pinned writer, synthetic payloads, unmodified validation."""
        page.route("**/*", lambda route: route.abort())
        page.set_content(bridge.prepare_forge(Path(path)).decode())
        for size in (1, 13, 20):
            lib, data = page.evaluate("""n => {
              const perf = "A".repeat(n), part = "B".repeat(n);
              const record = new Uint8Array(14969);
              record.set(new TextEncoder().encode(perf),4);
              record.set(new TextEncoder().encode(part),6705);
              record[6695] = 1;
              const container = rebuildContiguousPerfYsfc(
                b64u8(VERIFIED_AWM2_INIT_Y2L_B64),record,perf,part,1,[1]);
              const out = ysfcReplaceDpfmBlob(finalizePerformanceArtifact(container,perf,part),record);
              return [Array.from(out),Array.from(firstDpfmBlob(out))];
            }""", size)
            assert api.attack_library.validate(bytes(lib), bytes(data)) == sha256(bytes(lib)).hexdigest()
            lib[-1] ^= 1
            with unittest.TestCase().assertRaises(ValueError):
                api.attack_library.validate(bytes(lib), bytes(data))
        print("Pinned container writer passed three synthetic layouts and ancillary corruption checks")

    def smoke(page):
        errors, posts, dialogs = [], [], []
        page.set_default_timeout(5000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: posts.append(req.url) if req.method == "POST" else None)
        page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(ExportTests.base+"/") else r.abort())
        page.goto(ExportTests.base)
        page.click('.nav-btn[data-view="designer"]')
        page.select_option("#plan-scope", "part")
        page.fill("#plan-brief", "soften the keyboard attack")
        button = page.locator("#attack-create")
        files = page.locator("#attack-files")
        def select(raw):
            page.set_input_files("#attack-source", {"name":"input.syx", "mimeType":"application/octet-stream", "buffer":raw})
        select(ExportTests.raw+b"x")
        assert button.is_disabled()
        select(ExportTests.raw)
        def confirm(dialog):
            dialogs.append(dialog.message)
            if len(dialogs) == 1:
                dialog.dismiss()
            else:
                dialog.accept()
        page.on("dialog", confirm)
        button.click()
        page.wait_for_selector("#attack-status:text('Cancelled')")
        assert "Portamento OFF" in dialogs[0] and files.is_hidden() and len(posts) == 1
        button.click()
        page.wait_for_selector("#attack-status:text('unavailable')")
        assert files.is_hidden()  # Actual candidate check, synthetic converter.
        with patch.object(api.recipe, "candidate", mock_conversion), synthetic_pins():
            page.evaluate("""() => window.addEventListener('message', e => {
              if(e.data?.type !== 'attack-library-result') return;
              const lib = new Uint8Array(e.data.library), rec = new Uint8Array(e.data.bytes);
              const at = new DataView(lib.buffer).getUint32(92) + 20;
              switch(window.corrupt){
                case 'header': e.data.library = new Uint8Array([...lib.slice(0,11),...rec]).buffer; break;
                case 'metadata': lib[lib.length-1] ^= 1; break;
                case 'index': lib[380] ^= 1; break;
                case 'substitute': lib[at] ^= 1; break;
                case 'swap-append': lib[at] ^= 1; // fall through
                case 'duplicate': e.data.library = new Uint8Array([...lib,...rec]).buffer; break;
              }
            })""")
            for case in ("header","metadata","index","substitute","duplicate","swap-append"):
                page.evaluate("v=>window.corrupt=v",case)
                select(ExportTests.raw)
                before = len(posts)
                button.click()
                page.wait_for_selector("#attack-status:text('unavailable')")
                expected = 2 if case in ("header","duplicate","swap-append") else 3
                assert files.is_hidden() and len(posts) == before+expected, case
            page.evaluate("window.corrupt=null")
            def mismatch(route):
                if len(route.request.post_data_buffer) > api.VERIFY:
                    receipt = route.fetch().json()
                    receipt[field] = "0"*64
                    route.fulfill(json=receipt)
                else:
                    route.continue_()
            page.route("**/api/attack-export", mismatch)
            for field in ("record", "library"):
                select(ExportTests.raw)
                button.click()
                page.wait_for_selector("#attack-status:text('unavailable')")
                assert files.is_hidden()
            page.unroute("**/api/attack-export")
            button.click()
            files.wait_for()
            for key in ("syx", "y2l"):
                with page.expect_download() as event:
                    page.click("#attack-"+key)
                data = Path(event.value.path()).read_bytes()
                if key == "syx":
                    assert data == ExportTests.draft
                else:
                    assert data == library(record(11))
            page.set_viewport_size({"width":390, "height":850})
            assert page.locator("#attack-panel").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
            select(bytes(api.SOURCE))
            assert files.is_hidden()
            select(ExportTests.raw)
            held = []
            def delay(route):
                if len(route.request.post_data_buffer) > api.VERIFY:
                    held.append((route, route.fetch()))
                else:
                    route.continue_()
            page.route("**/api/attack-export", delay)
            button.click()
            page.wait_for_selector("#attack-status:text('fresh library')")
            for _ in range(50):
                if held:
                    break
                page.wait_for_timeout(50)
            assert held
            page.fill("#plan-brief", "different request")
            held[0][0].fulfill(response=held[0][1])
            page.wait_for_timeout(100)
            assert files.is_hidden() and button.is_disabled()
            page.select_option("#plan-scope", "modify")
            assert page.locator("#attack-panel").is_hidden()
        assert not errors, errors
        assert posts and set(posts) == {ExportTests.base+"/api/attack-export"}
        print("Synthetic Designer export Chromium smoke passed")

    ExportTests.setUpClass()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
            if os.environ.get("ATTACK_FORGE_HTML"):
                pinned_geometry(browser.new_page(), os.environ["ATTACK_FORGE_HTML"])
            smoke(browser.new_page())
            browser.close()
    finally:
        ExportTests.tearDownClass()
