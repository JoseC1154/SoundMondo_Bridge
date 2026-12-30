# FILE: test_short_gesture.py
"""Local Chromium. Reuse the fake mic and intercept only the generated source."""
import os
import unittest
import test_demonstrate as demo

# This changes only the synthetic signal feeding the MediaStreamDestination.
BURSTS = """() => {
  window.rate=44100;
  const connect=AudioNode.prototype.connect;
  AudioNode.prototype.connect=function(dest,...args) {
    if (dest instanceof MediaStreamAudioDestinationNode) {
      const c=this.context, rate=c.sampleRate;
      const src=c.createBufferSource();
      src.buffer=c.createBuffer(1,rate*5,rate);
      const x=src.buffer.getChannelData(0);
      for (const s of (window.irregular?[.25,.75,1.7,2.2,2.7]:[.25,.85,1.45,2.05,2.65])) {
        for(let j=0;j<.31*rate;j++) {
          const t=j/rate, a=2*Math.PI*185*t+.25*Math.sin(22*t);
          x[Math.round(s*rate)+j]=.3*Math.min(1,t/.05,(.31-t)/.08)*(Math.sin(a)+.2*Math.sin(2*a));
        }
      }
      connect.call(src,dest);
      src.start(c.currentTime+.05);
      return dest;
    }
    return connect.call(this,dest,...args);
  };
}"""


@unittest.skipUnless(os.environ.get("CHROMIUM_PATH"), "Local Chromium required")
class ShortDemo(unittest.TestCase):
    setUpClass, tearDownClass = classmethod(demo.setup), classmethod(demo.teardown)
    setUp, tearDown = demo.Demo.setUp, demo.Demo.tearDown
    start, wait, disposed = demo.Demo.start, demo.Demo.wait, demo.Demo.disposed

    def take(self, message="Analysis complete"):
        self.start()
        p=self.page
        self.assertIn("3–5",p.inner_text("#demo-status"))
        p.wait_for_timeout(3450)
        p.click("#demo-stop")
        self.wait(message)
        self.disposed()
        return p.inner_text("#demo-result")

    def test_short_clear_and_repeat(self):
        p=self.page
        p.evaluate(BURSTS)
        self.assertIn("No result selected",self.take())
        self.assertIn("Recording deleted for privacy",p.inner_text("#demo-status"))
        self.assertIn("44100 Hz",p.inner_text("#demo-status"))
        self.assertFalse(p.locator("#demo-intent button").count())
        p.check("#demo-level")
        self.assertIn("Low confidence",p.inner_text("#demo-result"))
        p.select_option("#demo-intent select","level")
        p.click("#demo-clear")
        self.assertTrue(p.is_checked("#demo-level"))
        self.assertFalse(p.inner_text("#demo-result") or p.inner_text("#demo-intent"))
        result=self.take()
        self.assertIn("5 distinct bursts",result)
        self.assertIn("no tempo or effect inferred",result)
        self.assertTrue(p.is_disabled("#demo-intent button"))
        p.check("#demo-tone")
        self.assertIn("What should we follow",p.inner_text("#demo-result"))
        self.assertEqual(p.locator('#demo-intent option[value="tone"]').count(),0)
        p.select_option("#demo-intent select","level")
        p.click("#demo-intent button")
        focus=p.inner_text("#sources-focus")
        self.assertIn("Volume varying",focus)
        for s in ("per second","Brightness","repeating","bursts"):
            self.assertNotIn(s,focus)
        p.click('[data-view="sound-match"]')
        self.assertFalse(p.is_checked("#demo-level"))

    def test_missing_packet(self):
        p=self.page
        p.check("#demo-level")
        self.start()
        # Lose one actual worklet message while the following packets continue.
        p.evaluate("""() => {
          const port=lastNode.port, original=port.onmessage;
          port.onmessage=()=>{port.onmessage=original; window.lost=true};
        }""")
        self.wait("Missing audio frames")
        self.disposed()
        self.assertTrue(p.evaluate("window.lost && !jobs.length"))
        self.assertFalse(p.inner_text("#demo-result") or p.inner_text("#demo-intent"))

    def test_irregular_and_retry(self):
        p=self.page
        p.evaluate(BURSTS)
        p.check("#demo-level")
        self.take()
        p.evaluate("window.irregular=true")
        self.assertEqual(self.take("No reliable burst rate"),"")
        self.assertNotIn("Capture interrupted",p.inner_text("#demo-status"))
        self.assertFalse(p.inner_text("#demo-intent"))
        self.assertTrue(p.is_checked("#demo-level"))
