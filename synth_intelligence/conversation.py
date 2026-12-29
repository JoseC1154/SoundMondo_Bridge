# FILE: synth_intelligence/conversation.py
"""Single-turn disclosure and bounded local proposals. Mock bytes only."""
from hashlib import sha256
import re
from secrets import token_hex
from threading import Lock
from time import monotonic

from . import planner_contract as bi, timbre_plan
from . import require

_MODEL = "MONTAGE M"
_TTL = 300
_FOLLOW = {"make it warmer": "warmer", "make it rounder": "warmer",
           "make it brighter": "brighter", "give it more bite": "brighter"}
_QUESTION = "Which tone and layers do you want? Try warm electric piano or bright keys with soft pad."


def _classify(text, context):
    require(type(text) is str and 1 <= len(text) <= 96 and re.fullmatch("[A-Za-z ,.-]+", text),
            "Use a short musical description only.")
    words = " ".join(text.lower().strip().removesuffix(".").split())
    for prefix in ("please ", "i want ", "give me ", "can you "):
        if words.startswith(prefix):
            words = words[len(prefix):]
            break
    if words in _FOLLOW:
        require(context in ("warmer", "brighter"), "Review an electric piano direction first.")
        return words, _FOLLOW[words], context
    words = words.removeprefix("a ")
    match = re.fullmatch(r"(warm|bright|warmer|brighter|rounder|less bright) (ep|electric piano)", words)
    if match:
        return words, "brighter" if match[1] in ("bright", "brighter") else "warmer", None
    for scope in ("performance", "part"):
        try:
            bi._proposal(dict(schema="planner-request/1", scope=scope, model=_MODEL, text=words))
        except ValueError:
            continue
        return words, scope, None
    choices = timbre_plan._interpret(words)
    if choices:
        return words, "listen" if len(choices) > 1 else "clarify", None
    raise ValueError(_QUESTION)


def _local_result(text, option):
    if option == "clarify":
        return dict(status="clarify", question=_QUESTION)
    if option in ("warmer", "brighter"):
        return dict(status="proposal", direction=option,
                    qualification="Only the exact reviewed CFX + FM EP original in Designer. "
                                  "Compare from baseline, never stack variants. Separate review required.")
    if option == "listen":
        sketch = timbre_plan.plan(text)
        require(sketch["status"] == "listening-plan", "Unsupported listening brief.")
        # BS projection excludes source fingerprints, recipe instructions and defaults.
        return dict(status="listening-plan", goals=[
            dict(choice=g["choice"], listen_for=g["listen_for"])
            for g in sketch["goals"].values() if g["requested"]])
    raw = bi.prepare(scope=option, text=text, model=_MODEL, authorized=True)
    intent = bi._proposal(bi._parse(raw, bi.REQUEST_LIMIT))
    # Only the local request enters BI. Never give the mock control of plan fields.
    local = bi._encode(dict(schema="planner-response/1", request_sha256=sha256(raw).hexdigest(),
                            intent=intent))
    return dict(status="plan", plan=bi.accept(raw, local))


class MockTransport:
    """Inject a fixed untrusted reply or echo the advertised proposal in memory."""
    __slots__ = ("_reply",)

    def __init__(self, reply=None):
        require(reply is None or type(reply) is bytes, "Mock reply must be bytes.")
        self._reply = reply

    def exchange(self, outgoing):
        if self._reply is not None:
            return self._reply
        request = bi._parse(outgoing, bi.REQUEST_LIMIT)
        return bi._encode(dict(schema="turn-response/1", turn=request["turn"],
                               choice=request["options"][0]))


class Conversation:
    """One pending turn and at most one local reviewed direction, no transcript."""

    def __init__(self):
        self._lock = Lock()
        self._source = 0
        self._pending = self._context = None

    def reset(self, source_epoch):
        """Advance on every source change, including reselection, or end of session."""
        with self._lock:
            self._pending = self._context = None
            require(type(source_epoch) is int and self._source < source_epoch < 2**63,
                    "Advance the local source epoch.")
            self._source = source_epoch

    def reviewed(self, direction, *, source_epoch):
        """Trusted local BS host notification after successful original review only."""
        with self._lock:
            self._pending = self._context = None
            self._check_source(source_epoch)
            require(source_epoch > 0 and type(direction) is str and direction in ("warmer", "brighter"),
                    "Expected a local reviewed direction.")
            self._context = (direction, monotonic() + _TTL)

    def _check_source(self, epoch):
        require(type(epoch) is int and epoch == self._source, "Stale source.")

    def preview(self, text, *, source_epoch):
        """Typed and final dictated text share this path. Display returned bytes verbatim."""
        with self._lock:
            self._pending = None
            self._check_source(source_epoch)
            now = monotonic()
            prior, self._context = self._context, None
            direction = prior[0] if prior and now < prior[1] else None
            words, option, context = _classify(text, direction)
            message = dict(schema="turn/1", turn=token_hex(16), text=words, model=_MODEL,
                           options=["clarify"] if option == "clarify" else [option, "clarify"])
            deadline = now + _TTL
            if context:
                message["previous_direction"] = context
                deadline = min(deadline, prior[1])
            raw = bi._encode(message)
            require(len(raw) <= bi.REQUEST_LIMIT, "Preview too large.")
            self._pending = (raw, deadline)
            return raw

    def submit(self, preview, transport, *, source_epoch, consent=False):
        """Consume the displayed turn once, including on decline, error or timeout."""
        with self._lock:
            pending, self._pending = self._pending, None
            self._check_source(source_epoch)
            require(pending and type(preview) is bytes and preview == pending[0]
                    and monotonic() < pending[1], "Review a fresh turn.")
            require(consent is True and type(transport) is MockTransport, "Explicit mock consent required.")
            message = bi._parse(preview, bi.REQUEST_LIMIT)
            response = bi._parse(MockTransport.exchange(transport, preview), bi.RESPONSE_LIMIT)
            require(type(response) is dict and set(response) == {"schema", "turn", "choice"}
                    and response["schema"] == "turn-response/1" and response["turn"] == message["turn"]
                    and response["choice"] in message["options"], "Unexpected planner response.")
            result = _local_result(message["text"], response["choice"])
            require(monotonic() < pending[1], "Expired turn.")
            return result
