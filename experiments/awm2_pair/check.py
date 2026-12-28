# FILE: experiments/awm2_pair/check.py
"""Six-capture offline comparison. No output sound or general eligibility decision."""
import argparse
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

from legacy_m6_envelope import VERSION, VERSION_120, awm2_schema
from legacy_sync_probe import parse_dump

EXPECTED = {
    '318a7e35c48d2237f2c302a5f79106e7f469bd635a4a5f2288fa3be741d66ec0',
    '3ffdc006a0b158216ccc5fde4e4f0164ff4f05126e9956eb4fa31f23aacbe7e5',
    '66d6185cf25d177c8f8514f31554f74f157c33cb752488cf8e56f879bfa27317',
    '7ea2415c274dc85464fd449e78787cf3ca5ec0a770e0f94dc98765babf64e5e2',
    '903ae208ec630394aa420ccd0934300362ca07767c0fc72b3fed80f6b95b2a30',
    'a64ac469feb5d7da2974b469e4c131da53947d190167133c104c59871f21f8e4',
}
MIX = bytes.fromhex('10000200')


def _parse(raw):
    if type(raw) is not bytes or len(raw) != 17522:
        raise ValueError('Wrong input size')
    d = parse_dump(raw, 13)
    if [(k, len(v)) for k, v in d.items()] != awm2_schema(1) or d[VERSION] != VERSION_120:
        raise ValueError('Unexpected AWM2 inventory or version')
    return d


def _volume_check(raw, d):
    # Fixed experiment on the two pinned clean Init controls. Part Volume
    # word at offset 10h (Data List p.240). No donor bytes are copied.
    if d[MIX][16:18] != bytes((0, 100)):
        raise ValueError('Wrong baseline volume')
    start = sum(len(v)+14 for k, v in list(d.items())[:list(d).index(MIX)])
    low, check = start+29, start+106
    trial = bytearray(raw)
    trial[low] = 75
    trial[check] = -sum(trial[start+7:check]) % 128
    expected = dict(d)
    expected[MIX] = d[MIX][:17] + bytes([75]) + d[MIX][18:]
    if (_parse(bytes(trial)) != expected or
            [i for i, (a, b) in enumerate(zip(raw, trial)) if a != b] != [low, check]):
        raise ValueError('Trial escaped field boundaries')
    trial[low] = 100
    trial[check] = (trial[check]-25) % 128
    if trial != raw:
        raise ValueError('Inverse failed')


def report(inputs):
    records = {}
    for raw in inputs:
        d = _parse(raw)
        digest = sha256(raw).hexdigest()
        if digest not in EXPECTED or digest[:8] in records:
            raise ValueError('Unknown or repeated source')
        records[digest[:8]] = (raw, d)
    if len(records) != 6:
        raise ValueError('Six distinct controls required')
    profiles = {}
    pairs = []
    for name, (raw, d) in sorted(records.items()):
        if name in ('903ae208', 'a64ac469'):
            _volume_check(raw, d)
        waves = []
        for i in range(8):
            osc = d[bytes((32, 1, i, 0))]
            if any(osc[:2]):
                raise ValueError('Non-preset waveform')
            if d[bytes((32, 0, i, 0))][0]:
                waves.append(128*osc[4]+osc[5])
        profiles[name] = dict(active_waves=waves, volume=d[MIX][17],
            arp=[d[bytes((6,0,1,0))][9], d[bytes((16,0,1,0))][71]],
            assignments=[sum(v[1] for k,v in d.items() if k[:2]==bytes((t,5))) for t in (6,16)],
            enabled_lanes=sum(v[0] for k,v in d.items() if k[1]==6))
    for a,b in combinations(sorted(records),2):
        x,y = records[a][1],records[b][1]
        diff = [k for k in x if x[k] != y[k]]
        pairs.append(dict(pair=[a,b], changed=len(diff),
                          common=sum(k[0]==6 for k in diff),
                          part=sum(k[0]==16 for k in diff),
                          engine=sum(k[0]==32 for k in diff)))
    return dict(profiles=profiles, pairs=pairs, reversible_init_trials=2, qualified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs=6, type=Path)
    args = parser.parse_args()
    try:
        inputs = []
        for path in args.files:
            if not path.is_file():
                raise ValueError('Expected regular files')
            with path.open('rb') as f:
                inputs.append(f.read(17523))
        print(json.dumps(report(inputs), sort_keys=True))
    except OSError:
        parser.error('Unable to read input')
    except ValueError as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
