# FILE: experiments/zone_evidence/tags.py
"""Original GC diagnostic signals. No audio input, playback or instrument access."""
import argparse
from io import BytesIO
from itertools import combinations
from pathlib import Path
import wave
from zipfile import ZipFile, ZipInfo

import numpy as np

from experiments.sample_kitchen import moss

PINS = {
    "e47e30e0bd21df34f197e44fc50498b23158a28e1c5b770d818cd9f2b8f22001": 1,
    "80ba068359aff1c1ddf1b532adfebb1f7277e0e08a47f0be6b2e06a7ec3732dc": 2,
}
NAMES = {1: "SK_GCM1", 2: "SK_GCS1"}
PAIRS = tuple(combinations(range(2, 10), 2))
RATE = 44100


def signals(channels):
    moss.require(type(channels) is int and channels in NAMES)
    t = np.arange(RATE)/RATE
    # Tapered ends, no loop. Two short dips carry a separate base-six code.
    edge = np.minimum(1, t/.0015)*np.minimum(1, (1-t)/.006)
    dips = [np.cos(np.pi*np.clip((t-mid)/.044, -.5, .5))**2 for mid in (.35, .65)]
    files, zones, regions = {}, {}, []
    for i, (root, lo, hi) in enumerate(moss.ROOTS):
        phase = 2*np.pi*440*2**((root-69)/12)*t
        for j, (strike, soft, loud) in enumerate(moss.STRIKES):
            sides = []
            for side in range(channels):
                code = i*3+j + (0 if channels == 1 else 9*(side+1))
                a, b = PAIRS[code]
                k, l = divmod((code*7) % 30, 6)
                marker = 1-(.18+.10*k)*dips[0]-(.14+.10*l)*dips[1]
                signal = (np.sin(phase+.6) + .12*np.sin(a*phase) + .09*np.sin(b*phase))
                sides.append((.10, .19, .28)[j]*edge*marker*signal)
            payload = np.rint(32768*np.column_stack(sides)).astype('<i2').tobytes()
            name = f"SK{root}v{strike}.wav"
            buf = BytesIO()
            with wave.open(buf, 'wb') as out:
                out.setparams((channels, 2, RATE, RATE, "NONE", ""))
                out.writeframes(payload)
            files[name] = buf.getvalue()
            zones[root, lo, hi, soft, loud] = payload
            regions.append(f"<region> sample={name} pitch_keycenter={root} lokey={lo} hikey={hi} "
                           f"lovel={soft} hivel={loud}\n")
    files[NAMES[channels]+".sfz"] = "".join(regions).encode("ascii")
    return files, zones


def archive(channels):
    files, _ = signals(channels)
    out = BytesIO()
    with ZipFile(out, "w") as z:
        for name, raw in files.items():
            info = ZipInfo(name)
            info.create_system = 0
            info.external_attr = 0o600 << 16
            z.writestr(info, raw)
    return out.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("output", type=Path)
    folder = parser.parse_args().output
    folder.mkdir(mode=0o700)
    for count, label in NAMES.items():
        data = archive(count)
        moss.require(PINS.get(moss.sha(data)) == count, "generator drift")
        with (folder/(label+".zip")).open('xb') as target:
            target.write(data)
        print(label, len(data), moss.sha(data))
