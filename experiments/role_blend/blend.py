# FILE: experiments/role_blend/blend.py
"""Offline MODX role trims. Only a reversible report leaves the workflow."""
import argparse
from copy import deepcopy
import json
import os
from hashlib import sha256
from pathlib import Path

import sound_designer as mixer
from legacy_awm2_compatibility import source_schema
from legacy_awm2_generic_trial import source_size, forge_size
from legacy_awm2_third_audit import audit_assignments
from legacy_common_control_audit import decode_native_row
from legacy_forge_readback import _COMMON, _PART
from legacy_sync_probe import parse_dump
from .forge import pinned

ROLES = ("lead-keys", "support-pad", "strings", "accent", "bass", "texture", "secondary-keys", "lead")


def _hash(data):
    return sha256(data).hexdigest()


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _selection(intent, original, count):
    _require(type(intent) is dict and set(intent) == {"schema", "authorized_playable_sha256", "current_sha256", "groups"}
             and intent["schema"] == "role-blend/2" and intent["authorized_playable_sha256"] == _hash(original),
             "Declare the authorized, auditioned source by exact SHA-256")
    groups = intent["groups"]
    _require(type(groups) is list and 2 <= len(groups) <= count, "Select a reference and a role to reduce")
    selected = {}
    used = set()
    for group in groups:
        _require(type(group) is dict and set(group) == {"role", "parts", "reduce"}, "Invalid role group")
        role, slots, trim = group["role"], group["parts"], group["reduce"]
        _require(type(role) is str and role in ROLES and role not in used, "Unknown or repeated role")
        used.add(role)
        _require(type(trim) is int and 0 <= trim <= 16, "Reduction must be 0–16 raw steps")
        _require(type(slots) is list and 1 <= len(slots) <= count, "Select Part numbers")
        for slot in slots:
            _require(type(slot) is int and 1 <= slot <= count and slot not in selected, "Invalid or repeated Part")
            selected[slot] = (role, trim)
    trims = {trim for role, trim in selected.values()}
    _require(0 in trims and len(trims) > 1, "Require a fixed reference and a positive reduction")
    return selected


def _screen(rows, slots):
    common = rows[bytes.fromhex("304000")]
    _require(common[56] and not common[58], "Check master level and glide")
    for group in (0x42, 0x43, 0x44, 0x46):
        _require(rows[bytes((48, group, 0))][67] == 127, "Common sidechain")
    tables = [bytes.fromhex("305100"), bytes.fromhex("305200")]
    for p in slots:
        part = rows[bytes((49, p, 0))]
        _require(part[22:25] == bytes((1,1,0)) and part[36] and not part[49],
                 f"Part {p+1} keyboard, mute, volume or glide")
        _require(part[28:32] == bytes((1,127,0,127)) and part[34:36] == bytes((64,64)),
                 f"Part {p+1} keyboard limits or velocity mapping")
        _require(part[44] and not part[63] and not rows[bytes((49,96+p,0))][3]
                 and not rows[bytes((49,80+p,0))][0], f"Part {p+1} routing")
        _require(all(rows[bytes((49,g+p,0))][67] == 127 for g in (32,48))
                 and not any(rows[bytes((49,64+p,0))][12:19:3]), f"Part {p+1} sidechain or nonzero LFO depth")
        _require(not any(rows[bytes((54,16*i+p,0))][0] for i in range(8)), f"Part {p+1} Scene mute")
        tables.extend((bytes((56,p,0)), bytes((56,16+p,0))))
        _coverage(rows, p)
    for key in tables:
        table = rows[key]
        _require(not any(any(table[i+1:i+4]) for i in range(0,len(table),9)),
                 "Controller destination or non-preset curve")


def _coverage(rows, p):
    """Raw limit coverage per Part, independent of other Parts or acoustic gain."""
    # MODX Data List 41 ep 00. Bit zero represents velocity 1, not note-off.
    by_note = [0] * 128
    for i in range(8):
        el = rows[bytes((0x41,i*16+p,0))]
        _require(el[0] in (0,1), "Invalid Element switch")
        if not el[0]:
            continue
        _require(not el[12] and not el[1], "Unsupported XA or non-preset dependency")
        low, high, soft, loud = el[0x0D:0x11]
        _require(el[0x28] and low <= high and 1 <= soft <= loud,
                 "Quiet Element or wrapped limits")
        _require(not any(el[0x11:0x14]), "Velocity crossfade or delayed key-on")
        # Require a positive target on the first key-on stage. Attack time
        # may be zero. An initial value alone can vanish immediately, and
        # decay-only swells are outside the deliberately narrow profile.
        _require(el[0x33], "No positive AEG attack level")
        velocities = ((1 << (loud-soft+1)) - 1) << (soft-1)
        for note in range(low, high+1):
            by_note[note] |= velocities

    for note, covered in enumerate(by_note):
        missing = ((1 << 127) - 1) & ~covered
        if missing:
            velocity = (missing & -missing).bit_length()
            raise ValueError(f"Uncovered note {note}, velocity {velocity}")


def _inspect(raw, record, slots):
    _require(len(record) == forge_size(len(slots)), "Unexpected Forge length")
    meta, rows, native = mixer._inspect(raw, record)
    target = parse_dump(native, 13)
    _require(not any(audit_assignments(rows, target, slots).values()), "Active controller assignment")
    grid = decode_native_row(target[bytes.fromhex("06000300")])
    _require(not grid[64] and grid[66] == 16 and not any(grid[i] for i in range(68,80,2)),
             "Unexpected Ribbon Grid")
    for top in (6, *(16+p for p in slots)):
        for i in range(32):
            route = target[bytes((top,5,i,0))]
            _require(route[:2] == bytes(2) and route[4:6] in (bytes(2), b"\0\1"), "Converted controller")
    return meta


def _undo(source, draft, changes):
    expected = {}
    start = 0
    for addr, payload in parse_dump(source, 7).items():
        end = start + 11 + len(payload)
        for change in changes:
            if addr == bytes((49, change["part"]-1, 0)):
                expected[start+11+mixer.SOURCE_VOLUME] = change["to"]
                expected[end] = (source[end] + change["from"] - change["to"]) % 128
        start = end + 2
    delta = [dict(offset=i, old=a, new=b) for i,(a,b) in enumerate(zip(source,draft,strict=True)) if a != b]
    _require(len(delta) == 2*len(changes) and {d["offset"]:d["new"] for d in delta} == expected,
             "Unexpected legacy edit")
    restored = bytearray(draft)
    for edit in delta:
        restored[edit["offset"]] = edit["old"]
    _require(bytes(restored) == source, "Undo failed")
    return delta


def _verify(source, before, draft, after, old, levels):
    receipt = mixer.verify(source, before, after, levels)
    expected = bytearray(before)
    changes = []
    for p, (start, end) in enumerate(zip(old, levels, strict=True)):
        if start != end:
            pos = _COMMON + p*_PART + 130
            _require(before[pos:pos+2] == bytes((start,0)), "Unexpected Forge volume")
            expected[pos] = end
            changes.append({"part":p+1, "from":start, "to":end})
    _require(after == expected and receipt["changes"] == changes and receipt["draft_sha256"] == _hash(draft),
             "Unexpected converted delta")
    return receipt, _undo(source, draft, changes)


def _levels(raw, slots):
    rows = parse_dump(raw, 7)
    source_schema(rows, slots)
    _screen(rows, slots)
    return [rows[bytes((49,p,0))][mixer.SOURCE_VOLUME] for p in slots]


def plan(original, intent, *, forge_path, chromium=None, current=None):
    return _review(original, current, intent, lambda: pinned(forge_path, chromium))


def _review(original, current, intent, conversion_session):
    _require(type(original) is bytes, "Expected original bytes")
    sizes = {source_size(n): n for n in range(2,9)}
    _require(len(original) in sizes, "Expected a contiguous 2–8 Part MODX source")
    count = sizes[len(original)]
    slots = tuple(range(count))
    selected = _selection(intent, original, count)
    intent = deepcopy(intent)
    if current is None:
        current = original
    _require(type(current) is bytes and len(current) == len(original)
             and intent["current_sha256"] == _hash(current), "Supply the exact current revision")
    base = _levels(original, slots)
    starts = base if current == original else _levels(current, slots)
    balance = []
    warnings = ["Listening required. Check every layer solo and in the blend. Raw values cannot predict audibility."]
    for p in slots:
        role, trim = selected.get(p+1, (None,0))
        start = starts[p]
        end = start - trim
        _require(end > 0, f"Part {p+1} must retain a positive raw volume")
        _require(start <= base[p], f"Part {p+1} exceeds its declared original")
        total = base[p] - end
        _require(total <= 16, f"Part {p+1} cumulative reduction {total} exceeds 16 raw steps")
        balance.append(dict(part=p+1, role=role, reduce=trim, original=base[p], current=start,
                            proposed=end, prior_reduction=base[p]-start, cumulative_reduction=total))
        if end <= 16:
            warnings.append(f"LOW RAW VOLUME: Part {p+1} ({role or 'unselected'}) {start} → {end}. "
                            "Listen for a lost layer. This flag has no acoustic threshold.")
    levels = [item["proposed"] for item in balance]
    with conversion_session() as convert:
        first = convert(original)
        meta = _inspect(original, first, slots)
        before = first
        prior_delta = []
        if current != original:
            _require(mixer.edit(original, first, starts) == current, "Unrelated revision edits")
            before = convert(current)
            _inspect(current, before, slots)
            _, prior_delta = _verify(original, first, current, before, base, starts)
        draft = mixer.edit(current, before, levels)
        after = convert(draft)
        _inspect(draft, after, slots)
    receipt, delta = _verify(current, before, draft, after, starts, levels)
    lineage = dict(original_sha256=_hash(original), current_sha256=_hash(current),
                   draft_sha256=_hash(draft), prior_legacy_delta=prior_delta,
                   original_forge_sha256=_hash(first), cumulative_limit=16,
                   history="caller-declared original, no persistent history")
    return dict(schema="role-blend-report/2", listening_required=True, warnings=warnings,
                lineage=lineage, intent=intent, balance=balance, receipt=receipt,
                original_candidate_sha256=meta["candidate_sha256"], forge_sha256=[_hash(before),_hash(after)],
                legacy_delta=delta, source_playability="caller-declared original",
                audible_balance="unverified", controller_response="unverified",
                export_enabled=False, midi_authorized=False)


def _unique(pairs):
    result = dict(pairs)
    _require(len(result) == len(pairs), "Duplicate JSON key")
    return result


def _read(path, limit):
    _require(path.is_file() and not path.is_symlink(), "Expected regular file")
    with path.open("rb") as stream:
        data = stream.read(limit+1)
    _require(len(data) <= limit, "Input exceeds limit")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("original", type=Path)
    parser.add_argument("--current", type=Path)
    parser.add_argument("intent", type=Path)
    parser.add_argument("--forge-html", type=Path, required=True)
    args = parser.parse_args()
    try:
        intent = json.loads(_read(args.intent,4096).decode("utf8"), object_pairs_hook=_unique)
        result = plan(_read(args.original,source_size(8)), intent, forge_path=args.forge_html,
                      current=_read(args.current,source_size(8)) if args.current else None,
                      chromium=os.environ.get("CHROMIUM_PATH"))
    except (ValueError, OSError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
