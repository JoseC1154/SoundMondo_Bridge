# FILE: test_demonstrate.py
"""No device access. Install the synthetic stream before any application script."""
import os
import unittest
from test_reference_web import Reference as _Reference

# Reuse the loopback server without adding a second discovered test class.
setup, teardown = _Reference.setUpClass.__func__, _Reference.tearDownClass.__func__
del _Reference

FAKE = """
const NativeContext=window.AudioContext;
const NativeNode=window.AudioWorkletNode;
window.AudioWorkletNode=class extends NativeNode {
  constructor(...args){super(...args);window.lastNode=this}
};
window.calls=[]; window.tracks=[]; window.contexts=[]; window.jobs=[];
window.AudioContext=class extends NativeContext {
  constructor(){super({sampleRate:window.rate || 48000}); contexts.push(this)}
};
Object.defineProperty(navigator,'mediaDevices',{value:{getUserMedia:async opts=>{
  calls.push(opts);
  if(window.deny) throw new DOMException('','NotAllowedError');
  const ctx=contexts.at(-1), dest=ctx.createMediaStreamDestination();
  const hz=ctx.createOscillator(), pulse=ctx.createOscillator(), depth=ctx.createGain(), amp=ctx.createGain();
  hz.frequency.value=220; pulse.frequency.value=3; depth.gain.value=.1; amp.gain.value=.3;
  pulse.connect(depth).connect(amp.gain); hz.connect(amp).connect(dest);
  hz.start(); pulse.start();
  const track=dest.stream.getAudioTracks()[0];
  tracks.push(track);
  if(window.agc) track.getSettings=()=>({autoGainControl:true});
  if(window.waitPermission) await new Promise(resolve=>window.grant=resolve);
  return dest.stream;
}}});
const NativeWorker=window.Worker;
window.Worker=class extends NativeWorker {
  constructor(url){super(url);jobs.push(this)}
  postMessage(data){
    if(data.movement && window.workerFailed) {this.onerror();return}
    if(data.movement && window.hold) {window.reply=this.onmessage;return}
    super.postMessage(data);
  }
  terminate(){this.done=true;super.terminate()}
};
"""


@unittest.skipUnless(os.environ.get("CHROMIUM_PATH"), "Requires local Chromium")
class Demo(unittest.TestCase):
    setUpClass, tearDownClass = classmethod(setup), classmethod(teardown)

    def setUp(self):
        self.server.offline = True
        p = self.page = self.browser.new_page(viewport={"width": 390, "height": 844})
        self.addCleanup(p.close)
        p.set_default_timeout(5500)
        p.add_init_script(FAKE)
        self.errors = []
        p.on("download", lambda _: self.errors.append("download"))
        p.on("pageerror", lambda e: self.errors.append(str(e)))

        def gate(route):
            req = route.request
            if req.method == "GET" and req.url.startswith(self.base + "/"):
                return route.continue_()
            self.errors.append(req.method + " " + req.url)
            route.abort()
        p.route("**/*", gate)
        p.goto(self.base)
        p.click('[data-view="sound-match"]')
        p.click("#demo-panel summary")
        self.assertEqual(p.evaluate("calls.length"), 0)

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def wait(self, text, timeout=5500):
        self.page.locator("#demo-status").filter(has_text=text).wait_for(timeout=timeout)

    def disposed(self):
        self.page.wait_for_function("""()=>tracks.every(t=>t.readyState==='ended') &&
            contexts.every(c=>c.state==='closed') && jobs.every(j=>j.done)""")

    def start(self):
        self.page.click("#demo-record")
        self.wait("Recording ·")

    def test_stop(self):
        p = self.page
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"))
        p.evaluate("document.querySelector('#demo-record').click()")
        self.assertEqual(p.evaluate("contexts.length"), 0)
        p.get_by_label("Volume / rhythm").check()
        p.focus("#demo-record")
        p.keyboard.press("Enter")
        self.wait("Recording ·")
        self.assertFalse(p.evaluate("calls[0].audio.autoGainControl"))
        p.wait_for_timeout(5300)
        self.assertIn("/ 12 s", p.inner_text("#demo-stop"))
        p.click("#demo-stop")
        self.wait("Choose what")
        self.disposed()
        self.assertIn("48000 Hz mono float32", p.inner_text("#demo-status"))
        self.assertIn("about 3 per second", p.inner_text("#demo-result"))
        for option in ("pitch", "tone", "other"):
            p.check("#demo-"+option)
        p.fill("#demo-note", "<img> rising")
        for label in ("Pitch sway", "Brightness", "<img> rising"):
            self.assertIn(label, p.inner_text("#demo-result"))
        self.assertFalse(p.locator("#demo-result img").count())
        p.click("#demo-clear")
        self.assertFalse(p.inner_text("#demo-result") or p.input_value("#demo-note"))

    def test_maximum(self):
        p = self.page
        p.evaluate("window.rate=44100")
        self.start()
        self.wait("Choose what", 15500)
        self.disposed()
        status = p.inner_text("#demo-status")
        self.assertIn("44100 Hz", status)
        n = int(status.split(" · ")[1].split()[0])
        self.assertTrue(10*44100 <= n <= 12*44100, status)
        self.assertAlmostEqual(float(status.split()[0]), n/44100, delta=.00051)

    def test_denied_and_rate(self):
        p = self.page
        p.evaluate("window.rate=96000")
        p.click("#demo-record")
        self.wait("Unsupported browser rate")
        self.assertEqual(p.evaluate("calls.length"), 0)
        p.evaluate("window.rate=48000;window.deny=true")
        p.click("#demo-record")
        self.wait("denied")
        p.evaluate("window.deny=false;window.agc=true")
        p.click("#demo-record")
        self.wait("Automatic gain")
        self.disposed()

    def test_unsupported(self):
        p = self.page
        p.add_init_script("window.AudioWorkletNode=undefined")
        p.reload()
        p.click('[data-view="sound-match"]')
        p.click("#demo-panel summary")
        self.wait("needs microphone")
        self.assertTrue(p.is_disabled("#demo-record"))
        self.assertEqual(p.evaluate("calls.length"), 0)

    def test_late_permission(self):
        p = self.page
        p.evaluate("window.waitPermission=true")
        p.click("#demo-record")
        p.wait_for_function("()=>!!window.grant")
        p.click("#demo-cancel")
        p.evaluate("window.waitPermission=false")
        self.start()
        p.evaluate("grant()")
        p.wait_for_function("()=>tracks[0].readyState==='ended'")
        self.wait("Recording ·")
        p.click("#demo-stop")
        self.wait("Too short")
        self.disposed()

    def test_unfocused_grant_and_processor_error(self):
        p = self.page
        p.evaluate("window.waitPermission=true")
        p.click("#demo-record")
        p.wait_for_function("()=>!!window.grant")
        p.evaluate("document.hasFocus=()=>false;grant()")
        self.wait("Canceled")
        self.disposed()
        p.evaluate("delete document.hasFocus;window.waitPermission=false")
        self.start()
        p.evaluate("lastNode.onprocessorerror()")
        self.wait("interrupted")
        self.disposed()

    def test_worker_failure(self):
        p = self.page
        p.evaluate("window.workerFailed=true")
        self.start()
        p.wait_for_timeout(5000)
        p.click("#demo-stop")
        self.wait("Analysis unavailable")
        self.disposed()
        self.assertFalse(p.inner_text("#demo-result"))

    def test_leave(self):
        p = self.page
        for action in ("collapse", "blur", "pagehide", "interrupted", "navigate"):
            self.start()
            if action == "collapse":
                p.click("#demo-panel summary")
                p.click("#demo-panel summary")
            elif action == "navigate":
                p.click('[data-view="designer"]')
            elif action == "interrupted":
                p.evaluate("tracks.at(-1).dispatchEvent(new Event('ended'))")
            else:
                p.evaluate("name=>window.dispatchEvent(new Event(name))", action)
            self.disposed()
            self.assertFalse(p.text_content("#demo-result"))

    def test_cancel_analysis(self):
        p = self.page
        p.evaluate("window.hold=true")
        self.start()
        p.wait_for_timeout(4800)
        p.click("#demo-stop")
        self.wait("Checking movement")
        p.click("#demo-cancel")
        self.disposed()
        self.start()
        p.evaluate("reply({data:{error:'late'}})")
        self.wait("Recording ·")
        p.click("#demo-cancel")
        self.disposed()

    def test_hidden_and_clear_pending(self):
        p = self.page
        self.start()
        p.evaluate("""Object.defineProperty(document,'hidden',{value:true, configurable:true});
            document.dispatchEvent(new Event('visibilitychange'))""")
        self.disposed()
        p.evaluate("delete document.hidden;window.waitPermission=true")
        p.click("#demo-record")
        p.wait_for_function("()=>!!window.grant")
        p.click("#demo-clear")
        p.evaluate("grant()")
        self.disposed()
        self.wait("cleared")

    def test_hosted_inert(self):
        from bridge import ROOT
        origin = "https://preview.invalid/"

        def hosted(route):
            name = route.request.url[len(origin):] or "index.html"
            if name in ("index.html", "demonstrate.js"):
                route.fulfill(path=ROOT/name)
            else:
                if name == "demo_capture.js":
                    self.errors.append(name)
                route.fulfill(status=200, body="", content_type="application/javascript")

        p = self.page
        p.route(origin+"**", hosted)
        p.goto(origin)
        self.assertTrue(p.locator("#demo-panel").evaluate("e=>e.hidden"))
        self.assertEqual(p.evaluate("calls.length"), 0)
