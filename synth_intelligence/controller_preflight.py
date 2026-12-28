# FILE: synth_intelligence/controller_preflight.py
"""Read-only diagnostics for the reviewed Velvet Grand Part 7 transplant."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from legacy_common_control_audit import ADDRESS, decode_native_row
from legacy_sync_probe import parse_dump
from .volume_route import needs_review

# Evidence scopes only. No transmission authority.
REVISIONS = {
    "067a60915d776cd079cb02c7926bd3c1aabb1b40adef44fb5b1940e9f8e90791": "original",
    "f7f3d856ec996b44a055fee084dce97044faa2953ce1fc0d2efe1d5e90a915aa": "player-edit",
    "c4113ae89ef609a7d6a1bb2357d7a59eb95b64f316f27e86353fa9dab6704974": "grid-clean",
}
GRID_DEFAULT = (0, 16, 1, 0, 0, 0, 0, 0)
GRID_ORGAN = (2, 6, 16, 0, 0, 1, 0, 0)


def screen(*, grid=None, effect=None, nickname=None, organ_links_disabled=None,
           start=None, depth=None, cutoff_enabled=None, intend_cutoff=False):
    """Screen reviewed metadata for this slot. Caller supplies evidence, never defaults."""
    if type(intend_cutoff) is not bool:
        raise ValueError("Expected explicit boolean Cutoff intent")
    checks = {}

    def record(scope, status="unverified", warning=None, **values):
        checks[scope] = dict(status=status, warning=warning, **values)

    if grid is not None and (type(grid) is not tuple or len(grid) != 8 or
                             any(type(v) is not int or not 0 <= v <= 16383 for v in grid)):
        raise ValueError("Expected eight reviewed Grid words")
    if grid == GRID_DEFAULT:
        record("common.grid", "unassigned", pattern="continuous-common-reference")
    elif grid == GRID_ORGAN and effect == "G Chorus":
        record("common.grid", warning="stale-insert-a-16", part=7,
               destination="Insert A Parameter 16", effect=effect)
    else:
        record("common.grid")

    if nickname == "Organ" and organ_links_disabled is True and effect == "G Chorus":
        record("common.knob7_label", warning="stale-organ-label", label=nickname)
    elif nickname == "Assign 7" and organ_links_disabled is True:
        record("common.knob7_label", "unassigned", label=nickname)
    else:
        record("common.knob7_label")

    if start is None or depth is None:
        record("part7.knob1_volume")
    else:
        risky = needs_review(start, depth)
        record("part7.knob1_volume", warning="maximum-negative-volume" if risky else None,
               start=start, signed_depth=depth, maximum_negative=risky)
    if cutoff_enabled is True:
        record("part7.ribbon_cutoff", "intentional" if intend_cutoff else "unverified",
               enabled=True, destination=102)
    else:
        record("part7.ribbon_cutoff")
    record("other_controls")
    return dict(schema="controller-preflight/1", checks=checks,
                review_required=True, audibility="unverified",
                warnings=[v["warning"] for v in checks.values() if v["warning"]])


def inspect_capture(data):
    """Bind context-dependent effect and controller meanings to exact evidence."""
    if type(data) is not bytes or len(data) != 82025:
        raise ValueError("Expected one reviewed native capture")
    revision = REVISIONS.get(sha256(data).hexdigest())
    if not revision:
        raise ValueError("Unknown revision. Effect and control mappings unverified.")
    blocks = parse_dump(data, 13)
    common = decode_native_row(blocks[ADDRESS])

    def words(address):
        row = blocks[bytes.fromhex(address)]
        return tuple(a * 128 + b for a, b in zip(row[::2], row[1::2]))

    volume = words("16050200")
    if volume[:3] != (1, 8, 55):
        raise ValueError("Unverified Part 7 Volume source")
    report = screen(
        grid=tuple(common[i] for i in range(0x40, 0x50, 2)),
        effect="G Chorus",  # documented for these exact revisions only
        nickname=blocks[bytes.fromhex("06040600")].rstrip(b"\0 ").decode("ascii"),
        organ_links_disabled=(words("06050000")[:3] == (0, 14, 281)
                              and words("06050100")[:3] == (0, 14, 279)),
        start=words("16000200")[0x38 // 2], depth=volume[8] - 128,
        cutoff_enabled=words("16050500")[:3] == (1, 6, 102))
    report["revision"] = revision
    report["evidence"] = "exact-capture"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    try:
        if not args.capture.is_file():
            raise ValueError("Expected a regular capture file")
        with args.capture.open("rb") as source:
            report = inspect_capture(source.read(82026))
    except OSError:
        parser.error("Cannot read capture")
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    return int(bool(report["warnings"]))


if __name__ == "__main__":
    raise SystemExit(main())
