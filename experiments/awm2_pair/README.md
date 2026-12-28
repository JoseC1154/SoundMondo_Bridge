<!-- FILE: experiments/awm2_pair/README.md -->
# AWM2 single-Part controls

**Hold assembly.** This read-only experiment accepts six fixed private
captures, with identities separate from any transfer allowlist. It prints
a comparison and never produces an artifact for loading. Run from the repo
root with six authorized paths. Set AWM2_CONTROLS for tests to a directory
containing exactly those six 17,522-byte SYX files (lowercase extension).

```sh
python3 -B -m experiments.awm2_pair.check "$A" "$B" "$C" "$D" "$E" "$F"
python3 -B -m unittest -v experiments.awm2_pair.test_check
```

Each has 263 unique native blocks in the expected version and order. Each
contains one enabled internal unmuted Part with Keyboard Control, full
note/velocity limits and eight preset-bank Element slots. Reported waveform
numbers are captured selectors, without inferred waveform names.

| Control | Active selectors | Common / Part routes | Part volume |
|---|---|---|---|
| Init Normal (four reads) | 6 | 0 / 0 | 100 |
| Poly Sine | 2333 | 0 / 4 | 75 |
| String Creator, Saw Strings Part | 2311, 2311, 2175 | 1 / 13 | 100 |

All 15 pairs differ in Common data. The six Init-to-Init comparisons
match all 98 Part and 40 Element blocks. They offer no distinct donor.
The two clean controls pinned by legacy_audition_candidate.py differ
only at Common mix 06 00 02 00 offset 05. Preserve that difference.
A fixed in-memory trial reduces Part 1 Volume from 100 to 75 on each
independently (MONTAGE M Data List p. 240, 10 00 02 00 offset 10 hex).
Only the low byte and checksum may differ. The inverse must restore
the exact original. This tests field isolation. No listening result or
musical improvement follows from choosing 75.

The nine cross-sound pairs differ in 123–141 blocks. Poly Sine versus
Saw Strings alone differs in 70 Common, 33 Part and 20 Element blocks,
including both insertion effects, system reverb and variation, master
effect, controller assignments and Common Scene data. All six share the
same Part zone row. The first nine Common Scene flags, lane switches
and global arp switch are zero, but sequence data differs and Init has
its Part arp switch on and nonzero preset data. Matching zone bytes do
not independently establish every external routing condition.

For a controlled positive test obtain two complete reads of the same
single-Part sound, before and after one documented intentional Part
change with identical Common, Scene, controller and unrelated settings.
Recheck dependencies and exact changed bytes before considering a new
private sound. No cross-sound transplant or direct Part writer is qualified.
