# FILE: experiments/sound_match/web_audition.py
"""Bounded in-memory adapter for user-selected prints. No file paths or writes."""
import os
import secrets
import stat
import struct

from . import daw_handoff as af
from .audition import EVIDENCE, sequence
from .gain import require
from .compare import check_standard_window
from .repeat_precision import residual


class Upload(af.Print):
    def __init__(self, raw, slot):
        self.raw = raw
        # Logical stream IDs only. AF checks both raw and decoded duplicates.
        self.info = os.stat_result((stat.S_IFREG, slot, 0, 1, 0, 0, len(raw), 0, 0, 0))


def process(body):
    require(len(body) == 64 or len(body) >= 126, "Incomplete audition.")
    job = secrets.token_hex(16) if len(body) == 64 else body[64:80].hex()
    plan = af.hashed_plan(job, body[:32].hex(), body[32:64].hex(), EVIDENCE)
    token = af.digest(af.canonical(plan))
    if len(body) == 64:
        return af.canonical(dict(plan=plan, token=token, midi=sequence().hex()))
    require(body[80:112].hex() == token, "Sources or plan changed.")
    require(body[112] in (0, 1) and body[113] in (1, 2), "Check frame mode and attestation.")
    # 1 = manual libraries, 2 = operator-attested Designer preset pair.
    designer = body[113] == 2
    studio = bool(body[112])
    sizes = struct.unpack_from(">III", body, 114)
    require(all(44 <= n <= af.LIMIT for n in sizes) and sum(sizes)+126 == len(body),
            "Invalid WAV lengths.")
    prints = {}
    pos = 126
    for slot, (role, size) in enumerate(zip(af.ORDER, sizes), 1):
        prints[role] = Upload(body[pos:pos+size], slot)
        pos += size

    def measure():
        report = af.analyze_prints(plan, prints, token, EVIDENCE, studio)
        analysis = report["analysis"]
        require(analysis["bits"] == 32, "Use float32 WAVs.")
        precision = None
        if studio:
            precision = residual(*(af.decode_studio_one(prints[k].raw)[0].astype("float32")
                                   for k in ("A", "A2")))
        if designer:
            if not studio:
                for role in af.ORDER:
                    check_standard_window(prints[role].raw)
            matched = (analysis["repeat_quality"] == "no_shape_delta_detected"
                       and not analysis["warnings"] and (not studio or
                       precision["classification"] == "precision-scale numerical difference"))
            report["comparison"] = dict(
                scope="plan and repeat checks only", musical_match_verified=False,
                repeat_precision=precision["classification"] if studio else None,
                verdict="matched" if matched else "needs-review",
                frames=383998 if studio else 384000, midi_sha256=af.digest(sequence()))
        return report, precision

    report, precision = measure()
    encoded = af.canonical(report)
    require(af.canonical(measure()[0]) == encoded, "Remeasurement mismatch.")
    return af.canonical(dict(receipt=encoded.decode(), sha256=af.digest(encoded),
                             precision=precision))
