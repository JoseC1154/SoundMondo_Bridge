"""Guarded third trial of the independent, public AWM2 programming tutorial."""
from hashlib import sha256
from legacy_awm2_compatibility import _build
from legacy_audition_candidate import BASELINE_SHAS, audit_baseline, CONTROLS
from legacy_common_control_audit import decode_native_row
from legacy_sync_probe import parse_dump
from legacy_m6_envelope import awm2_schema, VERSION, VERSION_120

ORIGINAL_SHA="5979e6d005ebfd498f28a2ef156f01deee49ccaf3b841819410a836ff19c10be"
FORGE_SHA="1b8bb1385d3f17b586b824b03c5c283e088c8eb391af23137ab2fb587619119b"
CANDIDATE_SHA="df2ac79e26d6807040be6a1048ef361306e9fa60644e59440ed7e7caaeb5b3b4"

def guarded_candidate(original,forge,baseline):
    if sha256(baseline).hexdigest() not in BASELINE_SHAS:
        raise ValueError("Tutorial trial requires the verified Init Normal (AWM2) starting state.")
    d=parse_dump(baseline,13)
    if (list((a,len(v)) for a,v in d.items())!=awm2_schema(1)
            or d[VERSION]!=VERSION_120
            or d[bytes.fromhex("06000000")].rstrip(b" \0")!=b"Init Normal (AWM2)"):
        raise ValueError("Unexpected starting state")
    audit_baseline(baseline,{})
    controls=decode_native_row(d[CONTROLS])
    if controls[0x0c] or controls[0x54]:
        raise ValueError("Unexpected reserved controller field")
    if (sha256(original).hexdigest()!=ORIGINAL_SHA
            or sha256(forge).hexdigest()!=FORGE_SHA):
        raise ValueError("Only the independently audited String Creator tutorial source is currently allowed.")
    raw,parts,_=_build(original,forge)
    if parts!=(0,) or len(raw)!=17418 or sha256(raw).hexdigest()!=CANDIDATE_SHA:
        raise ValueError("Unexpected tutorial candidate fingerprint")
    return raw
