# FILE: synth_intelligence/planner_contract.py
"""Offline text-only proposal boundary. No provider, transport or execution."""
from hashlib import sha256
import json
import re

from . import MODELS, require, validate
from .brief import draft
from experiments.role_blend.blend import ROLES, _selection

REQUEST_LIMIT = 512
RESPONSE_LIMIT = 1024
MODELS_V1 = ("MONTAGE M", "MODX")
PADS = "make the supporting pads a little quieter, keep the piano as it is"


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate key")
    return result


def _reject(_):
    raise ValueError("Unsupported number")


def _parse(raw, limit):
    require(type(raw) is bytes and 0 < len(raw) <= limit, "Expected bounded JSON bytes")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                          parse_float=_reject, parse_constant=_reject)
    except (ValueError, RecursionError):
        raise ValueError("Invalid planner JSON") from None


def _proposal(request):
    require(type(request) is dict and request.get("schema") == "planner-request/1",
            "Unknown planner request")
    scope, model, text = (request.get(k) for k in ("scope", "model", "text"))
    require(type(model) is str and model in MODELS_V1 and model in MODELS, "Unsupported model")
    require(type(text) is str and 1 <= len(text) <= 96 and text.isascii(), "Invalid brief")
    keys = {"schema", "scope", "model", "text"}
    words = text.lower()
    if scope == "performance":
        require(re.fullmatch(r"(warm|bright) keys with (slow|soft) pad", words),
                "Unsupported Performance brief")
        proposal = {"schema": "performance/1", "brief": words}
    elif scope == "part":
        require(re.fullmatch(r"(warm|bright|soft|slow) (piano|electric piano|pad|strings|bass)", words),
                "Unsupported Part brief")
        proposal = {"schema": "designer-request/1", "scope": "part", "brief": words}
    elif scope == "balance":
        keys.add("roles")
        roles = request.get("roles")
        require(model == "MONTAGE M" and words == PADS and type(roles) is list
                and 2 <= len(roles) <= 8 and all(type(r) is str and r in ROLES for r in roles)
                and "support-pad" in roles and "lead-keys" in roles, "Unsupported role request")
        groups = [{"role": role, "parts": [i for i, r in enumerate(roles, 1) if r == role],
                   "reduce": 4 if role == "support-pad" else 0} for role in dict.fromkeys(roles)]
        proposal = {"schema": "role-proposal/1", "groups": groups}
    else:
        raise ValueError("Unsupported scope")
    require(set(request) == keys, "Unexpected request fields")
    return dict(proposal, model=model)


def prepare(*, scope, model, text, roles=None, authorized=False):
    """Return immutable reviewed JSON bytes only after an explicit local opt-in."""
    require(authorized is True, "Explicit text authorization required")
    require(type(scope) is str, "Invalid scope")
    request = dict(schema="planner-request/1", scope=scope, model=model, text=text)
    if roles is not None:
        request["roles"] = roles
    _proposal(request)
    raw = _encode(request)
    require(len(raw) <= REQUEST_LIMIT, "Request too large")
    return raw


def accept(request_bytes, response_bytes):
    """Use the locally retained request. Return only a rebuilt, inert proposal."""
    request = _parse(request_bytes, REQUEST_LIMIT)
    proposal = _proposal(request)
    require(_encode(request) == request_bytes, "Expected original canonical request")
    response = _parse(response_bytes, RESPONSE_LIMIT)
    expected = {"schema": "planner-response/1", "request_sha256": sha256(request_bytes).hexdigest(),
                "intent": proposal}
    # Exact JSON type comparison, including true versus 1. Never forward returned strings.
    require(_encode(response) == _encode(expected), "Unexpected or stale proposal")
    model = request["model"]
    if request["scope"] == "performance":
        plan = draft(proposal["brief"], model)
        validate(plan)
        return plan
    if request["scope"] == "part":
        from bridge import part_request
        return part_request(dict(scope="part", model=model, brief=proposal["brief"]))

    # The existing grouping validator requires a source even for shape checks.
    # Use only empty test data internally. No real asset or authority is represented.
    count = len(request["roles"])
    empty = sha256(b"").hexdigest()
    shape = dict(schema="role-blend/2", authorized_playable_sha256=empty,
                 current_sha256=empty, groups=proposal["groups"])
    selected = _selection(shape, b"", count)
    require(len(selected) == count, "Incomplete role coverage")
    return proposal
