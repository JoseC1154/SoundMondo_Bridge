# FILE: synth_intelligence/recipe_export.py
"""Stateless loopback protocol for one reviewed recipe. No paths or native output."""
from legacy_sync_probe import native_name, parse_dump
from legacy_awm2_compatibility import source_schema
from . import attack_library
from . import soft_attack as recipe

SOURCE, RECORD = recipe.SIZES[:2]
PREFIX = b"part/MONTAGE M/" + recipe.BRIEF.encode("ascii") + b"/"
# Fixed prefix + source SHA-256 hex + source. Later steps append two
# explicit switches and a DPFM, then the exact draft and its fresh DPFM and the complete Y2L.
CHECK = len(PREFIX) + 64 + SOURCE
DESIGN = CHECK + 2 + RECORD
VERIFY = DESIGN + SOURCE + RECORD
LENGTHS = {str(CHECK), str(DESIGN)} | {str(VERIFY+n) for n in attack_library.SIZES}


def process(body):
    if str(len(body)) not in LENGTHS or not body.startswith(PREFIX):
        raise ValueError("Unsupported recipe request")
    source = body[CHECK-SOURCE:CHECK]
    sha = recipe.digest(source)
    if body[len(PREFIX):CHECK-SOURCE] != sha.encode("ascii"):
        raise ValueError("Source mismatch")
    rows = parse_dump(source, 7)
    source_schema(rows, (0,))
    common = rows[bytes.fromhex("304000")]
    name = native_name(common[:20]).rstrip(b"\0").decode("ascii")
    if common[58] > 1:
        raise ValueError("Invalid glide switch")
    assignments = 0
    for first, second in (("380000", "381000"), ("305100", "305200")):
        table = rows[bytes.fromhex(first)] + rows[bytes.fromhex(second)]
        assignments += sum(any(table[i+1:i+3]) for i in range(0, 144, 9))
    if len(body) == CHECK:
        return dict(source=sha, name=name, glide=bool(common[58]), assignments=assignments)
    if body[CHECK:CHECK+2] != bytes([common[58], bool(assignments)]):
        raise ValueError("Explicit options do not match this source")
    options = dict(common_portamento_off=bool(common[58]), reviewed_controls=bool(assignments))
    args = (source, body[CHECK+2:DESIGN], sha, recipe.BRIEF)
    if len(body) == DESIGN:
        return recipe.design(*args, **options)[0]
    record = body[DESIGN+SOURCE:VERIFY]
    library = attack_library.validate(body[VERIFY:], record)
    report = recipe.verify(*args, body[DESIGN:DESIGN+SOURCE], record, **options)
    return dict(schema="attack-export/2", library=library, source=sha, draft=report["draft_sha256"],
                original_record=report["forge_sha256"], record=report["draft_forge_sha256"],
                elements=len(report["elements"]), glide_off=bool(common[58]),
                quiet=[e["element"] for e in report["elements"] if not e["level"]])
