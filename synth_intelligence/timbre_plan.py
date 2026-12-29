# FILE: synth_intelligence/timbre_plan.py
"""Offline, descriptive EP design and listening plan. No asset inputs."""
import re

from experiments.ax_op1 import BASE, EXPECTED, OFFSET, SONG

# Musical intentions only. First option in each row is the default design.
_GOALS = {
    "tone": {
        "warm": "Round body at soft touch. Allow a short tine edge at forte without metallic glare.",
        "bright": "Clear tine at medium touch. Keep a pitched body under the transient.",
    },
    "attack": {
        "soft attack": "Keep the key strike prompt but round the leading edge. Avoid a late swell.",
        "crisp attack": "Separate repeated strikes clearly without a click.",
    },
    "decay": {
        "natural decay": "Let the tine recede before the body. Retain pitch through a held chord.",
        "short decay": "Let the strike settle quickly into a quieter pitched body.",
    },
    "release": {
        "short release": "Damp promptly at key up without a hard cut. Check pedal lift.",
        "long release": "Let key-up tails overlap gently. Check harmony changes for masking.",
    },
    "dynamics": {
        "expressive": "Soft touch keeps body. Firmer touch brings out bite progressively without jumps.",
        "even dynamics": "Keep tone even across touches while preserving level response.",
    },
    "layers": {
        "solo": "Start with the FM-X EP alone. Check the solo in the editor before judging the blend.",
        "grand layer": "Keep the EP in front. Introduce grand only for definition after solo checks.",
        "pad layer": "Add a slow pad behind sustained notes only after the EP stands alone. No qualified pad assembly.",
    },
    "effects": {
        "dry": "Judge dry first. Check for inherited modulation and reverb tails.",
        "subtle chorus": "Compare shallow chorus against dry. Check mono focus and pitch stability.",
        "room reverb": "Try short room ambience after dry checks. Keep chord changes distinct.",
    },
    "controllers": {
        "sustain": "Pedal holds the body and releases cleanly. Check polarity and pedal-up tails.",
        "gentle vibrato": "Pedal sustains. Wheel adds gentle vibrato from a still rest position.",
    },
}


def _interpret(text):
    if type(text) is not str or not 1 <= len(text) <= 160 or not re.fullmatch("[A-Za-z ,.-]+", text):
        raise ValueError("Use a short English timbre description only.")
    words = " ".join(text.lower().strip().removesuffix(".").replace(",", " ").split())
    # Consume entire phrases. Unknown constraints and negations block the route.
    choices = {}
    tokens = {label: key for key, options in _GOALS.items() for label in options}
    tokens.update({"electric piano": "instrument", "ep": "instrument", "fm-x ep": "instrument",
                   "romantic ballad": "style", "ballad": "style", "romantic": "style"})
    if words.startswith("a "):
        words = words[2:]
    while words:
        if choices and words.startswith(("and ", "with ")):
            words = words.split(" ", 1)[1]
        for label in sorted(tokens, key=len, reverse=True):
            if words == label or words.startswith(label + " "):
                key = tokens[label]
                if key in choices:
                    return None
                choices[key] = label
                words = words[len(label):].strip()
                break
        else:
            return None
    return choices if "instrument" in choices else None


def _features(summary):
    if summary is None:
        return None
    fields = {"authorized", "isolated", "quiet", "rails", "rate", "centroid", "rise", "fade"}
    if (type(summary) is not dict or set(summary) != fields or summary["authorized"] is not True
            or summary["isolated"] is not True or summary["quiet"] is not False
            or type(summary["rails"]) is not int or summary["rails"] != 0
            or type(summary["rate"]) is not int or summary["rate"] not in (44100, 48000)):
        raise ValueError("Require authorized isolated, usable reference features.")
    hz, rise, fade = (summary[k] for k in ("centroid", "rise", "fade"))
    if type(hz) not in (int, float) or not 0 < hz <= summary["rate"] / 2:
        raise ValueError("Invalid centroid.")
    # reference_worker.js edge(): each measured edge needs three quiet
    # blocks, even for a zero-ms crossing. Both edges can share one peak.
    measured = [x for x in (rise, fade) if x is not None]
    if any(type(x) is not int or x < 0 or x % 10 for x in measured):
        raise ValueError("Invalid 10 ms timing summary.")
    if 3 * len(measured) + sum(measured) // 10 + 1 > 1200:
        raise ValueError("Timing exceeds the inspector window including quiet margins.")
    return dict(rate_hz=summary["rate"], centroid_hz=hz, rise_ms=rise, fade_ms=fade)


def plan(text, *, reference=None):
    """Return a fresh display-only plan. Never interpret a title as audio evidence."""
    ref = _features(reference)
    choices = _interpret(text)
    result = dict(schema="ep-design/1", sound_created=False, match_verified=False)
    if not choices:
        return dict(result, status="clarify", question=(
            "Describe the electric piano itself, including its strike, tail and touch. "
            "Use one option per category. A recording name alone gives no sound evidence."))
    goals = {}
    for key, options in _GOALS.items():
        label = choices.get(key, next(iter(options)))
        goals[key] = dict(choice=label, requested=key in choices, listen_for=options[label])
    if "style" in choices:
        goals["phrasing"] = dict(choice=choices["style"], requested=True,
                                 listen_for="Carry a soft upper voice over sustained chords without wash.")
    checks = [
        "Compare the same isolated EP register, velocity, duration, pedal and effects at matched listening level.",
        "Check soft, medium and firm attacks across low, middle and high keys. Record peaks and chord headroom.",
        "Audit inherited Common and Part routes, labels, Scenes and Super Knob extremes for unintended gain or tone changes.",
        "Repeat dry and in context. Keep the original if the variant loses touch, body or clarity.",
    ]
    if ref:
        checks.append(f"Compare centroid against {ref['centroid_hz']} Hz on the same note and window. "
                      "If higher, listen for excess bite. If lower, check for lost articulation.")
        for key, edge in (("rise_ms", "strike"), ("fade_ms", "tail")):
            value = ref[key]
            if value is None:
                checks.append(f"Missing {edge} timing. Repeat with quiet margins before judging it.")
            else:
                timing = "within one 10 ms block" if value == 0 else f"{value} ms"
                checks.append(f"Compare the {edge} against {timing} using the same thresholds. "
                              "Check whether a difference follows the dry envelope or the effects.")
    checks.extend([
        "Trace OP1 through the algorithm before further edits. For a carrier compare body and output. "
        "For a modulator compare the balance of upper partials through the decay. Check both if mixed.",
        "If the strike is harsh only at firm touch, inspect operator velocity response before changing the whole envelope. "
        "If the tail blurs only with effects on, compare the returns before shortening release.",
    ])
    route = dict(
        source="CFX + FM EP, Part 2 FM-X in the complete AX A Baseline Performance",
        preset_sha256=BASE, song_sha256=SONG, trial_sha256=EXPECTED,
        verified=f"Standalone VST3 preset byte {OFFSET} (zero-based), OP1 Level 70 to 71 only. "
                 "OP2 stays at 90. Studio One recall verified.",
        procedure=[
            "Use only the authorized exact original in local Designer, Change an existing Performance, MONTAGE M.",
            "Review OP1 change and independently confirm a separate preset download. Stop on any mismatch.",
            "In a separate Studio One song load the preset into ESP VST3. Compare Part 2 solo against the baseline.",
            "Keep further manual edits as new revisions. Recheck the full Performance after solo testing.",
        ])
    blockers = [
        "Source availability and live playability are unchecked. This trial preserves the other Parts.",
        "OP1 carrier or modulator contribution and audible direction require graph review and listening.",
        "Envelope rates, touch curves, FX and controller goals have no qualified writer here.",
        "No standalone Part extraction, hardware transfer or inferred match. Reference features cannot identify synthesis settings.",
    ]
    if choices.get("layers") == "pad layer":
        blockers.append("A separate authorized pad and a verified integration path are required.")
    if choices.get("attack") == "soft attack":
        result["alternative"] = (
            "Only for an independently playable single-Part MODX AWM2 EP. Use Designer, Single playable Part, "
            "MONTAGE M, 'soften the keyboard attack'. Eligible rising Element attacks gain four raw time steps. "
            "Review inherited assignments and possible Common Portamento change. This cannot edit the FM-X source.")
    return dict(result, status="listening-plan", goals=goals, reference=ref,
                comparison=checks, audition_route=route, blockers=blockers)
