"""Conservative reusable first-scope MODX AWM2 experimental audition.

No preset ID allowlist. Only the independently audited one-Part AWM2 layout,
preset wave/effect mappings, controller destinations, and disabled Arp/Scene
recall qualify. Unknowns reject before the browser can write anything.
"""
from hashlib import sha256
from legacy_awm2_compatibility import _build
from legacy_awm2_third_audit import audit_assignments
from legacy_audition_candidate import BASELINE_SHAS, audit_baseline, CONTROLS
from legacy_common_control_audit import decode_native_row
from legacy_m6_envelope import awm2_schema, VERSION, VERSION_120
from legacy_sync_probe import parse_dump

SIZES=(8682,14969,17522)
TARGET_BYTES=17418
TARGET_COUNT=261


def _words(row):
    return [row[i]*128+row[i+1] for i in range(0,len(row),2)]


def _oscillators(src, target):
    # MODX MIDI Data List p. 218; M p. 248-249. All switch bitfields,
    # oscillator parameters and reserved legacy cells are independently checked.
    for i in range(8):
        a=src[bytes((0x41,16*i,0))]
        if not a[0]:
            continue
        if a[5:8]!=b"\1\1\0" or a[20:23]!=bytes(3) or a[24] or any(a[25:27]) or a[27]>3 or any(a[30:36]) or a[36]>7 or a[39]:
            raise ValueError("Unmapped legacy oscillator reserved field")
        if a[19]>1 or a[38]>1 or a[12]>7 or a[23]>2 or not 5<=a[37]<=21:
            raise ValueError("Unmapped oscillator switch or routing")
        switch=target[bytes((32,0,i,0))]
        mask=a[27]*16384+a[28]*128+a[29]
        expected=bytes([a[0],a[19],a[38],*[a[36]>>j&1 for j in range(3)],0,
                        *[mask>>j&1 for j in range(16)],*([1]*20)])
        if switch!=expected:
            raise ValueError("Source/Forge element switches differ")
        osc=_words(target[bytes((32,1,i,0))])
        expected=[0,a[2],osc[2],1,1,0,*a[8:19],a[23],0,a[37]]
        if osc!=expected:
            raise ValueError("Source/Forge oscillator parameters differ")


def _effect_checks(src, forge):
    # Check even the hardware-known hash path against the trusted Forge
    # intermediate, not just the original source. Every parameter is covered.
    for addr,offset in [(0x41,376),(0x42,432),(0x43,246),(0x44,302),(0x46,598)]:
        _one_effect(src[bytes((0x30,addr,0))],forge,offset)
    for addr,offset in [(0x20,6701+282),(0x30,6701+338)]:
        _one_effect(src[bytes((0x31,addr,0))],forge,offset)


def _one_effect(row,forge,offset):
    if forge[offset:offset+2]!=row[:2][::-1]:
        raise ValueError("Source/Forge effect type differs")
    for idx,value in enumerate(_words(row[3:51])):
        p=offset+4+2*idx
        if int.from_bytes(forge[p:p+2],"little")!=value:
            raise ValueError("Source/Forge effect parameter differs")


def candidate(original,forge):
    if (len(original),len(forge))!=SIZES[:2]:
        raise ValueError("This first general Sync supports the recent single-Part MODX AWM2 format only.")
    source=parse_dump(original,7)
    # Build already enforces exact source inventory, formula-specific fields,
    # pure AWM2 record, wave and effect mapping, name and native packet schema.
    raw,parts,_=_build(original,forge)
    if parts!=(0,) or len(raw)!=TARGET_BYTES:
        raise ValueError("Only one AWM2 Part in slot 1 is supported for general Sync.")
    target=parse_dump(raw,13)
    if len(target)!=TARGET_COUNT or not any(source[bytes((0x41,i*16,0))][0] for i in range(8)):
        raise ValueError("Unexpected single-Part candidate")
    # The first general scope does not enable Arp or recall scenes. Because
    # Arp presets may differ on both keyboards, reject nonzero active preset
    # IDs as well as ON switches; do not silently discard the source.
    arp=source[bytes.fromhex("316000")]
    if source[bytes.fromhex("304700")][3] or arp[0] or any(_words(target[bytes.fromhex("10000600")])[34:42]):
        raise ValueError("General Sync currently requires Arpeggio off and no Arp presets.")
    scenes=source[bytes.fromhex("304c00")]
    if any(any(scenes[16*i+1:16*i+11]) or any(target[bytes((6,2,i,0))][:9]) for i in range(8)):
        raise ValueError("Scene recall is not covered by the general Sync preview.")
    if (source[bytes.fromhex("304800")][0] or source[bytes.fromhex("304a00")][0]
            or any(source[bytes.fromhex("304900")][::16])
            or any(source[bytes.fromhex("311000")][::16])
            or any(target[bytes((top,6,lane*16,0))][0] for top in (6,16) for lane in range(4))):
        raise ValueError("Active Motion Sequence lanes need independent verification.")
    if source[bytes.fromhex("315000")][0]:
        raise ValueError("External MIDI Zone settings are not covered by general Sync.")
    audit_assignments(source,target,parts)
    _oscillators(source,target)
    _effect_checks(source,forge)
    return raw


def preflight(original,forge):
    raw=candidate(original,forge)
    return {"candidate_sha256":sha256(raw).hexdigest(),"bytes":len(raw),"packets":TARGET_COUNT}


def guarded_candidate(original,forge,baseline):
    if sha256(baseline).hexdigest() not in BASELINE_SHAS:
        raise ValueError("General Sync requires the verified Init Normal (AWM2) starting state.")
    d=parse_dump(baseline,13)
    if (list((a,len(v)) for a,v in d.items())!=awm2_schema(1)
            or d[VERSION]!=VERSION_120
            or d[bytes.fromhex("06000000")].rstrip(b" \0")!=b"Init Normal (AWM2)"):
        raise ValueError("Unexpected starting state")
    audit_baseline(baseline,{})
    controls=decode_native_row(d[CONTROLS])
    if controls[0x0c] or controls[0x54]:
        raise ValueError("Unexpected reserved controller field")
    return candidate(original,forge)
