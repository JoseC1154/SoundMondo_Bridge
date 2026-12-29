<!-- FILE: synth_intelligence/SOFT_ATTACK.md -->
# One-Part keyboard recipe

The only brief is **soften the keyboard attack**. Aim for a gentler onset
without changing preset waves, gain, velocity sensitivity, note coverage,
pitch, release or effects. This is a small variation of the supplied MODX
source. It does not create a new instrument from scratch.

## Evidence and limits

See the [verified source offsets](../docs/SOUND_DESIGN.md), Yamaha's
[MODX Data List](https://data.yamaha.com/files/download/other_assets/2/1192592/modx_en_dl_d0.pdf)
and [MONTAGE M Data List](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf).
The Yamaha MODX Element table lists 31h as release time and 32h/33h
as initial/attack levels. See also [p. 217 in this third-party mirror](https://www.manualowl.com/m/Yamaha/MODX7/Manual/521229?page=217).
Page numbering may differ by edition. The Yamaha PDF above is the primary
source. Require initial strictly below attack, independently of release.

For zero-based Element e on Part 1, the MODX amplitude envelope attack
time is the byte at payload offset 2Dh of 41 e0 00. The independent
`legacy_m6_awm2.amplitude` translation skips reserved byte 2Ch and widens
it to word 08h of 20 02 0e 00. The recipe adds four raw steps to a
short rising envelope (old value 0–24). Both numbers are design choices.
Neither milliseconds nor actual softness, loudness or headroom are known.

Require an explicitly authorized, known playable, single-Part keyboard
source (8,682 bytes) and its matching verified Forge v1.74 DPFM record
(14,969 bytes). The CLI cannot authenticate ownership or converter provenance.
Use the existing pinned converter separately. No network or instrument
access is performed. Do not supply native M6 captures or library files.

The normal independent candidate checks run first. Further restrictions
require one full-range unmuted keyboard Part on Main L&R, Part glide off,
nonzero master and Part levels, and at least one enabled Element with a
nonzero stored level. Every enabled Element must use an internal preset,
have ordered note and velocity limits, no key-on delay and a short rising
AEG. Preserve splits and quiet layers. The checks cannot establish actual
playable coverage across every note and velocity.

Use the same explicit options in both CLI steps below.

- If Common Portamento is on, require `--common-portamento-off` to turn
  it off for normal keyboard playing (30 40 00 offset 3Ah, native
  06 00 01 00 byte 0). Omit this flag when already off.
- For any enabled assignment require `--reviewed-controls` after reviewing
  the source and confirming intentional control effects. This is a caller
  declaration. It cannot bypass the existing assignment or switch audit.
  The MODX Controller Box destination table (pp. 178–180) identifies
  Element Level (59) and Element AEG Attack Time (74). See also the
  [third-party mirror of p. 179](https://www.manualowl.com/m/Yamaha/MODX8/Manual/521231?page=179).
  Any Part route to 74 rejects the source regardless of switch mask or
  review. The report lists non-neutral Level slots selected by each
  Element's switch mask (1Bh–1Dh).
  A zero-level Element requires a selected Level route with raw ratio
  other than 64. That condition alone cannot demonstrate audibility.
  Check curve, polarity, Common knob links and rest positions.
  Unknown active mappings fail even with review declared.

Other than the listed fields and their packet checksums, every byte stays
unchanged. Other controls, labels, pedal behavior and musical intent need the
[full control preflight](../docs/SOUND_DESIGN.md#required-control-preflight).
No new controller is programmed. Keep unused routes unassigned. Do not
infer that preserved controls are neutral.

## Private local workflow

From the repository root use a trusted local directory outside Git.
Supply the independently confirmed source digest, and use a new directory.

```sh
python3 -B -m synth_intelligence.soft_attack source.syx source.bin \
  --authorized-sha256 "$SOURCE_SHA256" --brief "soften the keyboard attack" \
  --new-directory private-v1
```

Keep the original. The new directory contains `soft-attack-draft.syx`
(legacy MODX with the same embedded name) and `manifest.json`. The manifest
includes zero-based absolute byte offsets and old/new values for all
changed bytes. To undo, use the original or restore all old bytes in a
copy of the exact draft and compare SHA-256 with the source digest.

The draft is pending conversion. Obtain a fresh verified Forge record
for that draft, then run the independent comparison.

```sh
python3 -B -m synth_intelligence.soft_attack source.syx source.bin \
  --authorized-sha256 "$SOURCE_SHA256" --brief "soften the keyboard attack" \
  --verify private-v1/soft-attack-draft.syx draft.bin
```

Verification regenerates the exact draft, reruns both compatibility
checks and compares every ordered native payload allowing only the
expected attack words and optional Common switch. It prints JSON and never exports native bytes.
The normal Bridge checks, baseline, Port 1 selection, explicit consent
and temporary-only workflow still apply. Check the attack across several
velocities and compare stock gain and headroom before accepting a sound.

Run `python3 -B -m unittest synth_intelligence.test_soft_attack`.
Synthetic wire tests use a stand-in for the conversion stage on successful
paths. The genuine gate must reject the placeholder. A real positive test
requires both conversion records and the authorized source. No real
render, M6 recall or independent listening result is established.

## Library evidence

This check applies only to the [Forge v1.74 writer](https://raw.githubusercontent.com/YSFCforge/ysfc-forge/refs/heads/main/tools/ysfc_forge_sysex_converter_v1_74.html)
at the SHA-256 pinned in `bridge.py`. It makes no general Yamaha file-format
claim. The evidence comes from `buildLegacyAwm2Y2L`, `rebuildContiguousPerfYsfc`,
`makeEntrData`, `finalizePerformanceArtifact`, `makeDpfm` and `ysfcDirectory`.
The four reported single-Part exports corroborate the 38,975-byte case.
The two trimmed names determine the variable Entr length.

For this layout, the 64-byte header declares 48 directory bytes and a
241-byte gap. Every section must start where the preceding one ends.
EPFM has one Entr indexing one DPFM Data payload at relative offset 12.
The ID, engine, Part mask, save counter relation, search text and all
record lengths must agree. The complete 14,969-byte payload must equal
the independently checked draft record. Static fingerprints cover the
header, gap and entire ESYS, EFVT, DSYS and DFVT chunks from the writer's
fixed AWM2 template. No template data is included here. Other layouts
require separate evidence. The local receipt binds bytes to this request,
without attesting to converter provenance or acoustic results.
