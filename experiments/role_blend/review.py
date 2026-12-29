# FILE: experiments/role_blend/review.py
"""Local Designer report. Browser supplies records from its existing Forge frame."""
from contextlib import contextmanager
import json
from struct import unpack

from . import blend
from legacy_awm2_generic_trial import source_size, forge_size

MAX_SIZE = 24 + 4096 + 2*source_size(8) + 3*forge_size(8)


def process(body):
    if not 24 < len(body) <= MAX_SIZE:
        raise ValueError("Expected a bounded balance review.")
    sizes = unpack(">6I", body[:24])
    count = next((n for n in range(2, 9) if source_size(n) == sizes[1]), None)
    if not count or not 0 < sizes[0] <= 4096 or sum(sizes)+24 != len(body):
        raise ValueError("Expected an original MODX Performance with 2–8 contiguous AWM2 Parts.")
    f = forge_size(count)
    if sizes[2:] not in ((0,f,0,f), (sizes[1],f,f,f)):
        raise ValueError("Revision and conversion sizes must match the original.")
    records = []
    offset = 24
    for size in sizes:
        records.append(body[offset:offset+size])
        offset += size
    request, original, revision, first, before, after = records
    try:
        intent = json.loads(request.decode("utf-8"), object_pairs_hook=blend._unique)
    except (UnicodeError, ValueError, RecursionError):
        raise ValueError("Invalid balance request JSON.") from None
    if revision == original:
        raise ValueError("Omit the current file when it matches the original.")
    # Only the CLI launches Chromium. The HTTP route has no paths or executable inputs.
    @contextmanager
    def supplied():
        queue = [first, before, after] if revision else [first, after]
        yield lambda _: queue.pop(0)
        if queue:
            raise ValueError("Unexpected conversion records.")

    try:
        result = blend._review(original, revision or None, intent, supplied)
    except (KeyError, IndexError, OverflowError):
        raise ValueError("Unsupported Part or conversion layout.") from None
    if any(row["role"] is None for row in result["balance"]):
        raise ValueError("Assign an explicit role to every Part.")
    return result


# Seventh record is the complete library from a fresh conversion of the draft.
MAX_EXPORT = MAX_SIZE + 4 + forge_size(8) + 24020


def export_receipt(body):
    from synth_intelligence.attack_library import validate_balance
    if not 28 < len(body) <= MAX_EXPORT:
        raise ValueError("Invalid draft package size.")
    sizes = unpack(">7I", body[:28])
    if sum(sizes)+28 != len(body) or not sizes[-1]:
        raise ValueError("Incomplete draft package.")
    end = len(body)-sizes[-1]
    report = process(body[:24]+body[28:end])
    record = body[end-sizes[5]:end]
    digest = validate_balance(body[end:], record, len(report["balance"]))
    return dict(schema="balance-export/1", review=report, library_sha256=digest)
