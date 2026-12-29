# FILE: experiments/dusk_web.py
"""One local Dusk Glass review per page. Keep only short-lived hashes."""
import json
import re
import secrets
from threading import Lock
from time import monotonic

from . import dusk_glass as dg
from .ax_op1 import digest, require

_LOCK = Lock()
_PENDING = {}
# Action (A = authorized, auditioned review, D = approved download, X = cancel),
# 32-byte page ID, 32-byte ticket, exact ASCII brief, fixed-size host and pad.
HEADER = 65
PAIR = 25448 + 15408
BRIEF = re.compile(rb"(?:(?:create|make|give me|i want) )?(?:a )?warm (?:electric piano|ep) "
                   rb"(?:with|and) (?:an )?atmospheric pad[.]?")


def process(body, origin):
    action, page, ticket = body[:1], body[1:33], body[33:HEADER]
    require(len(page) == len(ticket) == 32 and page != bytes(32), "Invalid page.")
    key = origin, page
    with _LOCK:
        now = monotonic()
        if action == b"A":
            require(ticket == bytes(32), "Unexpected ticket.")
            _PENDING.pop(key, None)
        else:
            prior = _PENDING.get(key)
            require(action in (b"D", b"X") and prior and prior[0] == ticket and prior[1] > now,
                    "Expired or invalid review.")
            del _PENDING[key]
            if action == b"X":
                require(len(body) == HEADER, "Unexpected payload.")
                return {}
            require(prior[2] == digest(body[HEADER:]), "Review changed.")
        require(1 <= len(body)-HEADER-PAIR <= 96, "Invalid length.")
        brief = body[HEADER:-PAIR]
        require(all(32 <= n <= 126 for n in brief) and
                BRIEF.fullmatch(b" ".join(brief.lower().split())), "Unsupported description.")
        host, pad = body[-PAIR:-15408], body[-15408:]
        result = dg.assemble(host, pad)
        require(len(result) == 22320 and digest(result) == dg.CANONICAL, "Wrong draft.")
        if action == b"D":
            return result
        if len(_PENDING) >= 64:
            del _PENDING[next(iter(_PENDING))]
        token = secrets.token_bytes(32)
        _PENDING[key] = token, now + 300, digest(body[HEADER:])
        return dict(ticket=token.hex(), host=digest(host), pad=digest(pad),
                    brief=digest(brief), output=dg.CANONICAL)


def handle(handler):
    h = handler.headers
    if (handler.client_address[0] != "127.0.0.1" or
            any(len(h.get_all(k, [])) != 1 for k in ("Host", "Origin"))):
        handler.send_error(403)
        return
    sizes = h.get_all("Content-Length", [])
    require(h.get_all("Content-Type") == ["application/octet-stream"]
            and "Transfer-Encoding" not in h and "Content-Encoding" not in h
            and len(sizes) == 1 and re.fullmatch("[1-9][0-9]{1,4}", sizes[0])
            and (int(sizes[0]) == HEADER or 1 <= int(sizes[0])-HEADER-PAIR <= 96),
            "Invalid Dusk Glass request.")
    body = handler.bounded_body(int(sizes[0]))
    if body is None:
        return
    result = process(body, h["Origin"])
    if isinstance(result, bytes):
        handler.reply(200, result, "application/octet-stream")
    else:
        handler.reply(200, json.dumps(result).encode(), "application/json")
