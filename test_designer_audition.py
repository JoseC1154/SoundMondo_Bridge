# FILE: test_designer_audition.py
"""Synthetic Velvet Relay to supervised Sound Match tests."""
from hashlib import sha256
import json
import os
import struct
import subprocess
from pathlib import Path
import unittest

from test_audition_web import wav
from test_designer_velvet import ORIGINAL, EXPECTED, TEXT, synthetic
import test_offline


def digest(data):
    return sha256(data).hexdigest()


class Handoff(unittest.TestCase):
    def test_render_limits(self):
        from experiments.sound_match.web_audition import process
        hashes = bytes.fromhex(digest(ORIGINAL)+digest(EXPECTED))
        plan = json.loads(process(hashes))
        header = hashes+bytes.fromhex(plan["plan"]["job"]+plan["token"])
        def render(b,short=False):
            n = 383998 if short else 384000
            files = [wav(.25,n),wav(.251,n),b]
            return json.loads(process(header+bytes([int(short),2])+struct.pack(">III",*map(len,files))+b"".join(files)))
        full = wav(.15,384000)
        for bad in [wav(1,384000), wav(.25,384000), wav(.15), full[:24]+struct.pack("<I",44100)+full[28:],
                    full[:56]+bytes(8*1440)+full[56:-8*1440],
                    full[:56+8*142000]+bytes(8*(384000-142000))]:
            with self.assertRaises(ValueError):
                render(bad)
        for short,b in [(False,full),(True,wav(.15))]:
            r = json.loads(render(b,short)["receipt"])
            self.assertEqual(r["comparison"]["frames"],383998 if short else 384000)
            if short:
                self.assertEqual(r["comparison"]["verdict"],"needs-review")
            self.assertFalse(r["comparison"]["musical_match_verified"])
            self.assertFalse(r["source_loaded_verified"] or r["event_timing_verified"] or r["gain_authorized"])

    def test_receipt_schema(self):
        """Exercise the production validator directly with genuine synthetic server replies."""
        from experiments.sound_match.web_audition import process
        hashes = bytes.fromhex(digest(ORIGINAL)+digest(EXPECTED))
        session = json.loads(process(hashes))
        header = hashes+bytes.fromhex(session["plan"]["job"]+session["token"])
        cases = []
        for short in (0, 1):
            for designer in (False, True):
                n = 383998 if short else 384000
                files = [wav(g,n) for g in (.25,.251,.15)]
                body = header+bytes([short,1+designer])+struct.pack(">III",*map(len,files))+b"".join(files)
                cases.append([json.loads(process(body)),session,designer,short,list(map(digest,files))])
        # Test-only lexical access, with no browser globals or production hook.
        subprocess.run(["node","-e",r"""
const fs = require('node:fs'), crypto = require('node:crypto'), assert = require('node:assert/strict');
const script = fs.readFileSync('audition.js','utf8').split('  let pair,')[0];
const validate = Function('window','isLocal',script+'return validateResult;})(); return prepareVelvetAudition;')(
  {crypto:crypto.webcrypto},true);
for (const [reply,...args] of JSON.parse(fs.readFileSync(0,'utf8'))) {
  validate(reply,...args);
  const original = {...reply,receipt:JSON.parse(reply.receipt)};
  function probe(change,good=false) {
    const sample = structuredClone(original);
    change(sample,sample.receipt.analysis);
    if (sample.receipt === undefined) return assert.throws(()=>validate(sample,...args));
    sample.receipt = JSON.stringify(sample.receipt).replaceAll('"overflow"','1e309');
    sample.sha256 = crypto.createHash('sha256').update(sample.receipt).digest('hex');
    if (good) validate(sample,...args);
    else assert.throws(()=>validate(sample,...args),String(change));
  }
  function walk(obj,path=[]) {
    const at = root => path.reduce((v,k)=>v[k],root);
    if (!Array.isArray(obj)) probe(x=>at(x).extra=true);
    for (const [k,v] of Object.entries(obj)) {
      if (!path.length && k==='sha256') continue; // recomputed per mutation
      if (!Array.isArray(obj)) probe(x=>delete at(x)[k]);
      for (const bad of [true,'42',null,{authenticated:true},[1],NaN,'overflow',-1e12,1e12]) {
        if ((bad===null || Number.isNaN(bad)) && (v===null || k==='preroll_dbfs')) continue;
        if (bad===v) continue;
        probe(x=>at(x)[k]=bad);
      }
      if (v && typeof v==='object') walk(v,[...path,k]);
    }
  }
  walk(original);
  for (const key of ['B_minus_A','A2_minus_A']) {
    for (const field of ['sustain_db','peak_db','absolute_post_onset_level_db','onset_ms'])
      probe((x,a)=>a[key][field]+=field==='onset_ms'?10:.001);
    for (const field of Object.keys(original.receipt.analysis[key].normalized))
      for (const invalid of [-.001,1.001]) probe((x,a)=>a[key].normalized[field]=invalid);
    for (const offset of [20,30]) probe((x,a)=>{
      a[key].onset_ms = offset;
      a.passes[key.split('_')[0]].onset_ms = a.passes.A.onset_ms+offset;
    },offset===20);
  }
  for (const drift of [-.500001,-.5,.5,.500001]) probe((x,a)=>{
    a.passes.A2.sustain_dbfs = a.passes.A.sustain_dbfs+drift;
    a.A2_minus_A.sustain_db = drift;
  },Math.abs(drift)<=.5);
  probe((x,a)=>a.B_minus_A.peak_db+=1e-9,true);
  probe((x,a)=>a.passes.A.centroid_hz=24001);
  probe((x,a)=>a.passes.A.headroom_db+=.1);
  probe((x,a)=>a.passes.B.pcm_sha256=a.passes.A.pcm_sha256);
  probe((x,a)=>a.passes.B.flags=['near_full_scale']);
  probe((x,a)=>a.passes.A.attack90_ms=11);
  probe((x,a)=>a.passes.B.preroll_dbfs=a.passes.B.sustain_dbfs-29);
  probe((x,a)=>a.repeat_quality='no_shape_delta_detected',false);
  if (reply.precision) {
    probe(x=>x.precision.samples_beyond_one_step=0);
    probe(x=>x.precision.baseline_rms*=.99);
    probe(x=>x.precision.residual_to_baseline_rms*=1.01);
    probe((x,a)=>a.passes.A2.onset_1pct_ms=2020.01);
    probe(x=>{
      x.precision.classification='precision-scale numerical difference';
      if (x.receipt.comparison) x.receipt.comparison.repeat_precision=x.precision.classification;
    });
  }
  if (original.receipt.comparison) probe(x=>x.receipt.comparison.verdict='matched');
}
"""],input=json.dumps(cases),text=True,check=True,cwd=Path(__file__).parent)

    @unittest.skipUnless(os.getenv("CHROMIUM_PATH"),"Requires local Chromium")
    def test_browser(self):
        from playwright.sync_api import sync_playwright, expect
        server = test_offline.Offline("test_runtime")
        server.setUp()
        self.addCleanup(server.doCleanups)
        with server.launched() as (url,_), sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"])
            page = browser.new_page()
            page.set_default_timeout(15000)
            errors, downloads, posts = [], [], []
            page.on("pageerror",lambda e: errors.append(str(e)))
            page.on("download",lambda d:downloads.append(d))
            page.add_init_script("navigator.requestMIDIAccess=()=>{throw Error('no MIDI')}")
            def route(r):
                if not r.request.url.startswith(url+'/'):
                    errors.append(r.request.url)
                    return r.abort()
                if r.request.method == "POST":
                    posts.append((r.request.url,len(r.request.post_data_buffer)))
                if r.request.url.endswith("designer_velvet.js"):
                    return r.fulfill(body=synthetic(),content_type="text/javascript")
                r.continue_()
            page.route("**/*",route)
            page.goto(url)
            def f(key):
                return page.locator('#'+key)
            def upload(name,data):
                return dict(name=name,mimeType='application/octet-stream',buffer=data)
            def download(key):
                with page.expect_download() as event:
                    f(key).click()
                return event.value.path().read_bytes()
            page.click('.nav-btn[data-view="designer"]')
            page.select_option("#plan-scope","part")
            f("velvet-source").set_input_files(upload('a.vstpreset',ORIGINAL))
            f("velvet-brief").fill(TEXT)
            f("velvet-auth").check()
            f("velvet-review").click()
            expect(f("velvet-ready")).to_be_visible()
            expect(f("velvet-audition")).to_be_disabled()
            f("velvet-ack").check()
            f("velvet-brief").fill("other")
            expect(f("velvet-audition")).to_be_disabled()
            self.assertFalse(downloads or posts)
            f("velvet-brief").fill(TEXT)
            f("velvet-review").click()
            f("velvet-ack").check()
            self.assertEqual(download("velvet-audition"),EXPECTED)
            expect(f("ay-guide")).to_be_visible()
            self.assertEqual(posts,[(url+'/api/audition',64)])
            expect(f("ay-identities")).to_contain_text(digest(EXPECTED))
            self.assertEqual(digest(download("ay-midi")),"ad86f2fcd134df90bc572a642f0ee8911f787758341b61a949f5e15df8af8980")
            plan = json.loads(download("ay-plan"))["plan"]
            self.assertEqual([p["source_sha256"] for p in plan["prints"]],list(map(digest,[ORIGINAL,ORIGINAL,EXPECTED])))
            names = [p["file"] for p in plan["prints"]]
            files = [upload(name,wav(g,384000)) for name,g in zip(names,[.25,.25,.15])]
            # Distinct repeat with identical normalized shape and <0.5 dB drift.
            data = bytearray(files[0]["buffer"])
            data[56:60] = struct.pack("<f", 1e-8)  # tiny nonzero pre-roll, no effect on post-onset shape
            files[1] = upload(names[1],bytes(data))
            def run(items):
                f("ay-wavs").set_input_files(items)
                f("ay-attest").check()
                f("ay-run").click()
                expect(f("ay-run")).to_be_enabled(timeout=30000)
            # Attack each declaration before a first successful receipt can pin the digest.
            # Reuse the genuine local response for the same three WAVs.
            cached = []
            def intercept(route):
                if not cached:
                    cached.append(route.fetch(timeout=60000).json())
                reply = cached[0].copy()
                record = json.loads(reply["receipt"])
                section = record
                for name in key.split(".") if key else []:
                    section = section[name]
                section[field] = value
                reply["receipt"] = json.dumps(record,sort_keys=True,separators=(",",":"))
                reply["sha256"] = digest(reply["receipt"].encode())
                route.fulfill(json=reply)
            page.route("**/api/audition",intercept)
            for key,field,value in [
                ("analysis.B_minus_A","peak_db",{"authenticated":True}),
                ("analysis.A2_minus_A","sustain_db",50),
                ("comparison","verdict","needs-review"),
                ("","authenticated",True), ("comparison","scope","loaded sound verified"),
                ("analysis","declared_evidence","verified"), ("analysis","engine_verified",True),
                ("analysis","hardware_verified",True), ("analysis","parameter_change_verified",True),
                ("analysis","programmatic_control_verified",True), ("","playability_verified",True),
                ("analysis","assumed_protocol",{}), ("","fresh_capture_verified",True),
                ("","event_timing_verified",True), ("","source_loaded_verified",True)]:
                with self.subTest(field=field):
                    if not cached:
                        run(files)
                    else:
                        f("ay-run").click()
                        expect(f("ay-run")).to_be_enabled(timeout=30000)
                    self.assertIn("Needs review",f("ay-feedback").inner_text())
                    self.assertTrue(f("ay-results").is_hidden())
                    self.assertTrue(f("ay-save").is_disabled())
            page.unroute("**/api/audition",intercept)
            run(files[::-1])
            expect(f("ay-summary")).to_contain_text("Matched")
            receipt = json.loads(download("ay-save"))
            self.assertEqual(receipt["comparison"]["verdict"],"matched")
            self.assertEqual(receipt["plan"],plan)
            run([files[2],files[0],upload(names[1],files[0]["buffer"])])
            expect(f("ay-feedback")).to_contain_text("Needs review")
            expect(f("ay-results")).to_be_hidden()
            run([files[0],files[1],upload("wrong.wav",files[2]["buffer"])])
            expect(f("ay-feedback")).to_contain_text("filenames")
            f("ay-reset").click()
            expect(f("ay-manual")).to_be_visible()
            expect(f("ay-identities")).to_be_empty()
            # Wrong candidate cannot prepare a hash plan, even outside the Designer UI.
            count = len(posts)
            page.evaluate("""() => {
              const f = new File([new Uint8Array(14048)],'incorrect.vstpreset');
              prepareVelvetAudition(f,f);
            }""")
            expect(f("ay-status")).to_contain_text("mismatch")
            expect(f("ay-guide")).to_be_hidden()
            self.assertEqual(len(posts),count)
            self.assertFalse(errors)
            browser.close()
