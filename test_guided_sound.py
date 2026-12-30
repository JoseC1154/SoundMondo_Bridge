# FILE: test_guided_sound.py
"""Synthetic, loopback-only coverage of the musical sketch and source handoff."""
import json
import os
from pathlib import Path
import unittest
from hashlib import sha256
from http.client import HTTPConnection
from threading import Thread

import bridge
from synth_intelligence.guided_sound import guide

URL = "/api/sound-sketch"


def ask(brief, *answers):
    return guide(dict(brief=brief, answers=list(answers)))


def browser_contract():
    """Static browser vocabulary and listening notes from the reviewed Python planner."""
    from synth_intelligence import guided_sound as g
    checks = {}
    for name in ("EP", "piano", "pad"):
        for tone in ("warm", "bright"):
            for detail in ("soft attack, long release, chorus, space, wheel vibrato",
                           "sharp attack, short release, control brightness"):
                for step in ask(f"{tone} {name}, {detail}")["parts"][0]["steps"]:
                    if checks.setdefault(step["goal"], step["check"]) != step["check"]:
                        raise ValueError("Inconsistent listening check")
    order = "ep piano pad layer warm bright softer sharper shorter longer pitch width wheel color movement expression space"
    summary = {key: g._summary({key}) for key in order.split()}
    data = dict(terms=g._TERMS, other=g._OTHER, labels=g._LABELS,
                questions=g._QUESTIONS, summary=summary, checks=checks)
    groups = []
    for name, values in data.items():
        rows = [f'    "{key}": ' + json.dumps(value, ensure_ascii=False) for key, value in values.items()]
        groups.append(f'  "{name}": {{\n' + ',\n'.join(rows) + '\n  }')
    return ('{\n' + ',\n'.join(groups) + '\n}').replace('\n', '\n  ')



class Sketch(unittest.TestCase):
    def test_browser_contract(self):
        js = Path(__file__).with_name("designer_guide.js").read_text(encoding="utf-8")
        self.assertIn("const vocabulary = " + browser_contract() + ";", js)

    def test_explicit(self):
        for instrument, engine in [('keys', 'AWM2'), ('pad', 'AWM2'), ('EP', 'FM-X')]:
            for tone in ('warm', 'bright'):
                with self.subTest(instrument=instrument, tone=tone):
                    plan = ask(f"I’d like a {tone} {instrument}.")
                    self.assertFalse(plan["sound_created"])
                    part, = plan["parts"]
                    self.assertEqual(part["engine"], engine)
                    self.assertEqual(len(part["steps"]), 1)
                    self.assertNotIn('address', json.dumps(plan))

    def test_layer(self):
        lead, pad = ask("Warm electric piano with an atmospheric pad and longer release")["parts"]
        self.assertEqual((lead["part"], pad["part"]), (2, 1))
        self.assertEqual([s["goal"] for s in lead["steps"]], ["warm electric piano", "longer release"])
        self.assertTrue(pad["backing"])
        self.assertEqual(len(pad["steps"]), 1)

    def test_followup(self):
        text = "Something glassy with a soft attack, more space and an expressive controller"
        self.assertEqual(ask(text)["status"], "clarify")
        self.assertIn('shape', ask(text, "ep")["question"])
        steps = ask(text, "ep", "wheel")["parts"][0]["steps"]
        self.assertEqual([s["goal"] for s in steps],
                         ["bright electric piano", "softer attack", "vibrato", "reverb", "wheel_vibrato"])
        self.assertIn("shared return", steps[3]["check"])
        self.assertIn("receive switches", steps[-1]["check"])
        self.assertEqual(ask(text, "pad", "color")["parts"][0]["steps"][-1]["goal"], "super_knob_brightness")

    def test_conflicts(self):
        for text, choice in [('warm and bright EP', 'warm'), ('warm EP with soft attack and crisp attack', 'sharper'),
                             ('warm EP with long and short release', None), ('warm pad with gentle movement', 'width'),
                             ('warm piano with shorter release and longer release', 'longer')]:
            with self.subTest(text=text):
                if choice:
                    self.assertEqual(ask(text)["status"], "clarify")
                    self.assertEqual(ask(text, choice)["status"], "proposed")
                else:
                    self.assertEqual(ask(text)["status"], "unsupported")

    def test_rejections(self):
        for text in ["not bright EP", "warm EP with delay", "copy that song", "glassy organ",
                     "warm EP and", "bright EP + bass", "warm EP <script>", "bright EP and piano"]:
            self.assertEqual(ask(text)["status"], "unsupported")
        for params in [('bright EP','warm'), ('ep','piano'), ('glassy','ep','color'), (False,), ('x'*181,)]:
            with self.assertRaises(ValueError):
                ask(*params)


class Local(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = bridge.ThreadingHTTPServer(("127.0.0.1", 0), bridge.Handler)
        cls.server.forge = b"<html></html>"
        cls.url = "http://127.0.0.1:" + str(cls.server.server_port)
        Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def post(self, data, status=400, **headers):
        c = HTTPConnection("127.0.0.1", self.server.server_port, timeout=4)
        try:
            c.request("POST", URL, data, {"Origin":self.url, "Content-Type":"application/json", **headers})
            r = c.getresponse()
            self.assertEqual(r.status, status)
            if status == 200:
                self.assertEqual(r.getheader("Cache-Control"), "no-store")
            return r.read()
        finally:
            c.close()

    def test_other_meanings(self):
        for brief, topic, phrase, choice in [
                ("warm", "instrument", "I mean an electric piano", "ep"),
                ("piano", "tone", "more sparkle", "bright"),
                ("warm pad with soft attack and sharp attack", "attack", "ease in", "softer"),
                ("warm EP with long release and short release", "release", "hang in the air", "longer"),
                ("warm keys with gentle movement", "motion", "both chorus and vibrato", "both"),
                ("warm keys with gentle movement", "motion", "a little wobble", "pitch"),
                ("warm pad with movement", "motion", "chorus and a little vibrato", "both"),
                ("warm EP with an expressive controller", "control", "open up the tone", "color")]:
            with self.subTest(phrase=phrase):
                reply = ask(brief, dict(topic=topic, other=phrase))
                self.assertEqual(reply, ask(brief, choice))
                self.assertFalse(reply["sound_created"])

    def test_both(self):
        brief = "Warm EP with movement"
        self.assertIn("both", dict(ask(brief)["choices"]))
        result = ask(brief, "both")
        self.assertEqual([s["goal"] for s in result["parts"][0]["steps"]],
                         ["warm electric piano", "vibrato", "chorus"])
        self.assertEqual(result["parts"], ask("warm EP with vibrato and chorus")["parts"])
        for text in ("warm and bright EP", "warm EP with an expressive controller",
                     "warm EP with long release and short release", "bright"):
            q = ask(text)
            self.assertNotIn("both", dict(q["choices"]))
            with self.assertRaises(ValueError):
                ask(text, "both")
            self.assertEqual(ask(text, dict(topic=q["topic"], other="both"))["status"], "unresolved")

    def test_other_api(self):
        def post(answers, code=200):
            data = json.dumps(dict(brief="EP with movement", answers=answers)).encode()
            result = json.loads(self.post(data, code))
            if code == 200:
                self.assertEqual(result.pop("request_sha256"), sha256(data).hexdigest())
            return result

        for phrase in ["not vibrato", "no shimmer", "chorus or vibrato", "brighter",
                       "<svg onload=alert(1)>", "both and delay", "give me MIDI"]:
            result = post(["warm", dict(topic="motion", other=phrase)])
            self.assertEqual(result, dict(schema="sound-sketch/1", sound_created=False,
                                          status="unresolved", topic="motion", accepted=["warm"]))
        for val in [None, True, [], "x"*81, "  ", "\n"]:
            post(["warm", dict(topic="motion", other=val)], 400)
        post([dict(topic="motion", other="both")], 400)
        post([dict(topic="tone", other="warm"), "both"], 400)
        post(["warm", dict(topic="motion", other="both", export=True)], 400)
        self.assertEqual(post(["warm", dict(topic="motion", other="stereo spread")])["accepted"],
                         ["warm", "width"])

    @unittest.skipUnless(os.getenv("CHROMIUM_PATH"), "Requires local Chromium")
    def test_projection_parity(self):
        from itertools import product
        from playwright.sync_api import sync_playwright
        from synth_intelligence import guided_sound as g
        # Exercise the private projection in isolation without adding any browser API.
        js = Path(__file__).with_name("designer_guide.js").read_text(encoding="utf-8")
        projection = js[js.index("  const vocabulary ="):js.index("  function show(")]
        brief = "soft attack and sharp attack, short release and long release, gentle movement and expressive control"
        requests = [(brief, path[:i]) for path in product(*(v[1] for v in g._QUESTIONS.values()))
                    for i in range(7)]
        requests += [(term, ()) for terms in g._TERMS.values() for term in terms.split("|")]
        for i, (topic, (_, choices)) in enumerate(g._QUESTIONS.items()):
            prior = ["ep", "warm", "softer", "longer", "width"][:i]
            for key in choices:
                for word in g._OTHER.get(key, ("both", "shimmer plus pitch sway")):
                    requests.append((brief, [*prior, dict(topic=topic, other=word)]))
        cases = [[text, answers, ask(text, *answers)] for text, answers in requests]
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"])
            failures = browser.new_page().evaluate("cases=>{" + projection + """
                return cases.filter(([text,answers,result])=>!exact(result,expectedReply(text,answers)));
            }""", cases)
            browser.close()
        self.assertEqual(failures[:1], [])

    @unittest.skipUnless(os.getenv("CHROMIUM_PATH"), "Requires local Chromium")
    def test_other_browser(self):
        from playwright.sync_api import sync_playwright, expect
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"])
            page = browser.new_page(viewport=dict(width=390, height=844))
            page.set_default_timeout(6000)
            bad, pending = [], []
            page.on("download", lambda _: bad.append("download"))
            page.on("pageerror", lambda e: bad.append(str(e)))

            def route(r):
                req = r.request
                if not req.url.startswith(self.url+"/") or (req.method=="POST" and req.url != self.url+URL):
                    bad.append(req.url)
                    return r.abort()
                if req.method=="POST" and "stereo spread" in req.post_data:
                    pending.append(r)
                    return
                r.continue_()

            page.route("**/*", route)
            page.goto(self.url)
            page.click('[data-view="designer"]')
            brief = page.locator('#sources-brief')
            start = page.locator('#sketch-start')
            output = page.locator('#sketch-output')
            other = output.get_by_role("button", name="Other")
            answer = output.get_by_label("Your meaning")
            brief.fill("x"*181)
            expect(start).to_be_disabled()
            expect(page.locator('#sources-limit')).to_contain_text("180")
            text = "EP with movement"
            brief.fill(text)
            start.click()
            expect(output.locator('.understood')).to_contain_text("EP")
            expect(output.get_by_role("button", name="Both")).to_have_count(0)
            other.click()
            expect(answer).to_be_focused()
            answer.fill("More sparkle")
            answer.press("Enter")
            expect(output.locator('.understood')).to_contain_text("Bright tone")
            other.click()
            answer.fill("not vibrato")
            answer.press("Enter")
            expect(output.locator('[role=status]')).to_contain_text("earlier answers")
            expect(answer).to_have_value("not vibrato")
            expect(brief).to_have_value(text)
            answer.press("Escape")
            expect(other).to_be_focused()
            output.get_by_role('button',name='Both').click()
            expect(output).to_contain_text("pitch sway")
            expect(output).to_contain_text("wider shimmer")
            expect(output).to_contain_text("bright electric piano")
            expect(page.locator('#sources-use')).to_be_disabled()
            output.get_by_text("Revise last answer").click()
            other.click()
            answer.fill("stereo spread")
            with page.expect_request('**'+URL):
                answer.press("Enter")
            brief.fill("Warm piano")
            self.assertTrue(pending)
            pending.pop().fulfill(json=ask(text,"bright","width"))
            expect(output).to_be_empty()
            start.click()
            expect(output).to_contain_text("warm piano")
            brief.fill("A mellow EP")
            page.locator("#sources-other button").first.click()
            recipe = page.locator("#recipe-meaning")
            recipe.fill("an airy pad")
            recipe.press("Enter")
            expect(page.locator("#recipe-hint")).to_contain_text("Dusk Glass")
            expect(brief).to_have_value("A mellow EP")
            recipe.fill("not a pad")
            recipe.press("Enter")
            expect(page.locator("#recipe-hint")).to_contain_text("No offered recipe")
            page.locator("#recipe-answer").get_by_text("Cancel").click()
            expect(recipe).to_be_hidden()
            self.assertFalse(bad)
            browser.close()

    @unittest.skipUnless(os.getenv("CHROMIUM_PATH"), "Requires local Chromium")
    def test_swapped_responses(self):
        from playwright.sync_api import sync_playwright, expect
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"])
            page = browser.new_page()
            page.set_default_timeout(4500)
            bad, swaps = [], []
            page.on("download", lambda _: bad.append("download"))
            page.on("pageerror", lambda e: bad.append(str(e)))

            def intercept(route):
                req = route.request
                if not req.url.startswith(self.url+"/") or (req.method=="POST" and req.url != self.url+URL):
                    bad.append(req.url)
                    return route.abort()
                if req.method != "POST" or not swaps:
                    return route.continue_()
                data = req.post_data_json
                change, mutate = swaps.pop()
                # Swap a request or mutate the genuine response while retaining its digest.
                raw = json.dumps(change(data), separators=(",", ":"), ensure_ascii=False).encode()
                reply = json.loads(self.post(raw, 200))
                mutate(reply)
                route.fulfill(json=reply)

            page.route("**/*", intercept)
            page.goto(self.url)
            page.click('[data-view="designer"]')
            brief, start = page.locator("#sources-brief"), page.locator("#sketch-start")
            output = page.locator("#sketch-output")
            hint = output.locator("#sketch-hint")
            answer = output.get_by_label("Your meaning")
            brief.fill("EP")
            start.click()
            output.get_by_role("button", name="Other").click()
            for wording, change, mutate in [
                    ("bright", lambda _: dict(brief="bright", answers=[dict(topic="instrument",other="piano")]), lambda r: None),
                    ("not bright", lambda d: dict(d, answers=[dict(topic="tone",other="bright")]), lambda r: None),
                    ("bright", lambda d: d, lambda r: r.update(accepted=["piano"])),
                    ("bright", lambda d: d, lambda r: r.update(accepted=["warm"])),
                    ("not bright", lambda d: d, lambda r: r.update(topic="instrument")),
                    ("bright", lambda d: d, lambda r: r.pop("request_sha256", None))]:
                swaps.append((change, mutate))
                answer.fill(wording)
                answer.press("Enter")
                expect(hint).to_contain_text("Sketch unavailable")
                expect(output.locator("strong")).to_have_count(0)
                expect(output.get_by_role("button", name="Replace description")).to_have_count(0)
                expect(page.locator("#sources-use")).to_be_disabled()
                expect(brief).to_have_value("EP")
                expect(answer).to_have_value(wording)
            answer.fill("not bright")
            answer.press("Enter")
            expect(hint).to_contain_text("isn’t supported")
            answer.fill("bright")
            answer.press("Enter")
            expect(output).to_contain_text("bright electric piano")
            brief.fill("gentle movement")
            start.click()
            output.get_by_role("button",name="Electric piano",exact=True).click()
            output.get_by_role("button",name="Round and warm").click()
            output.get_by_role("button",name="Other").click()
            for change, mutate in [
                    (lambda d: dict(d,answers=d["answers"][:1]), lambda r: None),
                    (lambda d: d, lambda r: r["accepted"].reverse()),
                    (lambda d: d, lambda r: r.update(accepted=["ep","warm","width"]))]:
                swaps.append((change, mutate))
                answer.fill("vibrato")
                answer.press("Enter")
                expect(hint).to_contain_text("Sketch unavailable")
                expect(output.locator("strong")).to_have_count(0)
            # Keep the authentic request digest AND accepted answer unchanged.
            for original, swapped in [("EP", "bright piano"), ("piano", "bright EP")]:
                brief.fill(original)
                start.click()
                output.get_by_role("button", name="Other").click()
                swaps.append((lambda d: d, lambda r: r.update(parts=ask(swapped)["parts"])))
                answer.fill("bright")
                answer.press("Enter")
                expect(hint).to_contain_text("Sketch unavailable")
                expect(output.locator("strong,button:has-text('Replace description')")).to_have_count(0)
                expect(answer).to_have_value("bright")
                expect(brief).to_have_value(original)

            layered = "glassy EP with a pad, soft attack, long release, chorus, space, wheel vibrato"
            for original, mutate in [
                    (layered, lambda r: r["parts"].pop()),
                    (layered, lambda r: r["parts"][1].update(part=2)),
                    (layered, lambda r: r["parts"][1].update(backing=False)),
                    (layered, lambda r: r["parts"][1]["steps"].append(r["parts"][0]["steps"][1])),
                    (layered, lambda r: r["parts"][0]["steps"][0].update(check="Gain verified")),
                    (layered, lambda r: r["parts"][0]["steps"][1].update(level=80)),
                    (layered, lambda r: r["parts"][0].update(volume=65)),
                    ("warm piano", lambda r: r.update(parts=ask("bright piano")["parts"])),
                    ("warm EP with vibrato", lambda r: r.update(parts=ask("warm EP with chorus")["parts"])),
                    ("warm piano", lambda r: r.update(parts=ask("warm piano with space")["parts"])),
                    ("bright and warm EP", lambda r: r.update(choices=[["warm","Bright"],["bright","Warm"]])),
                    *[(text, lambda r: r.update(ask("bright EP with space"))) for text in
                      ("bright EP without reverb", "bright EP with no chorus", "bright EP with level 65",
                       "bright EP with control brightness and wheel vibrato")],
                    *[(layered, lambda r, i=i: r["parts"][0]["steps"].pop(i)) for i in range(1, 7)]]:
                brief.fill(original)
                swaps.append((lambda d: d, mutate))
                start.click()
                expect(page.locator("#sketch-message")).to_contain_text("Sketch unavailable")
                expect(output).to_be_empty()
                expect(brief).to_have_value(original)
            start.click()
            expect(output.locator("strong")).to_have_count(2)
            self.assertFalse(bad or swaps)
            browser.close()

    def test_api(self):
        good = b'{"brief":"glassy EP","answers":[]}'
        self.assertEqual(json.loads(self.post(good,200)),
                         dict(ask("glassy EP"), request_sha256=sha256(good).hexdigest()))
        self.post(good,403,Host="bad.invalid")
        self.post(good,403,Origin="https://bad.invalid")
        self.post(good,415,**{"Content-Type":"text/plain"})
        for raw in [b'x'*1025, b'[]', b'{"brief":"EP","brief":"pad","answers":[]}',
                    b'{"brief":"EP","answers":[null]}', b'{"brief":"EP","answers":[],"source":"file"}']:
            self.post(raw)

    @unittest.skipUnless(os.getenv("CHROMIUM_PATH"), "Requires local Chromium")
    def test_designer(self):
        from playwright.sync_api import sync_playwright, expect
        import test_designer_velvet as velvet
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"])
            page = browser.new_page(viewport={"width":390, "height":844})
            posts, bad = [], []
            page.on("pageerror", lambda e:bad.append(str(e)))
            page.on("download", lambda e:bad.append("download"))

            def route(r):
                req = r.request
                if not req.url.startswith(self.url+"/"):
                    bad.append(req.url)
                    return r.abort()
                if req.method == "POST":
                    posts.append((req.url, req.post_data))
                r.continue_()

            page.route("**/*",route)
            page.route("**/designer_velvet.js",lambda r:r.fulfill(body=velvet.synthetic(),content_type="text/javascript"))
            page.goto(self.url)
            page.click('[data-view="designer"]')
            field = page.locator("#sources-brief")
            button = page.locator("#sketch-start")
            out = page.locator("#sketch-output")
            status = page.locator('#sketch-message')
            use = page.locator("#sources-use")
            field.fill("Glassy EP with a soft attack, longer release and gentle movement")
            self.assertFalse(posts)
            button.click()
            expect(status).to_contain_text("movement")
            out.get_by_text("A wider shimmer").click()
            expect(out).to_contain_text("FM-X")
            expect(out).to_contain_text("linger")
            expect(out).to_contain_text("Other Parts can share these effects")
            expect(use).to_be_disabled()
            self.assertTrue(out.evaluate("e=>e.scrollWidth<=e.clientWidth+1"))
            field.fill("warm and bright EP")
            expect(out).to_be_empty()
            button.click()
            out.get_by_text("Clear and glassy").click()
            out.get_by_role("button",name="Replace description",exact=False).click()
            expect(field).to_have_value("Brighter EP")
            expect(use).to_be_disabled()
            expect(out).to_be_empty()
            field.fill("like a song with a delay")
            button.click()
            expect(status).to_contain_text("whole request")
            expect(field).to_have_value("like a song with a delay")
            field.fill("warm EP with a dreamy pad")
            button.click()
            expect(out).to_contain_text("Suggested backing")
            page.locator("#sources-files").set_input_files(dict(name="private.vstpreset",
                mimeType="application/octet-stream",buffer=velvet.ORIGINAL))
            expect(out).to_be_empty()
            field.fill("Mellow EP with a big hall")
            expect(use).to_be_enabled()
            button.click()
            expect(out).to_contain_text("Part 1")
            use.click()
            expect(page.locator("#velvet-ack")).not_to_be_checked()
            expect(page.locator("#velvet-download")).to_be_disabled()
            page.locator("#sources-restart").click()
            expect(status).to_be_empty()
            field.fill("bright piano")
            with page.expect_request("**"+URL):
                button.click()
            field.fill("warm pad")
            expect(status).to_be_empty()
            button.click()
            expect(out).to_contain_text("warm pad")
            page.click('[data-view="home"]')
            expect(out).to_be_empty()
            self.assertTrue(posts)
            for url, data in posts:
                self.assertEqual(url,self.url+URL)
                self.assertEqual(set(json.loads(data)), {"brief","answers"})
                self.assertNotIn("private",data)
            self.assertFalse(bad)
            browser.close()
