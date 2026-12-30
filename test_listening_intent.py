# FILE: test_listening_intent.py
"""Loopback, synthetic source pins, synthetic sustained WAVs and a fake stream."""
import os
import unittest

import test_demonstrate as demo
import test_movement_web as motion
import test_reference_web as ref
import test_tasting_menu as menu


@unittest.skipUnless(os.environ.get("CHROMIUM_PATH"), "Requires local Chromium")
class Listening(unittest.TestCase):
    setUp, tearDown = menu.Menu.setUp, menu.Menu.tearDown
    load, pick, approve = menu.Menu.load, menu.Menu.pick, menu.Menu.approve

    def measure(self, kind="pulse"):
        p = self.page
        p.click('[data-view="sound-match"]')
        if not p.eval_on_selector("#ref-panel", "e=>e.open"):
            p.click("#ref-panel summary")
        self.assertFalse(p.locator("#ref-intent select").count())
        f = ref.Reference()
        f.page, f.status = p, p.locator("#ref-status")
        motion.Movement.measure(f, motion.texture(kind, 2))
        return f

    def choose(self, key, note=None):
        p = self.page
        p.select_option("#ref-intent select", key)
        if note:
            p.fill("#ref-intent input", note)
        p.click("#ref-intent button")
        self.expect(p.locator("#sources-priority")).to_be_visible()
        self.assertTrue(p.is_disabled("#sources-use"))
        self.assertNotIn("example.wav", p.inner_text("#sources-focus"))
        return p.locator("#sources-cards article").evaluate_all("rows=>rows.map(r=>r.dataset.candidate)")

    def test_goals_and_real_review_paths(self):
        p = self.page
        self.load(self.original, self.pad, self.classic)
        for i, (goal, order, kind, expected) in enumerate([
            ("warm", ["W","hall","pad"], "op1", self.fixture.warm),
            ("bright", ["B","W"], "op1", self.bright),
            ("layer", ["pad","hall"], "dusk", self.fixture.out),
            ("space", ["hall","pad"], "velvet", menu.velvet.EXPECTED)
        ]):
            self.measure()
            posts = self.posts.copy()
            self.assertEqual(self.choose(goal), order)
            self.assertEqual(posts, self.posts)
            self.assertIn("Volume repeating", p.inner_text("#sources-focus"))
            self.approve(order[0], kind)
            self.assertEqual(len(self.downloads), i)
            with p.expect_download() as event:
                p.click(f"#{kind}-download")
            self.assertEqual(event.value.path().read_bytes(), expected)

    def test_motion_is_not_a_preset(self):
        p = self.page
        self.load(self.original, self.pad, self.classic)
        self.measure("both")
        self.assertEqual(self.choose("together"), [])
        text = p.inner_text("#sources-focus")
        for fragment in ("swells", "edge opening", "No verified draft"):
            self.assertIn(fragment, text)
        p.click("#sources-unfocus")
        self.assertEqual(p.locator("#sources-cards article").count(), 4)
        self.measure("sway")
        self.assertEqual(self.choose("pitch"), [])
        self.assertIn("pitch contour", p.inner_text("#sources-focus"))
        self.measure()
        self.assertEqual(self.choose("other", "<img> not brighter"), [])
        self.assertNotIn("brighter", p.inner_text("#sources-focus"))
        self.measure()
        self.assertEqual(self.choose("other", "Softer attack"), ["hall","W"])
        p.fill("#sources-brief", "brighter EP")
        self.assertFalse(p.is_visible("#sources-priority"))
        self.assertFalse(self.posts or self.downloads)

    def test_stale_and_refused(self):
        p = self.page
        f = self.measure()
        self.assertTrue(p.is_disabled("#ref-intent button"))
        p.select_option("#ref-intent select", "warm")
        p.eval_on_selector("#ref-intent button", "e=>e.click()")
        self.assertTrue(p.is_visible("#ref-intent"))
        p.eval_on_selector("#ref-intent select", "e=>e.value='bright'")
        p.click("#ref-intent button")
        self.assertTrue(p.is_visible("#ref-intent"))
        p.click("#ref-fit summary")
        p.check("#ref-attest")
        self.assertFalse(p.locator("#ref-intent button").count())
        # Consent changing in the same task as a new worker launch makes
        # even a genuine late result ineligible for transfer.
        p.evaluate("""() => {
            document.querySelector('#ref-motion').click();
            document.querySelector('#ref-attest').click();
        }""")
        p.locator("#ref-traces").filter(has_text="Sustain").wait_for()
        self.assertFalse(p.locator("#ref-intent button").count())
        p.click("#ref-motion")
        p.wait_for_selector("#ref-intent button")
        p.fill("#ref-end", "2")
        self.assertFalse(p.locator("#ref-intent button").count())
        f.run_segment(end="2")
        p.click("#ref-motion")
        p.locator("#ref-traces").filter(has_text="Too short").wait_for()
        self.assertFalse(p.locator("#ref-intent button").count())
        f.fit_setup()
        f.fit_file("B", ref.exercise(pitch=880))
        f.fit("No ranking")
        self.assertFalse(p.locator("#ref-intent button").count())
        self.assertFalse(self.posts or self.downloads)

    def test_missing_and_replaced_sources(self):
        p = self.page
        self.measure()
        self.assertEqual(self.choose("bright"), ["B","W"])
        self.assertTrue(self.pick("B").is_disabled())
        p.set_input_files("#sources-files", [self.original])
        self.approve("B","op1")
        with p.expect_response("**/api/designer-op1") as revoked:
            p.set_input_files("#sources-files", [self.classic])
        self.assertTrue(revoked.value.ok)
        self.assertFalse(menu.ax_web._PENDING)
        self.assertTrue(p.is_disabled("#op1-download"))
        self.assertFalse(p.is_checked("#op1-ack"))
        self.assertTrue(self.pick("B").is_disabled())
        p.click('[data-view="sound-match"]')
        p.click("#taste-browse button")
        self.assertFalse(p.is_visible("#sources-priority"))
        self.assertFalse(self.downloads)


@unittest.skipUnless(os.environ.get("CHROMIUM_PATH"), "Requires local Chromium")
class Voice(unittest.TestCase):
    setUpClass, tearDownClass = classmethod(demo.setup), classmethod(demo.teardown)
    setUp, tearDown = demo.Demo.setUp, demo.Demo.tearDown
    start, wait, disposed = demo.Demo.start, demo.Demo.wait, demo.Demo.disposed

    def test_demo_checked_only(self):
        p = self.page
        p.check("#demo-level")
        p.check("#demo-other")
        p.fill("#demo-note", "private words")
        self.start()
        p.wait_for_timeout(5300)
        p.click("#demo-stop")
        self.wait("Choose what")
        self.disposed()
        p.select_option("#demo-intent select", "level")
        p.uncheck("#demo-level")
        self.assertFalse(p.locator("#demo-intent select").count())
        p.check("#demo-level")
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"))
        p.select_option("#demo-intent select", "level")
        p.click("#demo-intent button")
        focus = p.inner_text("#sources-focus")
        self.assertIn("Demo estimate · Volume repeating", focus)
        for forbidden in ("private words", "Pitch", "Brightness", "per second"):
            self.assertNotIn(forbidden, focus)
        self.assertFalse(p.locator("#sources-cards article").count())
        p.click('[data-view="sound-match"]')
        self.assertFalse(p.locator("#demo-intent button").count())
        self.assertFalse(p.input_value("#demo-note"))
