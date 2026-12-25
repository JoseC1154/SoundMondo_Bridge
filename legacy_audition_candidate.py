# SoundMondo Bridge | guarded audition candidate | source signature: smbridge-legacy-audition-v1
"""One pinned MODX Ruben Salsa candidate; no MIDI transport in this module.

The Yamaha MONTAGE M Data List pp. 220–221 permits partial relevant
Performance bulk blocks. It does not specify omitted-field initialization.
The verified baseline capture is a required prerequisite, never a byte source.
"""
from hashlib import sha256
from legacy_forge_readback import (
    element_candidates, part_candidates, state_candidates, _extended_state_candidates,
    _source_arp_candidates, _source_common_motion_candidates, _source_common_core_candidates,
)
from legacy_m6_blocks import _bulk_packet, _encode_blocks, _part_flags
from legacy_m6_envelope import awm2_schema, HEADER, FOOTER, VERSION, VERSION_120
from legacy_sync_probe import parse_dump

ORIGINAL_SHA = "d31e2e1b2d590649119cf4d50aefb62676508412f16f0c151bc18b37f6b24141"
FORGE_SHA = "efe59779868ab242f29d1281d65526c1046daf1db9a81e90711a610804eadefa"
# Both independently validated init captures have all 24 required controller
# fields identical. The second differs only at Common mix 06 00 02 00 +05
# (0 -> 16), a field overwritten by the candidate's complete mix row.
BASELINE_SHAS = frozenset((
    "903ae208ec630394aa420ccd0934300362ca07767c0fc72b3fed80f6b95b2a30",
    "a64ac469feb5d7da2974b469e4c131da53947d190167133c104c59871f21f8e4",
))
CANDIDATE_SHA = "5aaa13c648a5cae9635df898c726ef92ade891574aa06c22c9df84efe80d41d4"
SLOTS = 8
ACTIVE = (0, 1, 2, 7)
MIX = bytes.fromhex("06000200")
CONTROLS = bytes.fromhex("06000300")
OMITTED = frozenset([CONTROLS, bytes.fromhex("06000900"), bytes.fromhex("06090000")]
                    + [bytes((0x10+i,0,j,0)) for i in (3,4,5,6) for j in (4,5)])


def _boundary(address):
    if address not in (HEADER, FOOTER):
        raise ValueError("Not an edit-buffer boundary")
    body = b"\x0d" + address
    return b"\xf0\x43\x00\x7f\x1c\x00\x05"+body+bytes((-sum(body)%128,0xf7))


def _mix(legacy, fields):
    """Common mix contains no reserved cells (M data list pp.230–231)."""
    # M-only category, selection, assign monitor, audition and split defaults;
    # legacy has no corresponding Performance-level field. Rotary is off,
    # not a model-specific FX conversion. Never fill from reference bytes.
    core = legacy[bytes.fromhex("304000")]
    rev, var, ia, ib, master = (legacy[bytes((0x30,i,0))]
                                 for i in (0x41,0x42,0x43,0x44,0x46))
    del rev
    extras = {0x00:16,0x02:0,0x04:16,0x22:core[0x3b],0x24:127,
              0x2c:1,0x2e:64,0x30:64,0x36:var[0x43],
              0x3e:ia[0x43],0x40:ib[0x43],0x42:master[0x43],
              0x44:master[0x44],0x46:master[0x45],0x48:master[0x46],
              0x4a:0,0x4c:0,0x4e:60,0x50:72,0x52:84,0x54:64}
    if any(extras[k] != 127 for k in (0x36,0x3e,0x40,0x42)):
        raise ValueError("Unverified sidechain")
    if fields.keys() & extras.keys() or set(fields)|set(extras) != set(range(0,86,2)):
        raise ValueError("Incomplete or overlapping Common mix")
    words = dict(fields)
    words.update({k:bytes(divmod(v,128)) for k,v in extras.items()})
    return _bulk_packet(MIX, b"".join(words[k] for k in range(0,86,2)))


def validate_packets(packets):
    """Exact Performance-only allowlist, ordering and shape (no MIDI I/O)."""
    schema = [(a,n) for a,n in awm2_schema(SLOTS) if a not in OMITTED]
    if set(packets) != {a for a,_ in schema}:
        raise ValueError("Unexpected or missing audition address")
    for a,n in schema:
        frame = packets[a]
        if frame[8:12] != a or len(frame) != n+14:
            raise ValueError("Audition block length/address mismatch")
    raw = b"".join(packets[a] for a,_ in schema)
    decoded = parse_dump(raw,13)
    if list(decoded) != [a for a,_ in schema] or decoded[VERSION] != VERSION_120:
        raise ValueError("Invalid audition envelope")
    if decoded[bytes.fromhex("06000000")].rstrip(b"\0") != b"Ruben salsa":
        raise ValueError("Unexpected audition title")
    enabled = tuple(i for i in range(SLOTS) if decoded[bytes((16+i,0,1,0))][0])
    if enabled != ACTIVE or any(decoded[bytes((16+i,0,1,0))][1] for i in range(SLOTS)):
        raise ValueError("Unexpected active or external Part")
    if decoded[MIX][0x4a:0x4c] != b"\0\0":
        raise ValueError("Unexpected rotary enable")
    return raw


def candidate(original, forge):
    """Build pinned bytes without communicating with a MIDI device."""
    if sha256(original).hexdigest()!=ORIGINAL_SHA or sha256(forge).hexdigest()!=FORGE_SHA:
        raise ValueError("Only pinned Ruben Salsa source and Forge record allowed")
    legacy = parse_dump(original,7)
    if tuple(_part_flags(legacy)) != ACTIVE or forge[6695] != SLOTS:
        raise ValueError("Unexpected source layout")
    packets = element_candidates(forge, oscillator=True)
    packets.update(part_candidates(forge))
    packets.update(state_candidates(forge))
    packets.update(_extended_state_candidates(forge))
    for a,v in _encode_blocks(legacy,None).items():
        if a in packets and packets[a] != v:
            raise ValueError("Overlapping original and Forge blocks disagree")
        packets[a] = v
    arp, active = _source_arp_candidates(legacy,forge)
    if tuple(i-1 for i in active)!=ACTIVE:
        raise ValueError("Unexpected source Arp layout")
    packets.update(arp)
    motion,switches = _source_common_motion_candidates(legacy)
    packets.update(motion)
    a=bytes.fromhex("06000100")
    row=bytearray(packets[a][12:-2])
    for i,v in switches.items():
        row[i]=v
    packets[a]=_bulk_packet(a,bytes(row))
    core,fields = _source_common_core_candidates(legacy,forge)
    packets.update(core)
    packets[MIX]=_mix(legacy,fields[MIX])
    packets[VERSION]=_bulk_packet(VERSION,VERSION_120)
    packets[HEADER]=_boundary(HEADER)
    packets[FOOTER]=_boundary(FOOTER)
    return validate_packets(packets), fields[CONTROLS]


def audit_baseline(raw, required_controls):
    """Read-only prerequisite: clean manually selected Init Normal (AWM2).

    Reject active extra Parts, grid/rotary on, mismatched mapped controls.
    Missing fields remain unknown; this is not proof of post-send behavior.
    """
    d=parse_dump(raw,13)
    controls=d.get(CONTROLS,b"")
    if len(controls)!=86 or any(controls[k:k+2]!=v for k,v in required_controls.items()):
        raise ValueError("Baseline Common controller settings differ")
    if controls[0x40:0x42]!=b"\0\0" or d.get(MIX,b"")[0x4a:0x4c]!=b"\0\0":
        raise ValueError("Baseline ribbon grid or rotary enabled")
    active=[]
    for i in range(16):
        row=d.get(bytes((16+i,0,1,0)))
        if row is not None and (len(row)!=81 or row[0] not in (0,1) or row[1]):
            raise ValueError("Invalid baseline Part")
        if row and row[0]:
            active.append(i)
    if active!=[0] or any(a[0]>=0x30 for a in d):
        raise ValueError("Baseline is not a single internal AWM2 Part")
    flag=d.get(bytes.fromhex("06090000"),b"")
    if len(flag)!=8 or flag[:2]!=b"\0\0":
        raise ValueError("Baseline motion control flag not off")
    return {"active_parts":[1], "mapped_controller_fields":len(required_controls),
            "rotary_off":True, "motion_control_flag_off":True,
            "safe_to_send":False}


def guarded_candidate(original, forge, baseline):
    """Single experimental trial. Fail closed before returning any MIDI bytes.
    
    The exact independently captured initialized state is a prerequisite only;
    never incorporate its bytes into the generated Performance.
    """
    if sha256(baseline).hexdigest() not in BASELINE_SHAS:
        raise ValueError("Select Init Normal (AWM2), light PART VOLUME, set Super Knob to 512, and retry. The current sound does not match the verified starting state.")
    d = parse_dump(baseline,13)
    if (list((a,len(v)) for a,v in d.items()) != awm2_schema(1)
            or d[VERSION] != VERSION_120
            or d[bytes.fromhex("06000000")].rstrip(b" \0") != b"Init Normal (AWM2)"):
        raise ValueError("Invalid clean starting Performance")
    raw, controls = candidate(original, forge)
    audit_baseline(baseline, controls)
    if len(raw) != 83983 or sha256(raw).hexdigest() != CANDIDATE_SHA:
        raise ValueError("Converted audition differs from the verified source-derived candidate")
    return raw
