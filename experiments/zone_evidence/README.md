<!-- FILE: experiments/zone_evidence/README.md -->
# Nine-zone audio evidence

Read-only single-print consistency check for the original FC mono and FR stereo
[diagnostic ZIPs](../sample_kitchen/MOSS.md). Input is one already available
authorized test print and the unchanged ZIP. No converter, playback, device
access, writes, automatic gain or source authentication. Results here are
synthetic only. No ESP or M6 playback has been evaluated with this code.

## Local check

Use Python 3.10+ with existing NumPy on POSIX. From the repository root,
point SK_FC_ARCHIVE and SK_STEREO_ARCHIVE at the respective SK_Nine.zip
files, and PRINT at a separate test WAV. Use regular single-link files.

```sh
python3 -B -m experiments.zone_evidence.check "$SK_STEREO_ARCHIVE" "$PRINT" --note 60 --velocity 40 --rate 44100 --channels 2 --processing dry
python3 -B -m unittest experiments.zone_evidence.test_check
PYTHONPATH=experiments/sound_match python3 -B -m unittest experiments.sound_match.test_compare experiments.sample_kitchen.test_capture_validation experiments.sample_kitchen.test_mapping
```

The ten original-archive tests skip unless both fixture variables are set.
The other four tests use no files. SK_FC_ARCHIVE must match
`6e77fe4cf8daa480164e785bcaa8173409f55b604a8354588c1fbd133716e2e4`,
SK_STEREO_ARCHIVE must match
`ccbe262c0f1f1f6e4f5a4cd8d069e551aa988ba221aeb50348e7550f03effce7`.
ZIP identity is checked before parsing. The existing moss validator checks the
manifest, exact map and WAV inventory. No arbitrary samples are accepted as references.

## Conditions for a future separately approved test

* Isolate a single dry one-shot, no loop, layered voice, pedal, effects,
  normalization or time stretch. Document routing and actual note/velocity
  independently. Leave processing at the default unknown if any doubt remains.
* The print must be exactly eight seconds. One event starts at 2 s and is
  held through the entire sample (allow 1.5 s). Include quiet lead and tail.
  These are diagnostic conditions, separate from the gain and capture protocols.
  Declare the native rate. Stereo accepts the existing Sound Match strict WAV
  subset at 44.1/48 kHz (PCM16/24 or float32). Mono requires plain PCM16 at
  44.1 kHz. No padding, downmixing, channel swaps or capture resampling.
  Use the actual channel count. Stereo prints of FC cannot qualify in this version.
* Centers are notes 48/60/72 × velocities 40/80/120. Key ranges are 48–54,
  55–66, 67–72 and velocity ranges 1–60, 61–100, 101–127. Try boundaries
  separately. Note 47 or 73 should be quiet. Bracket exclusions with known
  active controls because silence could also mean a disconnected path.
  Velocity 0 is excluded. A passing center does not validate adjacent keys.
* Exit 0 means **pass** for the declared signal comparison only. Exit 1
  means **uncertain**, including quiet exclusions, ambiguous tags, processing
  or shape mismatch. Exit 2 means **fail** for inconsistent evidence or an
  invalid test. Investigate routing, truncation and processing before attributing
  any failure to sample selection. No result proves which device, oscillator,
  sample file, velocity message or conversion produced the audio.

## Decision and limits

The source notes are abrupt and nearly stationary. There is little independent
attack identity. The first of 20 RMS bins checks attack consistency and all
bins check the envelope relative to whole-note RMS. Deviations above 0.04
(first) or 0.06 (any) withhold a pass. The 1% peak edges must start within
25 ms of target, agree across channels within 1 ms and fit natural playback
duration within 3 ms. Loss of over 5% fails the timing protocol. Signals
below 0.001 peak or at least 0.999 peak fail active controls. Quiet exclusions
use a 0.001 ceiling.

For in-map notes, a separate absolute check covers the quiet lead and tail
on every channel, even when activity stays below 1% of the main peak.
The permitted interval starts 25 ms before 2 s and ends at 2 s plus the
predicted sample duration, 25 ms onset allowance and 3 ms release allowance.
Each allowance rounds down to whole frames. The start is inclusive and the
end exclusive. A peak magnitude above 0.001 full scale outside that interval
fails the single-note protocol. The report gives frame boundaries and per-channel
peaks in input order. This diagnostic ceiling cannot establish a device noise
floor or rule out smaller signals or extra events within the allowed interval.
A failure can indicate background noise or a long release as well as another
note. The relative onset, duration and shape checks still apply.

Each ordered channel has three Hann windows of about 167 ms at 20%, 50%
and 80%. Compare harmonics 2–12 relative to the fundamental against every
reference channel in the declared map. Candidate triples are root, strike
and zero-based channel. The strongest reference tag must reach 0.05.
Worst-window Euclidean distance must be at most 0.01 with a runner-up gap
of at least 0.025. A dominant peak outside 1 Hz or unexplained RMS fraction
over 0.018 withholds a pass. Clearly inconsistent dominant frequencies in
all windows fail. A different clear tag or channel order fails dry comparison.
The final check fits one positive scalar and a shared alignment across the
whole print's active note. It requires at most 2.5% relative RMS error in
each channel against an interpolated reference at the expected transposition.
Only the comparison template is interpolated. The input stays unchanged.
Thresholds are engineering screens validated on digital controls, with no
measured hardware error rates. Timing, filtering, stereo balance or envelope
changes can make a correct instrument inconclusive.

Synthetic tests on the two pinned packages gave 8/9 mono and 9/9 stereo
center passes with a common attenuation and delay. All 36 wrong-strike
comparisons stayed below pass. Four interpolated 48 kHz stereo boundary
probes passed under the same playback model. These probes test arithmetic,
not an independent sampler implementation. The FC 60/80 sine has no reliable
secondary tag. Removing another sample's harmonic can mimic it. Also, FR left
and FC can share harmonic patterns after gain scaling. Always verify package
and channel provenance separately. For a future independent fixture, give
every cell and side two distinct overtone ratios plus a short, low-depth,
cell-specific amplitude marker. Requalify that new map separately before use.
