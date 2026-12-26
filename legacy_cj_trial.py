"""Pinned second MODX candidate, matching the verified Forge import policy.

Never interprets the undocumented legacy Super Knob tail. For the pinned
CJ source only, use the intermediate's checked native Super Knob layout
and eight link switches, as in the previously imported CJ library.
Documented motion/arp/element group values are preserved from source.
No raw native capture is used as a byte source. No transport here.
"""
from hashlib import sha256
from legacy_sync_probe import parse_dump
from legacy_forge_readback import (part_candidates,state_candidates,
    _extended_state_candidates,_source_common_core_candidates,
    _source_common_motion_candidates,_source_arp_candidates)
from legacy_cj_effect_audit import audit_cj_effects
from legacy_cj_reference_audit import source_element_groups
from legacy_common_control_audit import SCHEMA,verify_source_fields,decode_native_row
from legacy_audition_candidate import (_mix,_boundary, audit_baseline, BASELINE_SHAS,
    MIX,CONTROLS)
from legacy_m6_blocks import _bulk_packet,_part_flags
from legacy_m6_envelope import awm2_schema,HEADER,FOOTER,VERSION,VERSION_120

ORIGINAL_SHA="e57548f9887d99e8451e6983ce045a870f8c3e034c8a63f2c2334574c9210f1a"
FORGE_SHA="53c50a9ea2bc18e1a8844e92a6d238c305773ecbd66ceab2945a3d2e1ca005f1"
# No source counterpart for native rotary or opaque Performance Flag.
OMITTED=frozenset((bytes.fromhex("06000900"),bytes.fromhex("06090000")))
CANDIDATE_SHA="4fa3aebea55cab9a4514c9e37c86a1b61813598506520344fb4eace9d7a7479a"

def _common_controller(core,forge):
    # The actual verified clean/CJ references have zero reserved words;
    # use the published M initialization, not any capture data, and retain
    # all documented legacy CC, assign knob and slider fields. Ribbon grid
    # is off; do not try to reconstruct native-only UI state.
    mapped=verify_source_fields(core,forge)
    words={k:spec[2] for k,spec in SCHEMA.items()}
    words.update(mapped)
    row=b"".join(bytes(divmod(words[k],128)) for k in range(0,86,2))
    decode_native_row(row)
    if words[0x0c] or words[0x54] or words[0x40]:
        raise ValueError("Unexpected reserved or grid setting")
    return row

def _forge_sk(legacy,forge):
    src=legacy[bytes.fromhex("304b00")]
    if len(src)!=28 or src[18]!=0 or any(v>1 for v in src[19:]):
        raise ValueError("Unverified CJ Super Knob tail")
    words=[int.from_bytes(forge[i:i+2],"little") for i in range(670,760,2)]
    q=lambda v:v*8+(max(0,v-64)>>3)
    mapped={0:q(src[0]),**{2+3*k:q(src[1+2*k]) for k in range(8)},
            **{4+3*k:q(src[2+2*k]) for k in range(8)}}
    if any(words[k]!=v for k,v in mapped.items()):
        raise ValueError("Forge lost a known Super Knob value")
    # Exactly the Forge import initialization. It was independently verified
    # against the existing library reference; it does not claim original
    # legacy LED/link settings were recovered.
    if (words[1]!=0 or any(words[3+3*k]!=512 for k in range(8))
            or tuple(words[26:])!=(1,0,0,0,0,31,31,15,7,23,7,23,15,15,23,7,23,7,15)):
        raise ValueError("Unexpected Forge Super Knob initialization")
    return b"".join(bytes(divmod(v,128)) for v in words)

def _effect_row(src,size,allowed):
    if len(src)!=size or int.from_bytes(src[:2],"big") not in allowed:
        raise ValueError("Unsupported CJ effect type/size")
    return src[:2]+b"\0"+src[2:51]

def candidate(original,forge):
    if sha256(original).hexdigest()!=ORIGINAL_SHA or sha256(forge).hexdigest()!=FORGE_SHA:
        raise ValueError("Only pinned CJ WorShip Pad source and Forge record allowed")
    legacy=parse_dump(original,7)
    if tuple(_part_flags(legacy))!=(0,1,2,3) or forge[6695]!=4:
        raise ValueError("Unexpected CJ Part layout")
    audit_cj_effects(original,forge)
    packets,_,_=source_element_groups(legacy,forge)
    for fn in (part_candidates,state_candidates,_extended_state_candidates):
        packets.update(fn(forge))
    arp,active=_source_arp_candidates(legacy,forge)
    if tuple(active)!=(1,2,3,4):
        raise ValueError("Unexpected CJ Arp layout")
    packets.update(arp)
    motion,switches=_source_common_motion_candidates(legacy)
    packets.update(motion)
    a=bytes.fromhex("06000100")
    row=bytearray(packets[a][12:-2])
    for k,v in switches.items():row[k]=v
    if row[11:19]!=b"\1"*8:
        raise ValueError("Unexpected imported Super Knob links")
    packets[a]=_bulk_packet(a,bytes(row))
    core,fields=_source_common_core_candidates(legacy,forge,audit_without_super_knob=True)
    packets.update(core)
    packets[MIX]=_mix(legacy,fields[MIX])
    packets[CONTROLS]=_bulk_packet(CONTROLS,_common_controller(legacy[bytes.fromhex("304000")],forge))
    a=bytes.fromhex("06000d00");packets[a]=_bulk_packet(a,_forge_sk(legacy,forge))
    for s,t,n,allowed in ((0x41,7,71,{0x0100}),(0x42,8,72,{0x0300}),
                        (0x43,4,68,{0}),(0x44,5,68,{0}),(0x46,11,72,{0x0820})):
        a=bytes((6,0,t,0))
        packets[a]=_bulk_packet(a,_effect_row(legacy[bytes((0x30,s,0))],n,allowed))
    for p in range(4):
        for s,t,allowed in ((0x20,4,{0x0d00}),(0x30,5,{0x0210 if p%2==0 else 0x0200})):
            a=bytes((0x10+p,0,t,0))
            packets[a]=_bulk_packet(a,_effect_row(legacy[bytes((0x31,s|p,0))],68,allowed))
    packets[VERSION]=_bulk_packet(VERSION,VERSION_120)
    packets[HEADER]=_boundary(HEADER);packets[FOOTER]=_boundary(FOOTER)
    schema=[(a,n)for a,n in awm2_schema(4)if a not in OMITTED]
    if set(packets)!={a for a,_ in schema}:raise ValueError("Unexpected CJ packet set")
    for a,n in schema:
        if packets[a][8:12]!=a or len(packets[a])!=n+14:
            raise ValueError("Unexpected CJ packet shape")
    raw=b"".join(packets[a]for a,_ in schema)
    d=parse_dump(raw,13)
    if (list(d)!=[a for a,_ in schema] or d[VERSION]!=VERSION_120
            or d[bytes.fromhex("06000000")].rstrip(b"\0")!=b"*CJ WorShip Pad*"):
        raise ValueError("Unexpected CJ envelope/title")
    if any(d[bytes((16+p,0,1,0))][:2]!=b"\1\0" for p in range(4)):
        raise ValueError("Unexpected CJ active/external Part")
    if d[MIX][0x4a:0x4c]!=b"\0\0":
        raise ValueError("Unexpected CJ rotary enable")
    return raw

def guarded_candidate(original,forge,baseline):
    if sha256(baseline).hexdigest() not in BASELINE_SHAS:
        raise ValueError("CJ requires the verified Init Normal (AWM2) starting state.")
    d=parse_dump(baseline,13)
    if (list((a,len(v))for a,v in d.items())!=awm2_schema(1)
            or d[VERSION]!=VERSION_120
            or d[bytes.fromhex("06000000")].rstrip(b" \0")!=b"Init Normal (AWM2)"):
        raise ValueError("Unexpected starting state")
    audit_baseline(baseline,{})
    controls=decode_native_row(d[CONTROLS])
    if controls[0x0c] or controls[0x54]:
        raise ValueError("Unexpected baseline reserved control field")
    raw=candidate(original,forge)
    if sha256(raw).hexdigest()!=CANDIDATE_SHA:
        raise ValueError("Unexpected CJ audition fingerprint")
    return raw
