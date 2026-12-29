# FILE: experiments/esp_balance/web.py
"""Loopback byte transport. Only short-lived one-use review digests persist in memory."""
import json
import secrets
from threading import Lock
from time import monotonic

from experiments.role_blend.blend import _unique, _require
from . import study

MAX_BODY = study.LIMIT + 4100
_lock = Lock()
_pending = {}


def process(body):
    size = int.from_bytes(body[:4],"big")
    _require(0 < size <= 4096 and 112 < len(body)-size-4 <= study.LIMIT, "Invalid ESP request length")
    try:
        req = json.loads(body[4:4+size].decode("utf8"),object_pairs_hook=_unique)
    except (ValueError,RecursionError):
        raise ValueError("Invalid ESP request JSON.") from None
    data = body[4+size:]
    _require(type(req) is dict and req.get("source")==study.digest(data), "File changed. Inspect again.")
    fields = {"action","source"}
    if req.get("action")=="inspect" and set(req)==fields:
        return study.inspect(data)
    fields.add("intent")
    if req.get("action")=="review" and set(req)==fields:
        report,_ = study.review(data,req["intent"])
        ticket = secrets.token_hex(32)
        with _lock:
            if len(_pending)>=64:
                del _pending[next(iter(_pending))]
            _pending[ticket] = (report["review_sha256"],monotonic()+300)
        return dict(report=report,ticket=ticket)
    _require(set(req)==fields|{"ticket","acknowledge"} and req.get("action")=="download"
             and type(req["ticket"]) is str, "Invalid ESP action")
    with _lock:
        key,expiry = _pending.pop(req["ticket"],(None,0))
    _require(key and key==req["acknowledge"] and monotonic()<expiry,"Review expired or used. Review again.")
    report,draft = study.review(data,req["intent"])
    _require(report["review_sha256"]==key,"Balance changed. Review again.")
    return draft
