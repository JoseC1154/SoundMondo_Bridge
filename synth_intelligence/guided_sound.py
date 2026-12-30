# FILE: synth_intelligence/guided_sound.py
"""Read-only, source-free translation of short musical descriptions."""
import json
import re

from . import fields, require, semantic_plan

# Consume complete phrases, longest first. Never infer intent from a substring.
_TERMS = {
    "ep": "electric piano|ep|electric keys",
    "piano": "piano|keys|acoustic piano|grand piano",
    "pad": "pad|synth pad",
    "layer": ("ep and pad|ep and a pad|layered ep with a pad|layered ep and a pad|"
              "ep pad|layered ep and pad|ep with a pad|ep with pad|ep with an atmospheric pad|"
              "ep with a dreamy pad|ep with a soft pad|ep with an airy pad|ep with a pad underneath|"
              "ep over a pad|ep layered with a pad|ep with a pad behind it|ep with a pad under it|ep with a lush pad|ep with an atmospheric pad underneath"),
    "warm": "warm|warmer|round|rounder|mellow|smooth|less bright|little warmer",
    "bright": "bright|brighter|glassy|sparkling|clear|shimmering|more bite",
    "softer": "soft attack|softer attack|gentle attack|soft onset|softer touch|starts softly|comes in gently|gentle onset|softer tine attack|softer start|soft start|soften the attack|fade in gently|fades in gently",
    "sharper": "sharp attack|sharper attack|crisp attack|snappy attack",
    "longer": "long release|longer release|long tail|longer tail|linger|lingers|ring|rings out longer|ring out a little longer|fades slowly|ring out longer|rings longer|ring longer|linger after i lift the keys",
    "shorter": "short release|shorter release|short tail|shorter tail",
    "space": "space|more space|little more space|room|more room|spacious|airy|big hall|spacious hall|hall|reverb|more reverb",
    "movement": "gentle movement|some movement|little movement|bit of movement|subtle movement|movement",
    "pitch": "gentle vibrato|vibrato|subtle vibrato",
    "width": "chorus|gentle shimmer|soft shimmer",
    "expression": "expressive controller|expressive control|expressive|more expression|more expressive|expressive controls",
    "wheel": "wheel vibrato|vibrato on the wheel|vibrato on the mod wheel",
    "color": "control brightness|brightness on the super knob|open up as i turn the knob",
}
_WORDS = {p: k for k, phrases in _TERMS.items() for p in phrases.split("|")}
_TOKEN = re.compile(r"(?:" + "|".join(map(re.escape, sorted(_WORDS, key=len, reverse=True))) + r")\b")
_QUESTIONS = {
    "instrument": ("Which sound should lead?", ["ep", "piano", "pad", "layer"]),
    "tone": ("Should the main sound feel rounded or have a glassy edge?", ["warm", "bright"]),
    "attack": ("How should each note start?", ["softer", "sharper"]),
    "release": ("How quickly should the note fade after key-up?", ["shorter", "longer"]),
    "motion": ("What kind of movement do you hear?", ["pitch", "width", "both"]),
    "control": ("What would you like to shape while playing?", ["wheel", "color"]),
}
_LABELS = dict(ep="Electric piano", piano="Piano", pad="Pad", layer="EP over a pad",
               warm="Round and warm", bright="Clear and glassy", softer="Gentle start",
               sharper="Crisp start", shorter="Damp quickly", longer="Let it linger",
               pitch="Gentle pitch sway", width="A wider shimmer",
               both="Both · pitch sway and shimmer", wheel="Bring in vibrato", color="Open up the tone")


_OTHER = {
    "ep": ("electric piano", "electric keys", "ep"),
    "piano": ("piano", "acoustic piano", "grand", "grand piano", "piano alone"),
    "pad": ("pad", "synth pad", "pad alone"),
    "layer": ("ep over a pad", "electric piano and pad",
              "electric piano with a pad", "ep and pad", "layered ep"),
    "warm": ("warmer", "rounder", "less bright", "more mellow", "darker", "softer tone"),
    "bright": ("more sparkle", "more bite", "more edge", "brighter", "glassier", "more clarity"),
    "softer": ("gentle", "ease in", "fade in", "softer", "gentler", "soft", "smooth start"),
    "sharper": ("crisp", "sharp", "snappier", "punchier", "quick start", "more bite"),
    "longer": ("ring out", "let it ring", "longer", "long", "hang in the air", "fade slowly"),
    "shorter": ("shorter", "short", "stop quickly", "cut it short", "damp quickly"),
    "pitch": ("pitch", "pitch sway", "gentle wobble", "subtle pitch wobble", "pitch movement",
              "slight vibrato", "wobble", "wavering pitch", "gentle pitch sway", "make it wobble", "let the pitch sway"),
    "width": ("shimmer", "wider", "more width", "stereo width", "wider shimmer",
              "make it wider", "spread it out", "wider stereo sound", "wider shimmer", "wide stereo shimmer", "stereo spread"),
    "wheel": ("wheel", "mod wheel", "vibrato", "pitch sway", "pitch", "bring in vibrato"),
    "color": ("brightness", "tone", "super knob", "open up the tone", "make it brighter"),
}


def _meaning(reply, options):
    """Match an entire answer in the active question only. No keyword guessing."""
    text = " ".join(reply.replace("’", "'").strip().lower().split()).rstrip(".!")
    text = re.sub(r"^(?:i mean|i'd like|i want|give me|please) ", "", text)
    text = re.sub(r",? please$", "", text)

    def single(word):
        word = re.sub(r"^(?:a little|a bit of|a|an|the) ", "", word)
        return next((k for k in options if k != "both" and
                     (word in _OTHER[k] or word == _LABELS[k].lower() or _WORDS.get(word) == k)), None)

    if "both" in options:
        if text in ("both", "both of them", "both together", "both please"):
            return "both"
        pair = re.split(r" (?:and|plus|\+) ", text.removeprefix("both "))
        if len(pair) == 2 and set(map(single, pair)) == {"width", "pitch"}:
            return "both"
    return single(text)


def _summary(goals):
    labels = dict(ep="EP", piano="Acoustic keys", pad="Pad sound", layer="EP and pad",
                  warm="Warm tone", bright="Bright tone", softer="Soft attack", sharper="Sharp attack",
                  shorter="Short release", longer="Long release", pitch="Vibrato", width="Chorus",
                  wheel="Wheel vibrato", color="Brightness control", movement="Movement",
                  expression="Expression", space="More space")
    return " · ".join(title for k, title in labels.items() if k in goals and
                      not (k == "movement" and goals & {"pitch", "width"}) and
                      not (k == "expression" and goals & {"wheel", "color"}))


def _parse(brief):
    text = " ".join(brief.replace("’", "'").lower().split()).rstrip(".?!")
    text = re.sub(r"^(?:please |could you |can you )", "", text)
    text = re.sub(r"^(?:make me|make it|make|create|give me|give it|i want|i'd like|i would like|i'd love|let it|add) ", "", text)
    text = re.sub(r",? please$", "", text)
    text = re.sub(r"\belectric piano\b", "ep", text)
    text = text.replace("ep/pad", "ep and pad").replace("ep + pad", "ep and pad")
    text = re.sub(r"^(?:an?|the) ", "", text)
    text = re.sub(r"^something ", "", text)
    result = []
    while text:
        match = _TOKEN.match(text)
        if not match:
            return None
        result.append(_WORDS[match.group()])
        text = text[match.end():]
        if text:
            join = re.match(r"(?:, *| +)(?:(?:and|with|that|plus) )?(?:(?:a|an|some) )?", text)
            if not join or join.end() == len(text):
                return None
            text = text[join.end():]
    return result or None


def guide(request):
    fields(request, "brief answers", "Sound sketch")
    brief, answers = request["brief"], request["answers"]
    require(type(brief) is str and 1 <= len(brief) <= 180 and
            all(32 <= ord(c) <= 126 or c == "’" for c in brief), "Use a short description.")
    require(type(answers) is list and len(answers) <= len(_QUESTIONS), "Invalid answers.")
    tokens = _parse(brief)
    base = dict(schema="sound-sketch/1", sound_created=False)
    if not tokens or sum(t in ("piano", "pad", "layer", "ep") for t in tokens) > 1:
        require(not answers, "Unexpected answers.")
        return dict(base, status="unsupported")

    # Replay decisions in order. Only the last answer may be free text.
    goals = set(tokens)
    accepted = []
    for key, (question, options) in _QUESTIONS.items():
        picks = goals.intersection(options)
        if len(picks) == 1 or (key == "motion" and picks == {"pitch", "width"}):
            continue
        if not picks and key not in ("instrument", "tone") and not (
                (key == "motion" and "movement" in goals) or
                (key == "control" and "expression" in goals)):
            continue
        if len(accepted) == len(answers):
            if len(picks) > 1:
                question = "These directions conflict. " + question
            return dict(base, status="clarify", question=question, topic=key,
                        understood=_summary(goals), accepted=accepted,
                        choices=[[v, _LABELS[v]] for v in options])
        value = answers[len(accepted)]
        if type(value) is dict:
            fields(value, "topic other", "Clarification")
            reply = value["other"]
            require(value["topic"] == key and len(accepted)+1 == len(answers) and
                    type(reply) is str and 1 <= len(reply) <= 80 and reply.strip() and
                    all(32 <= ord(c) <= 126 or c == "’" for c in reply), "Invalid clarification.")
            value = _meaning(reply, options)
            if value is None:
                return dict(base, status="unresolved", topic=key, accepted=accepted)
        require(type(value) is str and value in options, "Answer does not match this question.")
        goals.difference_update(options)
        goals.update(("pitch", "width") if value == "both" else (value,))
        accepted.append(value)
    require(len(accepted) == len(answers), "Unexpected answers.")
    instrument = next(k for k in _QUESTIONS["instrument"][1] if k in goals)
    tone = "warm" if "warm" in goals else "bright"
    control = ("wheel_vibrato" if "wheel" in goals else
               "super_knob_brightness" if "color" in goals else "unchanged")
    effects = [v for k, v in (("space", "reverb"), ("width", "chorus")) if k in goals]
    parts = []

    def voice(name, engine, number, backing=False):
        # CQ requires both envelope directions. Omit unrequested steps from
        # the public projection, including their dependent listening checks.
        req = dict(schema="tone-request/1", model="MONTAGE M", part=number, engine=engine,
                   brief=("warm" if backing else tone) + " " + name,
                   attack="sharper" if "sharper" in goals else "softer",
                   release="shorter" if "shorter" in goals else "longer",
                   effects=[] if backing else effects, controller="unchanged" if backing else control,
                   modulation="vibrato" if not backing and goals & {"pitch", "wheel"} else "unchanged")
        plan = semantic_plan.plan(json.dumps(req).encode())
        require(plan["status"] == "proposed" and not plan["sound_created"] and
                not any(plan[k+"_authorized"] for k in ("write", "sync", "export")), "Plan unavailable.")
        steps = []
        for i, step in enumerate(plan["steps"]):
            if i in (1, 2) and (backing or step["goal"].split()[0] not in goals):
                continue
            steps.append(dict(goal=step["goal"], check=step["review"]))
        parts.append(dict(part=plan["part"], engine=plan["engine"], backing=backing, steps=steps))

    # Suggested slots follow the reference layouts (CFX/Dusk EP 2,
    # single hall EP 1). A descriptive plan never identifies a preset.
    if instrument in ("layer", "ep"):
        voice("electric piano", "FM-X", 1 if instrument == "ep" and "space" in goals else 2)
        if instrument == "layer":
            voice("pad", "AWM2", 1, True)
    else:
        voice(instrument, "AWM2", 1)
    return dict(base, status="proposed", parts=parts, accepted=accepted)
