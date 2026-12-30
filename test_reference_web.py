# FILE: test_reference_web.py
"""Synthetic signals only. Use a local browser and a disposable loopback Bridge."""
import os
import struct
from threading import Thread
import unittest

from bridge import Handler, ThreadingHTTPServer


def signal(kind="tone", bits=16, rate=48000, stereo=False, seconds=1):
    import numpy as np
    t = np.arange(round(seconds*rate))/rate
    x = .5*np.sin(2*np.pi*440*t)
    if kind == "edges":
        x *= np.clip(np.minimum((t-.1)/.2, (.9-t)/.3), 0, 1)
    elif kind == "bright":
        x = .5*x + .15*np.sin(2*np.pi*880*t)
    elif kind == "higher":
        x = .5*np.sin(2*np.pi*660*t)
    elif kind == "faster":
        x *= np.clip(np.minimum((t-.1)/.1, (.9-t)/.2), 0, 1)
    elif kind == "gap":
        x[(t>.4)&(t<.6)] = 0
    elif kind == "noise":
        x = np.random.default_rng(72).uniform(-.2, .2, len(t))
    elif kind == "unstable":
        x[t>=.5] = .5*np.sin(2*np.pi*660*t[t>=.5])
    elif kind == "split":
        x[t>=.5] = 0
    elif kind == "silence":
        x *= 0
    elif kind == "clip":
        x = np.clip(x*3, -1, 1)
    elif kind == "nan":
        x[-1] = np.nan
    if stereo:
        x = np.stack((x,-x), axis=1)
    if bits == 32:
        data = x.astype("<f4").tobytes()
    else:
        scale = 2**(bits-1)
        packed = np.clip(np.rint(x*scale), -scale, scale-1).astype("<i4")
        data = packed.view("u1").reshape(-1,4)[:,:bits//8].tobytes()
    width = bits//8*(1+stereo)
    return struct.pack("<4sI8sIHHIIHH4sI", b"RIFF", len(data)+36, b"WAVEfmt ",
                       16, 3 if bits==32 else 1, 1+stereo, rate, rate*width, width, bits,
                       b"data", len(data)) + data


def exercise(harmonic=.2, rise=.15, gain=.4, pitch=440, shift=0, extra=0, rate=48000):
    import numpy as np
    t = np.arange(rate)/rate
    env = np.clip(np.minimum((t-.1-shift)/rise, (.9+shift-t)/.25), 0, 1)
    wave = np.sin(2*np.pi*pitch*t)+harmonic*np.sin(4*np.pi*pitch*t)
    wave += .6*np.sin(2*np.pi*extra*t)
    return signal(bits=32,rate=rate)[:44]+(gain*env*wave).astype("<f4").tobytes()


@unittest.skipUnless(os.environ.get("CHROMIUM_PATH"), "requires local Chromium")
class Reference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.server = ThreadingHTTPServer(("127.0.0.1",0),Handler)
        cls.server.forge = b"<html></html>"
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)
        Thread(target=cls.server.serve_forever,daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.page = p = self.browser.new_page()
        self.addCleanup(p.close)
        self.errors = []
        p.set_default_timeout(5000)
        p.on("pageerror",lambda e:self.errors.append(str(e)))
        def intercept(route):
            req = route.request
            if req.method != "GET" or not req.url.startswith(self.base + "/"):
                self.errors.append(req.method + " " + req.url)
                route.abort()
            else:
                route.continue_()
        p.route("**/*",intercept)
        p.goto(self.base)
        p.click('.nav-btn[data-view="sound-match"]')
        p.click("#ref-panel summary")
        self.status = p.locator("#ref-status")

    def tearDown(self):
        self.assertEqual(self.errors,[])

    def load(self, raw, text="Choose the interval"):
        self.page.set_input_files("#ref-file",dict(name="example.wav",mimeType="audio/wav",buffer=raw))
        self.status.filter(has_text=text).wait_for()
        self.assertFalse(self.page.is_visible("#ref-result"))

    def run_segment(self, start="0", end="1", error=None):
        p = self.page
        p.fill("#ref-start",start)
        p.fill("#ref-end",end)
        p.click("#ref-form button")
        self.status.filter(has_text=error or "Measured").wait_for()
        self.assertEqual(p.is_visible("#ref-result"),error is None)
        return p.locator("#ref-metrics dd").all_text_contents()

    def test_tone(self):
        self.load(signal(bits=24,rate=44100,stereo=True))
        r = self.run_segment()
        self.assertEqual(r[:2],["-9.03 dBFS","-6.02 dBFS"])
        for text in r[2:4]:
            self.assertAlmostEqual(float(text.split()[0]),440,delta=1)
        self.assertEqual(r[-2:],["Unresolved"]*2)
        self.page.set_viewport_size({"width":390,"height":844})
        self.assertTrue(self.page.locator("#ref-panel").evaluate("e=>e.scrollWidth<=e.clientWidth+1"))

    def test_edges(self):
        self.load(signal("edges",32))
        r = self.run_segment()
        for value,expected in zip(r[-2:], (160,240)):
            self.assertAlmostEqual(int(value.split()[0]),expected,delta=20)

    def test_warnings(self):
        for kind,text in [("noise","Pitch withheld"),("unstable","Pitch withheld"),
                          ("silence","Digital silence"),("clip","Possible clipping")]:
            self.load(signal(kind))
            self.assertEqual(self.run_segment()[3],"Unresolved")
            self.assertIn(text,self.page.inner_text("#ref-warning"))

    def test_intervals(self):
        self.load(signal("split"))
        self.assertEqual(self.run_segment("0.8","1")[0],"−∞ dBFS")
        self.assertAlmostEqual(float(self.run_segment("0",".2")[3].split()[0]),440,delta=1)
        for a,b in (("0",".199"),("1","0"),("0","0")):
            self.run_segment(a,b,"Select 0.2")
        for a,b in (("","1"),("-1","1"),("0","1.01")):
            self.run_segment(a,b,"within the recording")
        self.load(signal(seconds=12.1))
        self.run_segment("0","12")
        self.run_segment("0","12.1","Select 0.2")

    def test_bad_files(self):
        raw = signal()
        for data in (raw[:-1], raw.replace(b"data",b"JUNK",1), raw[:28]+bytes(4)+raw[32:]):
            self.load(data,"Invalid")
        self.load(signal("nan",32),"Invalid float")
        self.load(signal(seconds=.1),"0.2 to 60")
        self.load(signal(rate=22050),"Use mono")
        self.page.evaluate("""() => {
          const d = new DataTransfer();
          d.items.add(new File([new Uint8Array(32*1024*1024+1)], 'large.wav'));
          const picker = document.querySelector('#ref-file');
          picker.files = d.files;
          picker.dispatchEvent(new Event('change'));
        }""")
        self.assertIn("32 MiB", self.status.inner_text())

    def test_stale(self):
        self.load(signal())
        self.run_segment()
        self.page.evaluate("""() => {
          document.querySelector('#ref-form').requestSubmit();
          document.querySelector('#ref-end').dispatchEvent(new Event('input'));
        }""")
        self.assertFalse(self.page.is_visible("#ref-result"))
        self.page.evaluate("""() => {
          document.querySelector('#ref-form').requestSubmit();
          document.querySelector('#ref-clear').click();
        }""")
        self.load(signal("silence"))
        self.assertEqual(self.run_segment()[0],"−∞ dBFS")
        self.page.click("#ref-clear")
        self.assertFalse(self.page.is_visible("#ref-selection"))
        self.assertTrue(self.page.is_visible("#ay-prepare"))

    def pair(self, raw, expected, offset="0", attest=True):
        p = self.page
        p.set_input_files("#ref-candidate",dict(name="take.wav", mimeType="audio/wav",buffer=raw))
        p.fill("#ref-offset",offset)
        self.assertFalse(p.is_checked("#ref-confirm"))
        if attest:
            p.check("#ref-confirm")
        p.click("#ref-pair button[type=submit]")
        result = p.locator("#ref-comparison")
        result.filter(has_text=expected).wait_for()
        return result.inner_text()

    def test_compare(self):
        self.load(signal())
        self.run_segment()
        self.pair(signal(),"Confirm",attest=False)
        out = self.pair(signal("bright",seconds=1.5),"Centroid",".5")
        self.assertIn("24000–72000",out)
        self.assertIn("+116.5 Hz",out)
        self.assertIn("-4.69 dB",out)
        self.assertIn("Unresolved",out)
        self.page.set_viewport_size({"width":390,"height":844})
        self.assertTrue(self.page.locator("#ref-panel").evaluate("e=>e.scrollWidth<=e.clientWidth+1"))
        self.load(signal("edges"))
        self.run_segment()
        out = self.pair(signal("faster"),"Rise")
        import re
        changes = re.findall(r"\((-?\d+) ms\)",out)
        self.assertEqual(len(changes),2,out)
        for delta in changes:
            self.assertAlmostEqual(int(delta),-80,delta=20)

    def test_incompatible(self):
        self.load(signal())
        self.run_segment()
        for raw,why in [(signal("noise"),"ambiguous"),(signal("unstable"),"ambiguous"),
                        (signal("gap"),"ambiguous"),(signal("clip"),"clipping"),
                        (signal("higher"),"pitches"),(signal("silence"),"silent"),
                        (signal("split"),"boundaries"),(signal(seconds=.99),"within"),
                        (signal()[:-1],"Invalid"),(signal(rate=44100),"sample rate"),
                        (signal(bits=24),"encoding"),(signal(stereo=True),"channels")]:
            self.assertNotIn("Centroid",self.pair(raw,why))
        self.pair(signal("edges"),"boundaries")
        self.pair(signal(),"nonnegative","-1")
        self.load(signal("noise"))
        self.run_segment()
        self.pair(signal(),"Reference · ambiguous")

    def test_cancel_comparison(self):
        self.load(signal())
        self.run_segment()
        p = self.page
        self.pair(signal(),"Centroid")
        for field in ("offset","start"):
            p.check("#ref-confirm")
            p.evaluate("""id=>{
                document.querySelector('#ref-pair').requestSubmit();
                document.querySelector('#ref-'+id).dispatchEvent(new Event('input'));
            }""",field)
            self.assertFalse(p.is_checked("#ref-confirm"))
            self.assertEqual(p.text_content("#ref-comparison"),"")
        self.assertFalse(p.is_visible("#ref-pair"))
        self.assertEqual(p.input_value("#ref-candidate"),"")

    def fit_setup(self, rate=48000):
        self.load(exercise(rate=rate))
        self.run_segment()
        p = self.page
        if not p.locator("#ref-fit").evaluate("e=>e.open"):
            p.click("#ref-fit summary")
        p.fill("#ref-note","69")
        p.fill("#ref-velocity","80")
        self.fit_file("A", exercise(.21,.20,.19,rate=rate))
        self.fit_file("B", exercise(.52,rate=rate))

    def fit_file(self, key, raw):
        self.page.set_input_files("#ref-"+key+"-file",dict(name="<img>.wav",mimeType="audio/wav",buffer=raw))
        self.assertEqual(self.page.input_value("#ref-"+key+"-recipe"),"")
        self.assertEqual(self.page.input_value("#ref-"+key+"-number"),"")
        self.page.fill("#ref-"+key+"-number","80")

    def fit(self, message="one take each"):
        p=self.page
        p.check("#ref-attest")
        p.click("#ref-exercise button[type=submit]")
        p.locator("#ref-fit-status").filter(has_text=message).wait_for()
        self.assertEqual(p.locator("#ref-advice table").count(),int(message=="one take each"))

    def test_fit(self):
        p=self.page
        self.fit_setup()
        self.fit()
        rows=p.locator("#ref-advice tr")
        self.assertEqual(rows.nth(1).locator("td").last.inner_text(),"A")
        self.assertAlmostEqual(float(rows.nth(1).locator("td").first.inner_text()),457,delta=1)
        self.assertEqual(rows.nth(2).locator("td").last.inner_text(),"B")
        self.assertEqual(rows.nth(5).locator("td").last.inner_text(),"Excluded")
        self.assertEqual(p.locator("#ref-advice img,#ref-advice button").count(),0)
        p.set_viewport_size({"width":390,"height":844})
        self.assertTrue(p.locator("#ref-fit").evaluate("e=>e.scrollWidth<=e.clientWidth+1"))
        p.select_option("#ref-A-recipe","pad")
        self.fit_file("A", exercise(.21,.17,.19))
        self.fit()
        self.assertEqual(rows.nth(2).locator("td").last.inner_text(),"Close")
        p.fill("#ref-B-number","81")
        self.assertEqual(p.inner_text("#ref-advice"),"")
        self.assertFalse(p.is_checked("#ref-attest"))
        self.fit("same known velocity")
        p.fill("#ref-B-number","80")
        p.evaluate("""()=>{
          document.querySelector('#ref-exercise').requestSubmit();
          document.querySelector('#ref-A-file').dispatchEvent(new Event('change',{bubbles:true}));
        }""")
        self.assertEqual(p.inner_text("#ref-fit-status"),"")
        p.fill("#ref-start","0.02")
        self.assertEqual(p.input_value("#ref-A-file"),"")

    def test_fit_guards(self):
        p=self.page
        self.fit_setup()
        shifted=exercise()[:44]+bytes(480*4)+exercise()[44:-480*4]
        for raw,why in [(shifted,"Duplicate"),(exercise(),"Duplicate"),(exercise(gain=.2),"rescaled"),
                        (exercise(.21,.20,.19),"Duplicate"),(exercise(pitch=466),"pitch"),
                        (exercise(extra=554),"pitch"),(exercise(shift=.06),"edges"),
                        (signal(bits=32),"measurable"),(signal("clip",32),"clipping"),
                        (signal("noise",32),"pitch"),(signal("silence",32),"quiet"),
                        (signal("edges",32,44100),"format"),(exercise()[:-1],"Invalid")]:
            with self.subTest(reason=why):
                self.fit_file("B",raw)
                self.fit(why)
        p.fill("#ref-note","69.1")
        self.fit("MIDI note")
        p.click("#ref-forget")
        self.assertEqual(p.input_value("#ref-B-file"),"")

    def test_shifted_copies(self):
        import numpy as np
        for rate in (48000,44100):
            self.fit_setup(rate)
            self.fit()  # Independent exercises with different spectra and attacks.
            ref = exercise(rate=rate)
            other = exercise(.21,.20,.19,rate=rate)
            for frames in sorted({960,961,1200,rate//50,rate//50+1,3*(rate//100)}):
                for sign in (-1,1):
                    for raw,gain in [(ref,1),(other,-.625)]:
                        with self.subTest(rate=rate,frames=frames*sign,gain=gain):
                            x = np.frombuffer(raw,offset=44,dtype="<f4")
                            y = np.zeros_like(x)
                            if sign>0:
                                y[frames:] = gain*x[:-frames]
                            else:
                                y[:-frames] = gain*x[frames:]
                            self.fit_file("B",raw[:44]+y.tobytes())
                            self.fit("Duplicate")
            # A small pre-roll tick moves the 1% crossing away from the true
            # lag. Correlation still exceeds the threshold at the true lag.
            y = np.frombuffer(ref,offset=44,dtype="<f4").copy()
            y[961:] = y[:-961].copy()
            y[1] = .0101*np.max(np.abs(y))
            self.fit_file("B",ref[:44]+y.tobytes())
            self.fit("Duplicate")
            self.fit_file("B",exercise(.52,rate=rate))
            self.fit()

    def test_fit_handoff(self):
        from test_designer_velvet import ORIGINAL, synthetic
        p=self.page
        p.route("**/designer_velvet.js",lambda r:r.fulfill(body=synthetic(),content_type="text/javascript"))
        p.reload()
        p.click('.nav-btn[data-view="sound-match"]')
        if not p.locator("#ref-panel").evaluate("e=>e.open"):
            p.click("#ref-panel > summary")
        self.fit_setup()
        p.select_option("#ref-A-recipe","hall")
        self.fit()
        self.assertEqual(p.locator("#ref-advice button").count(),0)
        def choose(data):
            p.set_input_files("#sources-files",dict(name="classic.vstpreset",mimeType="application/octet-stream",buffer=data))
        choose(ORIGINAL)
        p.locator("#sources-list").filter(has_text="Classic 80s").wait_for(state="attached")
        self.assertEqual(p.inner_text("#ref-advice"),"")
        self.fit()
        link=p.locator("#ref-advice button")
        link.wait_for()
        link.evaluate("e=>e.click()")
        self.assertTrue(p.is_visible("#view-sound-match"))
        choose(ORIGINAL[:-1])
        self.assertEqual(link.count(),0)
        choose(ORIGINAL)
        p.locator("#sources-list").filter(has_text="Classic 80s").wait_for(state="attached")
        self.fit()
        link.click()
        self.assertTrue(p.is_visible("#view-designer"))
        self.assertIn("Mellow EP",p.input_value("#sources-brief"))
        p.click("#sources-use")
        self.assertFalse(p.is_checked("#velvet-auth"))
        self.assertTrue(p.is_disabled("#velvet-review"))
        self.assertTrue(p.is_disabled("#velvet-download"))

    def test_hosted(self):
        from bridge import ROOT
        origin = "https://preview.invalid/"
        def hosted(route):
            name = route.request.url[len(origin):] or 'index.html'
            if name in ('index.html','reference.js','audition.js'):
                route.fulfill(path=ROOT/name)
            else:
                route.fulfill(status=200,body="",content_type="application/javascript")
        self.page.route(origin+'**',hosted)
        self.page.goto(origin)
        self.assertTrue(self.page.locator('#ref-panel').evaluate('e=>e.hidden'))
