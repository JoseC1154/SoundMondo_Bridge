# Offline-only CJ Worship Pad effect comparison. Does not build a send sequence.
"""Validate six new effect rows against vendor tables and the Forge intermediate.

Yamaha MODX Data List pp. 144, 146-148; MONTAGE M pp. 157, 159-161.
The same types and active parameter ordinals/ranges are documented. Unused
fields must be zero; G Chorus variation dry/wet is not an insertion balance.
Do not add these types to the hardware-audition allowlist on this evidence alone.
"""
from legacy_sync_probe import parse_dump

_EQ = {13:(4,40),14:(52,76),15:(28,58),16:(52,76)}
_RANGES = {
    0x0100: {1:(0,69),2:(0,10),3:(0,127),4:(0,52),5:(34,60),
             6:(0,31),7:(1,10),8:(1,14),9:(0,63)},
    0x0300: {1:(0,127),3:(0,127),4:(1,127),5:(0,127),6:(4,40),
             7:(52,76),8:(28,58),9:(52,76),10:(0,127),11:(14,54),
             12:(52,76),13:(1,120),15:(0,1)},
    0x0210: {1:(0,19),2:(0,19),3:(1,127),4:(0,4),5:(1,10),
             6:(1,127),10:(1,127),**_EQ},
    0x0200: {1:(1,16383),2:(1,16383),3:(1,127),4:(0,4),5:(1,10),
             10:(1,127),**_EQ},
}


def _compare_row(source, record, offset, expected_type, size):
    if len(source) != size or any(v > 127 for v in source):
        raise ValueError("Invalid legacy effect row")
    if int.from_bytes(source[:2], "big") != expected_type or source[2] != 0:
        raise ValueError("Unexpected effect type or preset")
    if record[offset:offset+2] != source[:2][::-1]:
        raise ValueError("Forge effect type differs")
    values = tuple(source[i]*128 + source[i+1] for i in range(3,51,2))
    ranges = _RANGES[expected_type]
    for i, value in enumerate(values, 1):
        lo, hi = ranges.get(i, (0,0))
        if not lo <= value <= hi:
            raise ValueError(f"Effect parameter {i} outside documented range")
        pos = offset + 4 + 2*(i-1)
        if len(record[pos:pos+2]) != 2 or int.from_bytes(record[pos:pos+2],"little") != value:
            raise ValueError(f"Forge effect parameter {i} differs")
    return len(values)


def audit_cj_effects(original, forge):
    """One offline diagnostic with no MIDI bytes or readiness assertion."""
    classic = parse_dump(original,7)
    if len(forge) != 39788 or forge[6695] != 4:
        raise ValueError("Expected four-slot AWM2 Forge record")
    rows = [(bytes.fromhex("304100"),376,0x0100,71),
            (bytes.fromhex("304200"),432,0x0300,72)]
    rows += [(bytes((0x31,0x30|p,0)),6701 + 5765*p + 338,
              0x0210 if p%2==0 else 0x0200,68) for p in range(4)]
    checked = sum(_compare_row(classic.get(a,b""),forge,o,t,n) for a,o,t,n in rows)
    return {"effect_rows":len(rows),"parameters_exact":checked,"ready_for_midi":False}
