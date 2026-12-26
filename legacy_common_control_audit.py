"""Offline Common controller-row audit (not a MIDI encoder).

MONTAGE M Data List p.231; MODX Data List p.197; Forge v1.74's
writeLegacyPerformanceMasterSwitches / legacyKnobValueToModern.
All 43 native words are accounted for, but the 19 non-source fields
must not be synthesized from observed captures or assumed defaults.
"""
from legacy_sync_probe import parse_dump

ADDRESS = bytes.fromhex("06000300")
# offset: (semantic field, documented maximum, documented default).
# Ribbon grid destination/steps have contextual limits not captured here.
SCHEMA = {
    0x00: ("ribbon_cc",95,16), 0x02: ("breath_cc",95,2),
    0x04: ("foot1_cc",96,11), 0x06: ("foot2_cc",96,96),
    0x08: ("assign_switch1_cc",95,86), 0x0a: ("assign_switch2_cc",95,87),
    0x0c: ("reserved_0c",7,0), 0x0e: ("motion_trigger_cc",95,89),
    **{0x10+2*i: (f"assign_knob{i+1}_cc",95,17+i) for i in range(8)},
    **{0x20+2*i: (f"assign_knob{i+1}_value",1023,512) for i in range(8)},
    0x30: ("knob_mode",3,3), 0x32: ("common_knob_function",14,1),
    0x34: ("multi_knob_function",4,0), 0x36: ("groove_knob_function",7,0),
    0x38: ("awm2_knob_function",17,0), 0x3a: ("drum_knob_function",14,0),
    0x3c: ("fmx_knob_function",21,0), 0x3e: ("anx_knob_function",31,0),
    0x40: ("ribbon_grid_mode",2,0), 0x42: ("ribbon_grid_part",16,16),
    0x44: ("ribbon_grid_destination",16383,0),
    **{0x46+2*i: (f"ribbon_grid_step{i+1}",16383,0) for i in range(5)},
    0x50: ("slider_mode",1,0), 0x52: ("view_mode",6,0),
    0x54: ("reserved_54",16383,0),
}
CC_MAP = {**{i*2: 0x43+i for i in range(6)},
          0x0e:0x4a, **{0x10+2*i:0x4b+i for i in range(8)}}
KNOB_MAP = {0x20+2*i:0x53+i for i in range(8)}
MAPPED = frozenset(CC_MAP.keys() | KNOB_MAP.keys() | {0x50})


def decode_native_row(row):
    """Return validated observed words, not writable values or defaults."""
    if len(row)!=86 or any(v>127 for v in row):
        raise ValueError("Malformed native Common controller row")
    values = {offset: row[offset]*128 + row[offset+1] for offset in SCHEMA}
    for offset,v in values.items():
        if v>SCHEMA[offset][1]:
            raise ValueError(f"Native controller field {SCHEMA[offset][0]} exceeds range")
    return values


def verify_source_fields(core, forge):
    """Verify the 24 mapped words independently of full Common core parsing."""
    if len(core)!=94 or any(v>127 for v in core) or len(forge)<200:
        raise ValueError("Malformed source or Forge Common row")
    fields = {dst: core[src] for dst,src in CC_MAP.items()}
    for dst,src in KNOB_MAP.items():
        v=core[src]
        fields[dst]=v*8 + (max(0,v-64)>>3)
    fields[0x50]=core[0x1d]
    for dst,v in fields.items():
        if v>SCHEMA[dst][1]:
            raise ValueError(f"Source controller field {SCHEMA[dst][0]} exceeds range")
        if dst<0x30 and int.from_bytes(forge[152+dst:154+dst],"little")!=v:
            raise ValueError(f"Forge controller field {SCHEMA[dst][0]} differs")
    # Slider is checked from source directly, not asserted against an unknown
    # Forge UI field. Hold CC at 0x49 has no verified native counterpart;
    # legacy knob mode 0x1c must not be mapped to a guessed modern enum.
    return fields


def audit(original, forge, native=None):
    classic=parse_dump(original,7)
    fields=verify_source_fields(classic[bytes.fromhex("304000")],forge)
    report={"mapped_words":len(fields), "forge_verified_words":len(fields)-1,
            "reserved_words":2,"other_native_words":17,
            "native_row_words":len(SCHEMA),"ready_for_midi":False}
    if native is not None:
        values=decode_native_row(parse_dump(native,13)[ADDRESS])
        report["source_matches"]=sum(values[k]==v for k,v in fields.items())
        report["source_differences"]=[SCHEMA[k][0] for k,v in fields.items() if values[k]!=v]
        report["unmapped_non_default"]=[SCHEMA[k][0] for k in SCHEMA.keys()-MAPPED
                                          if values[k]!=SCHEMA[k][2]]
    return report
