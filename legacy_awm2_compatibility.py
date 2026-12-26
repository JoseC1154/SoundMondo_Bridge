"""Offline compatibility gate for MODX AWM2 -> MONTAGE M.

This is deliberately not connected to the HTTP endpoint or MIDI transport.
New sources must pass the independent source/Forge checks and require a
separate hardware trial. Proven pinned routes remain unchanged.
"""
from hashlib import sha256

import legacy_audition_candidate as ruben
import legacy_cj_trial as cj
from legacy_forge_readback import (
    element_candidates, part_candidates, state_candidates, _extended_state_candidates,
    _source_arp_candidates, _source_common_motion_candidates, _source_common_core_candidates,
)
from legacy_m6_blocks import _bulk_packet, _part_flags, _candidate_fields
from legacy_m6_layout import candidate_fields
from legacy_m6_awm2 import pitch
from legacy_m6_envelope import awm2_schema, VERSION, VERSION_120, HEADER, FOOTER
from legacy_awm2_third_audit import DOCUMENTED_WAVEFORMS, audit_effect, audit_assignments
from legacy_waveform_catalog import DOCUMENTED_INSTRUMENT_WAVEFORMS
from legacy_sync_probe import parse_dump, native_name

# Independently verified enabled preset waveform ID pairs from the two
# actual hardware trials. No external/sample waveform or guessed ID.
_VERIFIED_WAVEFORMS = {
    4:30, 10:36, 16:42, 25:51, 860:890, 861:891, 876:906, 887:917,
    1277:1350, 1351:1434, 1369:1452, 2073:2156, 2093:2176, 2386:2580,
}
# Until each effect's parameter table has been audited, accept only effect
# bodies individually verified on hardware. Hashes, not sound fixture bytes.
_EFFECT_HASHES = frozenset((
    "4b0235ea2edbd49ba203ebccf9dd02925cb620e710fbf05b991931c7a5a80fa3",
    "369da82e0c6c9a6794ea83b171ee75c52e24b0c40c87951345388fb8294e3c3b",
    "8e8fe47e4a33b178bf0433d8050cb0ad7ec323fbdeeab3ecfd857b4ce1805b7a",
    "5f16f11aa9a103ad01a538e8d5e0288698ecd71c7bd50a630003a88baf294f9a",
    "ea5b1c39f567d56bf4e978c4a9c9258a8bf3993b1d11f5c09fdb8b53a1adc549",
    "6e10b76ca2a83877c0723d61dc06502b3fe50e7bb4d98786d99eff2e33eec957",
    "a1cbd1027598b26b2abfaed475102d60b6a4470453543f1d2f1fc0b02b9de7dd",
    "8debbc36066e67da64a2a4ba692c3b20bcb0eaecb24a13fdbd5f89309b9df3d1",
    "c024665d5b25ae32b0250aa94feb569d34b3b56b707a3c6aae011bd7824e3721",
    "fff8a465b49c4e1415f9ee623925fc6a02ffb0ab597eb3dcb549b4deae5bed66",
    "07be75fceedc23b0bba82d096004ad4c70fe63e8c973cecca5311375783aa142",
    "abf7b8faa7d2a76e21fa2efc267e7d9aa46881e4badf8e438de061c970fdf51e",
    "243d3460ad8d61ce752046dd53387009021b87b112f1e81086baf42475601530",
    "02edc46ec3d61d353bdb91a5c4407549570b49c00166ee35a73dff7a619d19a3",
    "5c41e0a2c9c0f1ed517e5e227f5cb0f512a129ab4051782f432d03f437ae4fbf",
    "652920b6f0d3264998e82ddd5c63b2a5853712a7e69fc98ac6700c5b4fcb7ab2",
    "27eb3ed7c6b75c31e58c9a18a266b098f23812305fe2ff20da18e4fe36729023",
))
_GLOBAL = {
    0x41:(7,71,{0x0100,0x0102,0x0130}), 0x42:(8,72,{0,0x0300,0x0310,0x0240}),
    0x43:(4,68,{0}), 0x44:(5,68,{0}), 0x46:(11,72,{0x0820}),
}
_INSERT = {0,0x0300,0x0d30,0x0410,0x0d00,0x0112,0x0810,0x0210,0x0200,0x0800}


def _h(data):
    return sha256(data).hexdigest()


def source_schema(legacy, active):
    """Exact packet address/size inventory for the observed MODX AWM2 family."""
    schema = {bytes.fromhex("0e2500"):0, bytes.fromhex("0f2500"):0,
              bytes.fromhex("007f00"):4}
    for i,n in enumerate((94,71,72,68,68,21,72,13,6,64,15,28,128,4,28,23,128,117,27)):
        schema[bytes((0x30,0x40+i,0))]=n
    for lane in (0,0x10,0x20,0x30,0x60):
        for seq in range(8):
            schema[bytes((0x30,lane+seq,0))]=50
    for a in (bytes.fromhex("307000"), bytes.fromhex("307100")):
        if a in legacy:
            if legacy[a]!=bytes(4):
                raise ValueError("Unverified legacy optional state row")
            schema[a]=4
    for p in active:
        for row,n in enumerate((121,64,68,68,39,17,92)):
            schema[bytes((0x31,16*row+p,0))]=n
        for top in range(0x32,0x37):
            for i in range(8):
                schema[bytes((top,16*i+p,0))]=26 if top==0x36 else 50
        schema[bytes((0x37,p,0))]=128
        schema[bytes((0x38,p,0))]=117
        schema[bytes((0x38,16+p,0))]=27
        for top,n in ((0x41,103),(0x42,70)):
            for i in range(8):
                schema[bytes((top,16*i+p,0))]=n
    if {a:len(v) for a,v in legacy.items()}!=schema:
        raise ValueError("Unsupported MODX source packet inventory; mixed engine or extra data")
    if legacy[bytes.fromhex("007f00")]!=b"\x01\0\0\0":
        raise ValueError("Unsupported MODX source version")


def _effect(row, n, types, forge=None, offset=None):
    if len(row)!=n or int.from_bytes(row[:2],"big") not in types:
        raise ValueError("Unverified effect type or effect packet size")
    if _h(row[:51]) not in _EFFECT_HASHES:
        if forge is None or offset is None:
            raise ValueError("Effect parameter combination needs independent verification")
        return audit_effect(row,forge,offset)
    return row[:2]+b"\0"+row[2:51]


def _build(original,forge):
    legacy=parse_dump(original,7)
    active=tuple(_part_flags(legacy))
    if not active or max(active)>=8:
        raise ValueError("Only up to eight AWM2 slots are covered")
    source_schema(legacy,active)
    # Exact record size/engine/link validation precedes indexing.
    packets=element_candidates(forge,oscillator=True)
    slots=forge[6695]
    if slots!=max(active)+1 or slots>8:
        raise ValueError("Source/Forge slot layout differs")
    cj_pin=(_h(original)==cj.ORIGINAL_SHA and _h(forge)==cj.FORGE_SHA)
    ruben_pin=(_h(original)==ruben.ORIGINAL_SHA and _h(forge)==ruben.FORGE_SHA)

    for p in active:
        for i in range(8):
            src=legacy[bytes((0x41,16*i+p,0))]
            on=bytes((32+p,0,i,0))
            osc=bytes((32+p,1,i,0))
            body=bytearray(packets[osc][12:-2])
            if src[0] not in (0,1) or src[1]!=0 or packets[on][12]!=src[0] or src[2]>7:
                raise ValueError("Unverified AWM2 enable, waveform bank or element group")
            if src[0]:
                idx=src[3]*128+src[4]
                if (_VERIFIED_WAVEFORMS | DOCUMENTED_WAVEFORMS | DOCUMENTED_INSTRUMENT_WAVEFORMS).get(idx)!=body[4]*128+body[5]:
                    raise ValueError(f"Preset waveform mapping not independently verified: Part {p+1}, Element {i+1}, legacy waveform {idx}.")
                if packets[bytes((32+p,3,i,0))][12:-2]!=pitch(src):
                    raise ValueError("Source/Forge element pitch differs")
            body[3]=src[2]
            packets[osc]=_bulk_packet(osc,bytes(body))
    for step in (part_candidates,state_candidates,_extended_state_candidates):
        packets.update(step(forge))
    arp,arp_active=_source_arp_candidates(legacy,forge)
    if tuple(i-1 for i in arp_active)!=active:
        raise ValueError("Arp and Part layout differ")
    packets.update(arp)
    motion,switches=_source_common_motion_candidates(legacy)
    packets.update(motion)
    a=bytes.fromhex("06000100")
    row=bytearray(packets[a][12:-2])
    for i,v in switches.items():
        row[i]=v
    if row[11:19]!=bytes((1,))*8:
        raise ValueError("Unverified Super Knob link switches")
    packets[a]=_bulk_packet(a,bytes(row))
    core,fields=_source_common_core_candidates(legacy,forge,audit_without_super_knob=cj_pin)
    packets.update(core)
    if cj_pin:
        a=bytes.fromhex("06000d00")
        packets[a]=_bulk_packet(a,cj._forge_sk(legacy,forge))
    packets[ruben.MIX]=ruben._mix(legacy,fields[ruben.MIX])
    controller=cj._common_controller(legacy[bytes.fromhex("304000")],forge)
    # Preserve exact previously hardware-tested Ruben omission. New offline
    # candidates use the complete source-derived controller row proven by CJ.
    if not ruben_pin:
        packets[ruben.CONTROLS]=_bulk_packet(ruben.CONTROLS,controller)
    for src,(dest,n,types) in _GLOBAL.items():
        a=bytes((6,0,dest,0))
        offset={0x41:376,0x42:432,0x43:246,0x44:302,0x46:598}[src]
        packets[a]=_bulk_packet(a,_effect(legacy[bytes((0x30,src,0))],n,types,forge,offset))
    for p in active:
        for src,dest in ((0x20,4),(0x30,5)):
            a=bytes((16+p,0,dest,0))
            offset=6701+5765*p+(282 if src==0x20 else 338)
            packets[a]=_bulk_packet(a,_effect(legacy[bytes((0x31,src+p,0))],68,_INSERT,forge,offset))
    omitted={bytes.fromhex("06000900"),bytes.fromhex("06090000")}
    if ruben_pin:
        omitted.add(ruben.CONTROLS)
    omitted.update(bytes((16+p,0,j,0)) for p in range(slots) if p not in active for j in (4,5))
    packets[VERSION]=_bulk_packet(VERSION,VERSION_120)
    packets[HEADER]=ruben._boundary(HEADER);packets[FOOTER]=ruben._boundary(FOOTER)
    schema=[(a,n) for a,n in awm2_schema(slots) if a not in omitted]
    if set(packets)!={a for a,n in schema}:
        raise ValueError("Unexpected target packet inventory")
    if any(packets[a][8:12]!=a or len(packets[a])!=n+14 for a,n in schema):
        raise ValueError("Unexpected target packet shape")
    raw=b"".join(packets[a] for a,n in schema)
    d=parse_dump(raw,13)
    if list(d)!=[a for a,n in schema] or d[VERSION]!=VERSION_120:
        raise ValueError("Unexpected target envelope")
    if d[bytes.fromhex("06000000")]!=native_name(legacy[bytes.fromhex("304000")][:20]):
        raise ValueError("Source/Forge title differs")
    if tuple(p for p in range(slots) if d[bytes((16+p,0,1,0))][0])!=active:
        raise ValueError("Source/Forge active Parts differ")
    if any(d[bytes((16+p,0,1,0))][1] for p in range(slots)):
        raise ValueError("External Part unsupported")
    for _,a,label,off,expected in candidate_fields(legacy,active):
        if d[a][off:off+len(expected)]!=expected:
            raise ValueError("Source/Forge field differs: "+label)
    diag=_candidate_fields(legacy,d,True)
    if diag["effect_routing_checked"]!=diag["effect_routing_matched"]:
        raise ValueError("Source/Forge effect routing differs")
    if diag["forge_amplitude_matches"]!=diag["checked_elements"]:
        raise ValueError("Source/Forge amplitude fields differ")
    # CJ's exact previously verified library behavior is an exception,
    # not evidence of an arbitrary non-neutral filter conversion.
    if not cj_pin and diag["forge_filter_shared_matches"]!=diag["checked_elements"]:
        raise ValueError("Source/Forge filter fields need verification")
    if _h(original)=="5979e6d005ebfd498f28a2ef156f01deee49ccaf3b841819410a836ff19c10be":
        audit_assignments(legacy,d,active)
    if ruben_pin and _h(raw)!=ruben.CANDIDATE_SHA or cj_pin and _h(raw)!=cj.CANDIDATE_SHA:
        raise ValueError("Existing verified candidate changed")
    return raw,active,cj_pin or ruben_pin


def classify(original,forge):
    """No sendable bytes or approval returned. Unknown sources stay offline."""
    try:
        raw,active,proven=_build(original,forge)
        return {"status":"hardware_verified" if proven else "offline_candidate",
                "active_parts":[p+1 for p in active],
                "packets":len(parse_dump(raw,13)),"candidate_sha256":_h(raw),
                "ready_for_midi":False}
    except (ValueError,KeyError,IndexError) as exc:
        return {"status":"unsupported","reason":str(exc),"ready_for_midi":False}


if __name__=="__main__":
    import argparse
    import json
    from pathlib import Path
    from legacy_sync_probe import read_bounded

    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original",type=Path)
    parser.add_argument("forge",type=Path)
    args=parser.parse_args()
    # Diagnostic JSON only. Never create a SysEx file or touch MIDI.
    print(json.dumps(classify(read_bounded(args.original),read_bounded(args.forge)),indent=2))
