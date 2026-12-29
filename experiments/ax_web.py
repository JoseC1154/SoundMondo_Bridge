# FILE: experiments/ax_web.py
"""Local, stateless file checks with short-lived per-page review tickets."""
import json
import secrets
from threading import Lock
from time import monotonic
from . import ax_op1 as ax

_PENDING = {}
_LOCK = Lock()
# Operation byte, random page nonce, random review ticket (zeros for review).
HEADER = 65
SONG_SIZE = 48663


def process(body, origin):
    action, nonce, ticket = body[:1], body[1:33], body[33:HEADER]
    data = body[HEADER:]
    ax.require(len(nonce) == len(ticket) == 32 and nonce != bytes(32), "Invalid session.")
    key = (origin, nonce)
    with _LOCK:
        now = monotonic()
        previous = _PENDING.get(key)
        if action in (b"R", b"W", b"B"):
            recipe = action
            ax.require(ticket == bytes(32), "Unexpected review ticket.")
        else:
            ax.require(action in (b"D", b"X") and previous and previous[0] == ticket
                       and previous[2] > now, "Review expired or used. Review again.")
            del _PENDING[key]
            if action == b"X":
                ax.require(not data, "Unexpected bytes.")
                return {}
            recipe = previous[3]
            ax.require(previous[1] == ax.digest(data), "File changed. Review again.")
        ax.require(len(data) in (ax.SIZE, SONG_SIZE), "Unsupported source size.")
        source, fingerprint = ax.unpack(data, len(data) == SONG_SIZE)
        result = ax.candidate(source, recipe)
        if action == b"D":
            return result
        if len(_PENDING) >= 64:
            del _PENDING[next(iter(_PENDING))]
        token = secrets.token_bytes(32)
        _PENDING[key] = (token, fingerprint, now + 300, recipe)
        return dict(ticket=token.hex(), source=fingerprint, baseline=ax.BASE,
                    output=ax.digest(result), offset=ax.OFFSET, before=70, after=result[ax.OFFSET])


def handle(handler):
    h = handler.headers
    if (handler.client_address[0] != "127.0.0.1" or
            any(len(h.get_all(k, [])) != 1 for k in ("Host", "Origin"))):
        handler.send_error(403)
        return
    lengths = h.get_all("Content-Length", [])
    ax.require(h.get_all("Content-Type") == ["application/octet-stream"]
               and "Transfer-Encoding" not in h and "Content-Encoding" not in h
               and len(lengths) == 1 and lengths[0] in
               {str(HEADER + n) for n in (0, ax.SIZE, SONG_SIZE)}, "Invalid OP1 request.")
    body = handler.bounded_body(int(lengths[0]))
    if body is None:
        return
    response = process(body, h["Origin"])
    if isinstance(response, bytes):
        handler.reply(200, response, "application/octet-stream")
    else:
        handler.reply(200, json.dumps(response).encode(), "application/json")
