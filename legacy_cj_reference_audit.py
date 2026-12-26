"""Offline CJ reference checks; does not assemble or authorize a send list."""
from legacy_sync_probe import parse_dump
from legacy_forge_readback import element_candidates, _source_common_core_candidates
from legacy_audition_candidate import _mix
from legacy_cj_effect_audit import audit_cj_effects
from legacy_m6_blocks import _bulk_packet


def source_element_groups(legacy, forge):
    """Correct only documented element group in isolated oscillator blocks.

    MODX Data List p. 217 41 ep 02, MONTAGE M p. 248 2p 01 ee 02.
    Both store group 1–8 as zero-based 0–7. Forge v1.74 can normalize
    the group to 1 in its intermediate, including an enabled element.
    """
    result = element_candidates(forge, oscillator=True)
    groups = changed = 0
    for part in range(forge[6695]):
        for element in range(8):
            addr = bytes((0x20+part,1,element,0))
            source = legacy.get(bytes((0x41,element<<4|part,0)),b"")
            if len(source)!=103 or source[2]>7:
                raise ValueError("Malformed source element group")
            payload = bytearray(result[addr][12:-2])
            changed += payload[3]!=source[2]
            payload[2:4]=bytes((0,source[2]))
            result[addr]=_bulk_packet(addr,bytes(payload))
            groups+=1
    return result,groups,changed


def compare_effect_rows(legacy,native):
    """Compare ten defined effect bodies, including preset and 24 parameters."""
    rows=[(b"\x30\x41\x00",b"\x06\x00\x07\x00",71),
          (b"\x30\x42\x00",b"\x06\x00\x08\x00",72)]
    for part in range(4):
        rows.extend((bytes((0x31,fam|part,0)),bytes((0x10+part,0,zone,0)),68)
                    for fam,zone in ((0x20,4),(0x30,5)))
    rows.extend((bytes((0x30,s,0)),bytes((6,0,t,0)),n)
                for s,t,n in ((0x43,4,68),(0x44,5,68),(0x46,11,72)))
    match=0
    for src,dst,size in rows:
        value=legacy.get(src,b"")
        observed=native.get(dst,b"")
        if len(value)!=size or len(observed)!=52 or any(v>127 for v in value):
            raise ValueError("Malformed CJ effect row")
        match+=observed==value[:2]+b"\0"+value[2:51]
    return {"effect_rows":len(rows),"exact_rows":match}


def audit_cj_reference(original,forge,capture):
    audit_cj_effects(original,forge)
    legacy=parse_dump(original,7)
    native=parse_dump(capture,13)
    packets,groups,changed=source_element_groups(legacy,forge)
    element_matches=sum(native.get(a)==p[12:-2] for a,p in packets.items())
    core,fields=_source_common_core_candidates(legacy,forge,audit_without_super_knob=True)
    core[bytes.fromhex("06000200")]=_mix(legacy,fields[bytes.fromhex("06000200")])
    # Verify the existing Forge-import behavior explicitly; this is not a
    # claim that Forge interpreted the unknown legacy switch tail correctly.
    sk=legacy[bytes.fromhex("304b00")]
    current=tuple(int.from_bytes(forge[i:i+2],"little") for i in range(670,760,2))
    q=lambda v:v*8+(max(0,v-64)>>3)
    mapped={0:q(sk[0]),**{2+3*k:q(sk[1+2*k]) for k in range(8)},
            **{4+3*k:q(sk[2+2*k]) for k in range(8)}}
    if any(current[i]!=v for i,v in mapped.items()):
        raise ValueError("Forge lost a known legacy Super Knob value")
    wire=b"".join(bytes(divmod(v,128)) for v in current)
    sk_exact=wire==native[bytes.fromhex("06000d00")]
    if any(v>127 for v in wire):
        raise ValueError("Invalid Forge Super Knob wire data")
    effect=compare_effect_rows(legacy,native)
    return {**effect, "element_group_fields":groups,
            "corrected_group_fields":changed,"element_blocks":len(packets),
            "exact_element_blocks":element_matches,
            "non_sk_common_rows":len(core),
            "exact_non_sk_common_rows":sum(native[a]==p[12:-2] for a,p in core.items()),
            "forge_imported_super_knob_words":len(current),
            "forge_imported_super_knob_exact":sk_exact,
            "source_super_knob_words_verified":len(mapped),
            "unknown_source_sk_extension":bool(any(sk[19:])),
            "ready_for_midi":False}
