# FILE: experiments/zone_evidence/print19.py
"""Read-only SK_GCM1 print comparison. No MIDI I/O or source authentication."""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import struct

import numpy as np

from . import check as gc, tags
from experiments.sample_kitchen.moss import MIB, read, require, sha

SOURCE = "6b48d5b715d78c7e6760cc88caa544a2dd3c239ba574cab9ca9891c8e3391698"
RATE = 44100
FRAMES = RATE*152
PROBES = ([(n,v) for n in (48,60,72) for v in (40,80,120)]
          + [(n,80) for n in (54,55,66,67)] + [(60,v) for v in (60,61,100,101)]
          + [(47,80),(73,80)])


def vlq(data, i):
    value = 0
    for j in range(4):
        require(i < len(data) and (j > 0 or data[i] != 128), "invalid MIDI delta")
        byte = data[i]
        i += 1
        value = 128*value + (byte & 127)
        if byte < 128:
            return value, i
    raise ValueError("oversized MIDI delta")


def parse(raw, *, holds=None):
    probes = PROBES if holds is None else [(60,80)]*len(holds)
    require(14 <= len(raw) <= 65536 and raw[:8] == b"MThd\0\0\0\6", "invalid MIDI header")
    fmt, count, ppq = struct.unpack_from(">3H",raw,8)
    require((fmt == 0 and count == 1 or fmt == 1 and 1 <= count <= 16)
            and 0 < ppq < 32768, "expected PPQ format 0 or 1")
    pos, tracks, tempos = 14, [], []
    for track in range(count):
        require(raw[pos:pos+4] == b"MTrk" and pos+8 <= len(raw), "missing track")
        size = int.from_bytes(raw[pos+4:pos+8],"big")
        pos += 8
        data = raw[pos:pos+size]
        pos += size
        require(len(data) == size, "truncated track")
        i = tick = running = 0
        notes = []
        for _ in range(512):
            delta,i = vlq(data,i)
            tick += delta
            require(i < size, "missing MIDI event")
            if data[i] >= 128:
                running = data[i]
                i += 1
            if running == 255:
                running = 0
                require(i < size,"missing meta type")
                kind = data[i]
                length,i = vlq(data,i+1)
                body = data[i:i+length]
                i += length
                require(i <= size,"truncated meta")
                if kind == 47:
                    require(not length and i == size,"invalid end of track")
                    break
                if kind == 81:
                    require(track == tick == 0 and body == b"\x07\xa1\x20" and not tempos,
                            "expected one initial 120 BPM or no tempo")
                    tempos.append(120)
                else:
                    require(1 <= kind <= 9 or (kind,length) in ((88,4),(89,2)),
                            "unsupported MIDI metadata")
                continue
            require(running in (128,144) and i+2 <= size, "only channel 1 notes supported")
            note,vel = data[i:i+2]
            require(max(note,vel) < 128, "invalid MIDI data")
            notes.append((Fraction(tick,ppq),running == 144 and vel > 0,note,vel))
            i += 2
        else:
            raise ValueError("too many MIDI events")
        if notes:
            tracks.append(notes)
    require(pos == len(raw) and len(tracks) == 1 and len(tracks[0]) == 2*len(probes),
            "expected exactly one note track with planned strikes")
    offs = []
    for j,(note,velocity) in enumerate(probes):
        on,off = tracks[0][2*j:2*j+2]
        beat = 4 + 16*j
        require(on == (beat,True,note,velocity) and off[:3] == (beat+(3 if holds is None else holds[j]),False,note),
                f"note, strike, beat or duration mismatch at slot {j+1}")
        offs.append(off[3])
    return dict(format=fmt,ppq=ppq,tempo_bpm=120 if tempos else None,off_velocities=offs)


def midi(source, export):
    require(sha(source) == SOURCE,"wrong source MIDI")
    return compare_events(source,export)


def compare_events(source, export, holds=None):
    require(source != export,"identical files cannot demonstrate reexport")
    original, returned = parse(source,holds=holds), parse(export,holds=holds)
    return dict(source=original, reexport=returned, channel=1, beats_held=3 if holds is None else holds,
                note_on_and_duration_match=True, off_velocity_changes=[
                    i+1 for i,(a,b) in enumerate(zip(original["off_velocities"],returned["off_velocities"]))
                    if a != b], tempo_evidence="initial_120" if returned["tempo_bpm"] else "absent",
                song_bpm_assumed=120, delivery_verified=False)


def decode(raw):
    """Long-print subset of compare._decode. Keep the existing eight-second bound intact."""
    return _decode(raw, FRAMES)


def _decode(raw, frames):
    require(12 <= len(raw) <= frames*8+MIB and raw[:12] == struct.pack(
        "<4sI4s",b"RIFF",len(raw)-8,b"WAVE"),"invalid RIFF or size")
    pos = 12
    fmt = fact = False
    x = None
    for _ in range(128):
        if pos == len(raw):
            break
        require(pos+8 <= len(raw),"short chunk")
        tag,n = struct.unpack_from("<4sI",raw,pos)
        begin = pos+8
        pos = begin+n+n%2
        require(pos <= len(raw),"truncated chunk")
        if tag == b"fmt ":
            require(not fmt and n in (16,18) and raw[begin:pos] == struct.pack(
                "<HHIIHH",3,2,RATE,RATE*8,8,32)+bytes(n-16),"expected 44100 stereo float32")
            fmt = True
        elif tag == b"fact":
            require(not fact and n == 4 and struct.unpack_from("<I",raw,begin)[0] == frames,
                    "wrong fact count")
            fact = True
        elif tag == b"data":
            require(fmt and x is None and n == frames*8,"expected one exact-length print")
            x = np.frombuffer(raw,"<f4",frames*2,begin).reshape(-1,2)
        else:
            require(tag in (b"LIST",b"JUNK",b"bext",b"iXML",b"PAD ") and
                    (tag != b"LIST" or n >= 4),"unsupported WAV chunk")
    require(pos == len(raw) and x is not None and np.isfinite(x).all(),"invalid audio")
    return x


def references():
    _, zones = tags.signals(1)
    samples = {gc.zone(k[0],k[3]):np.frombuffer(p,"<i2")[:,None]/32768 for k,p in zones.items()}
    refs = {cell:[gc.features(y[:,0],RATE,gc.frequency(cell[0]))] for cell,y in samples.items()}
    return refs,samples


def pitch(y):
    spectrum = abs(np.fft.rfft(np.hanning(len(y))*y,131072))
    k = int(spectrum.argmax())
    if k in (0,len(spectrum)-1):
        return None
    a,b,c = np.log(np.maximum(1e-15,spectrum[k-1:k+2]))
    return float((k + (.5*(a-c)/(a-2*b+c) if a-2*b+c else 0))*RATE/131072)


def channel(y, note, cell, refs, samples, *, side=None):
    bank = 0 if side is None else side+1
    pairs_bank = tags.PAIRS[9*bank:9*bank+9]
    peak = float(abs(y).max())
    issues = []
    obs = dict(gc.levels(y), issues=issues, clipping_risk=peak >= .999)
    if peak >= .999:
        issues.append("clip")
    if cell is None:
        if peak > gc.QUIET:
            issues.append("active_exclusion")
        return dict(obs,quiet=peak <= gc.QUIET)
    if peak < gc.QUIET:
        issues.append("quiet_or_missing")
        return obs
    hits = np.flatnonzero(abs(y) > peak*.01)
    start,end = int(hits[0]),int(hits[-1])+1
    obs.update(onset_frame=start,end_frame=end)
    hz = gc.frequency(note)
    duration = round(RATE*gc.frequency(cell[0])/hz)
    delta = RATE*gc.ONSET_MS//1000
    if abs(start-2*RATE)>delta or abs(end-start-duration) > .05*duration:
        issues.append("timing_or_duration")
        return obs
    if max(abs(y[:2*RATE-delta]).max(),abs(y[2*RATE+duration+delta:]).max()) > gc.QUIET:
        issues.append("extra_activity")
    body = y[start:start+duration]
    if min(gc.rms(z) for z in np.array_split(body,20)) < .05*peak:
        issues.append("interrupted")
    ratios,_,residual,_ = gc.features(body,RATE,hz)
    dips = gc.marker(body,RATE,hz)
    hint = gc.marker_check(ratios,dips,refs,samples)
    identified, _ = gc.identify(ratios,refs)
    measured = pitch(body[duration//8:7*duration//8])
    cents = 1200*math.log2(measured/hz) if measured else None
    if cents is None or abs(cents)>5 or residual>.10:
        issues.append("pitch_or_residual")
    # Rank independently of the requested cell. Retain all three observations.
    pairs = []
    for row in ratios:
        order = np.argsort(-row)
        pair = tuple(int(v)+2 for v in order[:2])
        pairs.append(pair)
        if (not .09 <= row[order[0]] <= .15 or not .065 <= row[order[1]] <= .115
                or row[order[2]] > .015 or pair not in pairs_bank):
            issues.append("ambiguous_harmonics")
    index = PROBES[:9].index(cell)
    expected = pairs_bank[index]
    if any(p != expected for p in pairs):
        issues.append("unexpected_pair")
    obs.update(pitch_hz=measured,cents=cents,expected_pair=expected,pairs=pairs,
               ratios_h2_to_h12=ratios.tolist(),max_window_residual=float(residual),
               dips=dips.tolist(),marker_hint=hint,strict_tag_agreement=bool(
                   hint == identified == (cell,side or 0)),issues=list(dict.fromkeys(issues)))
    return obs


def assess(source, export, raw):
    events = midi(source,export)
    x = decode(raw)
    refs,samples = references()
    return summarize(x,refs,samples,events,sha(raw),sha(export),False)


def summarize(x,refs,samples,events,wav_hash,export_hash,stereo):
    slots = []
    for j,(note,v) in enumerate(PROBES):
        cell = gc.zone(note,v)
        chunk = x[j*8*RATE:(j+1)*8*RATE].astype(float)
        channels = [channel(y,note,cell,refs,samples,side=i if stereo else None)
                    for i,y in enumerate(chunk.T)]
        starts = [c["onset_frame"] for c in channels if "onset_frame" in c]
        skew = len(starts)==2 and abs(starts[0]-starts[1])>RATE*.001
        slots.append(dict(slot=j+1,note=note,velocity=v,beat=4+16*j,onset_s=2+8*j,
                          expected_zone=cell,channels=channels,onset_skew=skew,
                          consistent=not skew and not any(c["issues"] for c in channels)))
    ok = all(s["consistent"] for s in slots)
    return dict(schema="gc19/1", fixture=tags.NAMES[2 if stereo else 1],
                pattern="ordered stereo tags" if stereo else "mono tags in stereo print",
                consistent_centers=sum(s["consistent"] for s in slots[:9]),
                consistent_joins=sum(s["consistent"] for s in slots[9:17]),
                quiet_exclusions=sum(s["consistent"] for s in slots[17:]),
                strict_tag_slots=sum(all(c.get("strict_tag_agreement",False) for c in s["channels"])
                                     for s in slots[:17]),
                status="harmonics_consistent" if ok else "review_required",
                hashes=dict(source=SOURCE,reexport=export_hash,wav=wav_hash),midi=events,
                slots=slots,rate=RATE,frames=len(x),processing="unknown",
                strict_dry_pass=False,source_authenticated=False,pcm_identity_verified=False,
                engine_verified=False,subjective_audition_verified=False)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False,description=__doc__)
    for key in ("source","reexport","wav"):
        parser.add_argument(key,type=Path)
    args = parser.parse_args()
    try:
        result = assess(read(args.source,65536),read(args.reexport,65536),read(args.wav,FRAMES*8+MIB))
    except (ValueError,OSError,struct.error) as exc:
        print(json.dumps(dict(status="invalid",reason=str(exc) if isinstance(exc,ValueError)
                              else "unreadable input")))
        return 2
    print(json.dumps(result,allow_nan=False))
    return int(result["status"] != "harmonics_consistent")


if __name__ == "__main__":
    raise SystemExit(main())
