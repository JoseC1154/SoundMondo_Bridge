# FILE: experiments/esp_balance/study.py
"""Direct indexed Forge library review. No conversion, hardware or transport."""
import json
import struct
from hashlib import sha256
from legacy_awm2_generic_trial import forge_size
from legacy_awm2_third_audit import _common_dest, _PART_DEST
from legacy_forge_readback import (_COMMON, _PART, element_candidates, state_candidates,
    _extended_state_candidates, _part_motion_lane, _controller, _performance_controller)
from experiments.role_blend.blend import _selection, _require
from synth_intelligence.attack_library import validate_balance
from legacy_sync_probe import native_name

LIMIT = forge_size(8)+24020
# Only the source/destination combinations checked in the CJ comparison.
PAIRS = {(1,84), (1,59), (8,84), (9,84), (2,63)}
LABELS = {55:"Part Volume",60:"Element Level",85:"Element Cutoff",64:"Element LFO pitch depth"}
SOURCE = {1:"Mod Wheel",2:"Aftertouch",6:"Ribbon",8:"Knob 1",9:"Knob 2",10:"Knob 3",
          17:"Assignable Switch 2"}
LABELS.update({34:"Insert B Parameter 10",51:"Part Variation Send",
               86:"Element Resonance",78:"Element AEG Release Time"})
# Target-format Part tuples only. Never put these in the general PAIRS set.
REFERENCE_ROUTES = {
    (8,34,1,192): "Knob 1 controls Insert B parameter 10. Check its effect type and meaning.",
    (9,51,1,192): "Knob 2 changes Variation send and can change the shared wet balance.",
    (6,86,1,144): "Ribbon resonance can change peaks and tone.",
    (6,60,1,112): "Ribbon changes Element Level and can reduce amplitude.",
    (17,78,0,118): "Assignable Switch 2 changes release and can affect overlapping notes.",
}


def digest(data):
    return sha256(data).hexdigest()


def _index(data):
    _require(type(data) is bytes and 112 < len(data) <= LIMIT, "Unexpected file size")
    # Directory item four. Full geometry and actual indexed Entr checked below.
    offset = int.from_bytes(data[92:96],"big")+20
    length = int.from_bytes(data[offset-4:offset],"big")
    record = data[offset:offset+length]
    _require(len(record)==length and length>_COMMON, "Incomplete indexed record")
    count = record[6695]
    _require(record[6696:6701]==bytes.fromhex("0000000100"),"Unexpected engine selector")
    validate_balance(data,record,count)
    return record,offset,count


def _controls(record, parts, blockers):
    slots = range(len(parts))
    common = {target:divmod(src-124,8) for src,target in _common_dest(slots).items()}
    allowed = {(s,_PART_DEST[d]) for s,d in PAIRS}
    routes = []
    links = []
    for p,block in enumerate([record]+parts):
        seen = set()
        for i in range(32):
            row = _controller(block,i) if p else _performance_controller(record,i)
            enabled,src,dst,bank,curve,a,b,pol,depth = (row[j]*128+row[j+1] for j in range(0,18,2))
            if not enabled:
                continue
            valid = i<16 and not bank and curve<=17 and max(a,b)<=127 and pol<=1 and depth<=255
            label = LABELS.get(dst,"unverified") if p else "unverified"
            if p:
                valid &= (src,dst) in allowed or (src,dst,pol,depth) in REFERENCE_ROUTES
            elif dst in common:
                target,knob = common[dst]
                label = f"Part {target+1} Knob {knob+1}"
                valid &= (src,knob) in {(9,0),(10,1)}
                links.append((target+1,knob+8))
            else:
                valid = False
            if not valid or (src,dst) in seen:
                blockers.append(f"Unapproved route in scope {p}, slot {i+1}, destination {dst}")
            seen.add((src,dst))
            routes.append(dict(scope=p,slot=i+1,source_id=src,source=SOURCE.get(src,"unverified"),
                               destination_id=dst,destination=label,ratio_raw=depth,
                               curve=curve,polarity=pol))
    for p,knob in links:
        if not any(r["scope"]==p and r["source_id"]==knob and r["destination_id"]==85 for r in routes):
            blockers.append(f"Unresolved Common link to Part {p}")
    return routes


def inspect(data):
    record,offset,n = _index(data)
    # Independent chain, engine, element, switch and word checks.
    elements = element_candidates(record,oscillator=True)
    state = state_candidates(record)
    extended = _extended_state_candidates(record)
    parts = [record[_COMMON+i*_PART:_COMMON+(i+1)*_PART] for i in range(n)]
    blockers = []
    # Indexed 5.1.2 Common mix starts at +62. Yamaha H0 pp. 230-231.
    # Require the complete Forge off pattern, independent of FX enable flags.
    common_sidechains = {
        name: struct.unpack_from("<H",record,62+address)[0]
        for name,address in (("variation",0x36),("insertion_a",0x3e),
                             ("insertion_b",0x40),("master",0x42))
    }
    for name,value in common_sidechains.items():
        if value!=127:
            blockers.append(f"Common {name} sidechain word {value} must be off (127)")
    if any(any(record[1708+i*71:1717+i*71]) for i in range(8)):
        blockers.append("Scene recall")
    if any(record[38:40]):
        blockers.append("Arpeggio or motion master enabled")
    # Pinned Forge template idle grid, including its dormant destination.
    if record[216:232] != bytes.fromhex("00001000010000000000000000000000"):
        blockers.append("Unrecognized Ribbon Grid state")
    summary = []
    references = set()
    warnings = ["Common sidechain words (127 = off): " +
                ", ".join(f"{name}={value}" for name,value in common_sidechains.items()) +
                ". Stored values only. Confirm routing in the original before review."]
    for i,part in enumerate(parts):
        slot = i+1
        _require(part[24:29]==bytes.fromhex("0000000051") and part[:4]==bytes.fromhex("00000015") and part[-2:]==bytes((1 if slot<n else 8,0)),
                 "Invalid Part chain")
        switches = extended[bytes((16+i,0,1,0))][12:-2]
        _require(switches[:2]==bytes((1,0)), "Missing or external Part")
        if switches[2:4]!=bytes((1,0)):
            blockers.append(f"Part {slot} muted or Keyboard Control off")
        _require(any(elements[bytes((32+i,0,k,0))][12] for k in range(8)), "No enabled Element")
        level = int.from_bytes(part[130:132],"little")
        mix = state[bytes((16+i,0,2,0))][12:-2]
        _require(1<=level<=127 and mix[16:18]==bytes((0,level)), "Invalid Part Volume")
        # v1.74 writeSharedLegacyPartFieldsIntoPartBlock. Reject any
        # non-default or opaque routing switches beyond the receive fields.
        if part[63:110]!=bytes.fromhex("0101010101010000010101010101010101010101010101010101010101010101010001010101000001010101000000"):
            blockers.append(f"Part {slot} unverified routing switches")
        side_a,side_b = struct.unpack_from("<2H",part,270)
        if (side_a,side_b)!=(127,127):
            blockers.append(f"Part {slot} insertion sidechain A/B must both be off (127)")
        arp_slots = list(struct.unpack_from("<8H",part,462))
        # _extended_state_candidates also bounds every number and rejects bank extras.
        if part[101]:
            blockers.append(f"Part {slot} Arp Play Only")
        if any(arp_slots):
            if sum(bool(v) for v in arp_slots)!=1 or max(arp_slots)>10239 or part[100]!=1:
                blockers.append(f"Part {slot} unsupported arpeggio slots")
            elif not any(record[38:40]) and not part[101]:
                references.add(slot)
                warnings.append(f"Part {slot} has a stored preset arp. It is dormant with the master "
                                "off and can start if the master is enabled. Keep it off.")
        if not mix[25] or any(part[600+16*k] for k in range(4)):
            blockers.append(f"Part {slot} dry level or secondary controller")
        if any(_part_motion_lane(part,k)[0][0] for k in range(4)) or any(part[518:528:4]):
            blockers.append(f"Part {slot} motion or LFO depth")
        name = native_name(part[4:24]).rstrip(b"\0").decode("ascii")
        summary.append(dict(part=slot,name=name,original=level,offset=offset+_COMMON+i*_PART+130,
                            sidechain_a=side_a,sidechain_b=side_b,arp_slots=arp_slots,
                            arp_switch=part[100],arp_play_only=part[101],
                            receive=dict(fc1=part[54],fc2=part[55],wheel=part[56],
                                         sustain=part[57],volume_expression=part[59])))
    routes = _controls(record,parts,blockers)
    for route in routes:
        key = tuple(route[k] for k in ("source_id","destination_id","polarity","ratio_raw"))
        if route["scope"] and key in REFERENCE_ROUTES:
            references.add(route["scope"])
            warnings.append(f"Part {route['scope']}: {REFERENCE_ROUTES[key]}")
    if references:
        if len(references)==n:
            blockers.append("All Parts must remain unchanged")
        warnings.append("Manual review only. Keep Part(s) " + ", ".join(map(str,sorted(references))) +
                        " at zero reduction. Unchanged bytes do not ensure acoustic independence. "
                        "No automatic gain approval.")
    return dict(schema="esp-balance/1",original=digest(data),record=digest(record),parts=summary,
                common_sidechains=common_sidechains,
                reference_only_parts=sorted(references),arp_master=record[38],motion_master=record[39],
                routes=routes,blockers=blockers,written=False,
                warnings=["Source and listening history are caller declarations. No playback or M6 proof.",
                          "Element Level changes amplitude. Cutoff, pressure, effects and shared sends can change the blend.",
                          "Review pedal, Volume/Expression, Super Knob and Scene response solo and together.",
                          "Same embedded name and IDs. Use a separate isolated ESP test project."] + warnings)


def review(data,intent):
    report = inspect(data)
    _require(not report["blockers"], "Blocked. Inspect the source for controller and slot findings.")
    parts = report["parts"]
    selected = _selection(intent,data,len(parts))
    _require(intent["current_sha256"]==report["original"] and len(selected)==len(parts),
             "Use the declared original only and assign every Part")
    for slot in report["reference_only_parts"]:
        _require(selected[slot][1]==0, f"Part {slot} must remain an unchanged reference")
    output = bytearray(data)
    edits = []
    for row in parts:
        role,trim = selected[row["part"]]
        value = row["original"]-trim
        _require(value>0, "Nonpositive proposed volume")
        row.update(role=role,reduce=trim,proposed=value)
        if value<=16:
            report["warnings"].append(f"Low raw volume on Part {row['part']}: {value}. Listen closely.")
        if trim:
            index = row["offset"]
            output[index:index+2] = value.to_bytes(2,"little")
            edits.append(dict(offset=index,old=row["original"],new=value))
    draft = bytes(output)
    checked = inspect(draft)
    actual = [dict(offset=i,old=a,new=b) for i,(a,b) in enumerate(zip(data,draft,strict=True)) if a!=b]
    _require(actual==edits and checked["routes"]==report["routes"] and not checked["blockers"]
             and checked["common_sidechains"]==report["common_sidechains"]
             and checked["reference_only_parts"]==report["reference_only_parts"]
             and [x["original"] for x in checked["parts"]]==[x["proposed"] for x in parts],
             "Unrelated library change")
    for edit in actual:
        output[edit["offset"]] = edit["old"]
    _require(bytes(output)==data,"Reversal failed")
    report.update(intent=intent,edits=edits,draft=digest(draft),draft_record=checked["record"])
    report["review_sha256"] = digest(json.dumps(report,sort_keys=True,separators=(",",":")).encode())
    return report,draft
