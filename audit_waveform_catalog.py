"""Reproduce the numeric waveform catalog from the two Yamaha Data Lists.

Inputs are pdftotext -layout outputs of the MODX and MONTAGE M Data Lists,
and the existing verified Forge v1.74 HTML. Output only facts (numeric
source/destination IDs), no manual text or samples. Ambiguous names,
SFX/loop and drum categories, and any disagreement with Forge are excluded.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

INSTRUMENT_CATEGORIES = frozenset((
    "Piano", "Keys", "Organ", "Guitr", "Bass", "Strng", "Brass", "SaxWW",
    "Pads", "CPerc", "Ethnc", "SynLd", "SyCmp",
))


def read_catalog(text, expected_count):
    rows = {}
    for page in text.split("\f"):
        if not re.match(r"^\s*Waveform List\s*\n", page):
            continue
        for line in page.splitlines():
            if not re.match(r"^\s*\d+\s{2,}", line):
                continue
            cells = [x for x in re.split(r" {2,}", line.strip()) if x != "*1"]
            if len(cells) % 4:
                raise ValueError("Unparsed Yamaha waveform list row")
            for i in range(0, len(cells), 4):
                number, name, category, subcategory = cells[i:i+4]
                number = int(number)
                if number in rows:
                    raise ValueError("Duplicate waveform number")
                rows[number] = (name, category, subcategory)
    if set(rows) != set(range(1, expected_count + 1)):
        raise ValueError("Incomplete Yamaha waveform list")
    return rows


def forge_table(html, name):
    match = re.search(rf"\b{name}\s*=\s*(\{{[^\n]*?\}});", html)
    if not match:
        raise ValueError("Missing Forge waveform mapping table")
    return json.loads(match.group(1))


def match_catalogs(source, target, forge, confidence):
    counts = Counter(source.values())
    targets = defaultdict(list)
    for i, entry in target.items():
        targets[entry].append(i)
    result = {}
    for i, entry in source.items():
        if (entry[1] not in INSTRUMENT_CATEGORIES or counts[entry] != 1
                or len(targets[entry]) != 1):
            continue
        j = targets[entry][0]
        if forge.get(str(i)) == j and confidence.get(str(i)) == "EXACT_NAME":
            result[i] = j
    return result


def ranges(mapping):
    result = []
    for i, j in sorted(mapping.items()):
        if result and i == result[-1][1]+1 and j-i == result[-1][2]:
            result[-1][1] = i
        else:
            result.append([i, i, j-i])
    return [tuple(r) for r in result]


def audit(modx, montage_m, forge_html):
    return match_catalogs(
        read_catalog(modx, 6347), read_catalog(montage_m, 7647),
        forge_table(forge_html, "LEGACY_TO_MODXM_SAFE"),
        forge_table(forge_html, "LEGACY_TO_MODXM_CONFIDENCE"),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("modx_text", "montage_m_text", "forge_html"):
        cli.add_argument(arg, type=Path)
    args = cli.parse_args()
    mapping = audit(*(p.read_text() for p in (args.modx_text, args.montage_m_text, args.forge_html)))
    print("#", len(mapping), "exact instrument waveform pairs")
    print("RANGES = (")
    for entry in ranges(mapping):
        print(f"    {entry},")
    print(")")
