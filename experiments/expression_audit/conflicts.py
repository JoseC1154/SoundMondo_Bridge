# FILE: experiments/expression_audit/conflicts.py
"""Read-only planning for one inspected Normal Part. No successful write state."""
import json
from hashlib import sha256

from experiments.expression_designer import pressure as dx
from synth_intelligence.inspect_performance import inspect_capture

SCHEMA = "ee-conflicts/1"
LIMIT = 8192


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inventory(snapshot, part):
    """Project the inspector's stored row switches, never infer their destinations."""
    report = inspect_capture(snapshot)
    require(type(part) is int and 1 <= part <= len(report["parts"]), "uninspected Part")
    row = report["parts"][part-1]
    require(report["schema"] == "performance-inspection/1" and
            report["sync_authorized"] is False and row["part"] == part and
            row["engine_family"] in ("AWM2", "FM-X"), "unsupported report")
    return dict(sha256=sha256(snapshot).hexdigest(), part=part, engine=row["engine_family"],
                common_enabled=report["common"]["enabled_controller_rows"],
                part_enabled=row["enabled_controller_rows"])


def bounded(value, maximum):
    require(type(value) is int and 1 <= value <= maximum, "invalid slot or knob")


def decode(raw):
    require(type(raw) is bytes and len(raw) <= LIMIT, "expected up to 8192 bytes")
    try:
        return json.loads(raw.decode("utf8"), object_pairs_hook=dx.unique)
    except (ValueError, RecursionError):
        raise ValueError("invalid JSON or duplicate field") from None


def audit(snapshot, raw):
    """Compare proposed inventory with a fresh inspection of caller-selected bytes."""
    request = decode(raw)
    dx.fields(request, "schema inventory intent")
    require(request["schema"] == SCHEMA, "unknown schema")
    plan = request["intent"]
    dx.fields(plan, "sha256 part engine routes preserve")
    current = inventory(snapshot, plan["part"])
    require(all(plan[k] == current[k] for k in ("sha256", "engine")), "stale intent")
    # Strict comparison includes list order, missing fields, booleans vs integers.
    try:
        matches = json.dumps(request["inventory"], sort_keys=True) == json.dumps(current, sort_keys=True)
    except RecursionError:
        matches = False
    require(matches, "stale or incomplete inventory")
    engine = current["engine"]
    allowed = dx.PART | dx.ENGINES[engine]
    # Additional inherited observations are vetoes only, never evidence of vacancy.
    keep = plan["preserve"]
    limits = dict(targets=None, common_slots=32, part_slots=32, key_slots=4,
                  common_knobs=8, part_knobs=8)
    dx.fields(keep, " ".join(limits))
    for field, maximum in limits.items():
        items = keep[field]
        require(type(items) is list and len(items) <= (maximum or len(allowed)), "invalid reservation")
        for item in items:
            if maximum is None:
                require(type(item) is str and item in allowed, "unsupported reserved target")
            else:
                bounded(item, maximum)
        require(len(set(items)) == len(items), "duplicate reservation")

    routes = plan["routes"]
    require(type(routes) is list and 1 <= len(routes) <= 8, "expected one to eight routes")
    claims = set()
    conflicts = []
    enabled = dict(common_slots=current["common_enabled"], part_slots=current["part_enabled"])

    def claim(field, value):
        require((field, value) not in claims, "duplicate or conflicting proposal")
        claims.add((field, value))
        reasons = []
        if value in enabled.get(field, ()):
            reasons.append("inspector_enabled")
        if value in keep[field]:
            reasons.append("declared_preserve")
        if reasons:
            conflicts.append(dict(field=field, value=value, reasons=reasons))

    for route in routes:
        require(type(route) is dict, "invalid route")
        if route.get("source") == "super_knob":
            dx.fields(route, "source table slot target id common_slot common_knob part_knob")
            require(route["table"] == "ordinary", "Super Knob needs ordinary knob links")
            bounded(route["slot"], 4)
            bounded(route["common_slot"], 32)
            bounded(route["common_knob"], 8)
            bounded(route["part_knob"], 8)
            target = route["target"]
            require(type(target) is str and target in allowed and type(route["id"]) is int
                    and route["id"] == allowed[target][0], "invalid ordinary destination")
            claim("common_slots", route["common_slot"])
            claim("common_knobs", route["common_knob"])
            claim("part_knobs", route["part_knob"])
        else:
            dx.check(json.dumps(dict(schema=dx.VERSION, engine=engine, routes=[route])).encode())
        claim("part_slots" if route["table"] == "ordinary" else "key_slots", route["slot"])
        claim("targets", route["target"])

    return dict(schema=SCHEMA, inventory=current, proposed=routes, preserve=keep,
                status="blocked_conflict" if conflicts else "blocked_incomplete",
                conflicts=conflicts, vocabulary="documented", response="untested",
                unknown=["disabled row contents and inherited destinations", "key controller sets",
                         "Super Knob links and selectors", "Grid, Scenes and receive switches",
                         "effective routing and physical state"],
                write_authorized=False, export_authorized=False, gain_authorized=False,
                sync_authorized=False)
