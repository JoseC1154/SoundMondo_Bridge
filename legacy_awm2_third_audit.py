"""Independent document-based checks of a one-Part AWM2 tutorial preset.

MODX Data List and MONTAGE M Data List waveform lists, effect tables and
controller destination lists (MODX pp. 178–180, M pp. 198–202).
The original tutorial wave IDs and FX ranges were recalled on hardware.
Additional S6 and Sine waveform IDs are independently matched by name.
The added ranges and assignments are offline checks, not hardware proof.
"""
DOCUMENTED_WAVEFORMS={
    2117:2311,2092:2175,  # P5 SawDown 0 dg; Med Detuned Pad R
    # MODX/MONTAGE M waveform lists: S6 Stretch pp, mp, mf, ff, Sw
    # St Pan, followed by S6 Stretch KeyOff St. Exact matching names.
    48:74,57:83,66:92,75:101,84:110,90:116,
    2139:2333,  # Sine, identical name, SynLd/Analg in both data lists
    2108:2191,2242:2436,2282:2476,  # Soft Ensemble St, Mod Bass, Noise; same names/categories
}

_RANGES={
    0:{},  # NO EFFECT / THRU; all parameters unused.
    # Reverb block SPX STAGE and variation block Delay L/R.
    # Both manuals give identical raw values and parameter meanings.
    0x0130:{1:(0,69),2:(0,10),3:(0,127),4:(0,52),5:(34,60),
            11:(0,127),12:(0,4),13:(1,127),14:(1,10),15:(1,127)},
    0x0240:{1:(1,16383),2:(1,16383),3:(1,16383),4:(1,16383),
            5:(1,127),6:(1,10),13:(4,40),14:(52,76),15:(28,58),16:(52,76)},
    # G Chorus: insert Dry/Wet from 1..127; variation has no dry/wet cell.
    0x0300:{1:(0,127),3:(0,127),4:(1,127),5:(0,127),6:(4,40),
            7:(52,76),8:(28,58),9:(52,76),10:(0,127),11:(14,54),
            12:(52,76),13:(1,120),15:(0,1)},
    0x0100:{1:(0,69),2:(0,10),3:(0,127),4:(0,52),5:(34,60),
            6:(0,31),7:(1,10),8:(1,14),9:(0,63)},
    0x0800:{1:(0,200),2:(0,200),3:(0,4),4:(0,200),5:(0,200),6:(0,1),11:(0,127)},
    0x0820:dict(enumerate([(0,29),(73,121),(0,7),(0,55)]*3+
                         [(0,124),(0,124),(0,23),(0,127)],1)),
    0x0d00:dict(enumerate([(12,84),(60,300)]+[(0,60),(20,124),(0,360)]*3+
                         [(60,124),(60,300),(60,300)],1)),
}

def audit_effect(row,forge,offset):
    """Check every value against both manuals and the original Forge row."""
    typ=int.from_bytes(row[:2],"big")
    if typ not in _RANGES or row[2]!=0:
        raise ValueError("Effect type or preset needs independent verification")
    values=[row[i]*128+row[i+1] for i in range(3,51,2)]
    if forge[offset:offset+2]!=row[:2][::-1]:
        raise ValueError("Source/Forge effect type mismatch")
    for i,v in enumerate(values,1):
        low,high=_RANGES[typ].get(i,(0,0))
        if typ==0x0300 and i==10 and offset>=6701:
            low=1  # insertion dry/wet balance, unlike system variation
        if not low<=v<=high:
            raise ValueError("Effect parameter outside shared documented range")
        pos=offset+4+2*(i-1)
        if len(forge[pos:pos+2])!=2 or int.from_bytes(forge[pos:pos+2],"little")!=v:
            raise ValueError("Source/Forge effect value mismatch")
    # MODX VCM Compressor 376 parameter 6 is only the OUT/GR meter view.
    # The M data list marks it unused. Preserve all audible parameters and
    # initialize that one non-audio cell to zero rather than writing an alias.
    if typ==0x0800:
        row=row[:13]+b"\0\0"+row[15:]
    return row[:2]+b"\0"+row[2:51]


# Corresponding names in the two manuals: Part Reverb Send, Portamento Time, Mono/Poly,
# Element Level, Pan, Fine Tune, AEG Attack, AEG Release, Cutoff, Resonance
# and Element LFO pitch depth. Source ids and target ids are not generic offsets.
_PART_DEST={49:50,51:52,52:53,54:55,56:57,59:60,60:61,63:64,67:68,74:75,77:78,84:85,85:86}
# Both manuals (MODX pp.179–180, M pp.201–202) list eight knobs
# per Part, contiguous in these exact named ranges.
def _common_dest(active):
    return {124+8*p+k:226+8*p+k for p in active for k in range(8)}

def audit_assignments(legacy,modern,active):
    if not active or tuple(active)!=tuple(range(len(active))) or len(active)>4:
        raise ValueError("Controller audit covers contiguous Parts 1–4 only")
    def rows(source,top,dest_map,common=False):
        count=0
        for i in range(16):
            src=source[i*9:i*9+9]
            dest=src[1]*128+src[2]
            row=modern[bytes((top,5,i,0))]
            found=[row[j]*128+row[j+1] for j in range(0,18,2)]
            if dest==0:
                if found[0]!=0:
                    raise ValueError("Unexpected enabled controller")
                continue
            if dest not in dest_map or src[0] not in (range(8,16) if common else (1,2,6,8,9,16)) or src[3]!=0 or src[4]>17 or src[7]>1:
                raise ValueError("Controller assignment has unverified semantics")
            # Forge v1.74 verified ratio range scaling, floor(v*255/127);
            # both instrument manuals use the same source/curve/polarity enumerations.
            exp=[1,src[0],dest_map[dest],*src[3:8],src[8]*255//127]
            if found!=exp:
                raise ValueError("Source/Forge controller assignment differs")
            count+=1
        if any(modern[bytes((top,5,i,0))][1] for i in range(16,32)):
            raise ValueError("Unexpected extra native controller")
        return count
    return {"part":sum(rows(legacy[bytes((0x38,p,0))]+legacy[bytes((0x38,0x10+p,0))],16+p,_PART_DEST) for p in active),
            "common":rows(legacy[bytes.fromhex("305100")]+legacy[bytes.fromhex("305200")],6,_common_dest(active),True)}
