<!-- FILE: docs/VARIABLE_RENDER_STUDY.md -->
<!-- SoundMondo Bridge | variable render study | source signature: smbridge-variable-protocol-v1 -->
# Relative level in variable instrument renders

**Proposed experiment only.** No renderer, session reader, gain permission,
automatic correction or new route into [gain.py](GAIN_CALIBRATION.md).
[Exact delay diagnosis](REPEAT_LATENCY.md) and all published comparisons
retain their existing meanings. A failure there stays recorded. The study
asks whether one locked change reliably moves two level measures in one
defined population. Sound preservation is a separate unresolved question.

## Private reported observations

These are aggregate results from five unchanged Studio One ESP comparisons.
They were reported privately and were not independently replicated here.
Each lag is in samples, positive when the second render was later.
Shape is the maximum normalized descriptor distance. Residual is the
maximum absolute sample difference after alignment, in full-scale units.

| Pair | Lag | RMS change (dB) | Raw shape | Aligned shape | Residual |
|---|---:|---:|---:|---:|---:|
| FM-X A/A2 | +31 | −0.002786 | 0.003903 | 0.00001336 | 0.001028 |
| FM-X A/A3 | +47 | −0.003490 | 0.004533 | 0.00006877 | 0.005275 |
| FM-X A2/A3 | +17 | −0.000704 | 0.002441 | 0.00007095 | 0.005273 |
| Piano A/A2 | +3 | −0.001057 | 0.000938 | 0.000911 | 0.011874 |
| Piano fresh loads | +28 | +0.026019 | 0.004104 | 0.003779 | 0.004182 |

Both channels agreed on a unique offset within each comparison. No edge
loss was reported. All five failed exact equality. Alignment reduced the
FM-X distances more than the piano distances. The three FM-X comparisons
reuse three takes and cannot count as three independent replications.
The cause remains unknown. Exclude these observations from margin selection,
training and confirmation. Retain the [raw audio comparison](AUDIO_ANALYSIS.md#compare-a-private-pair-of-wav-exports),
[delay diagnostic](REPEAT_LATENCY.md) and [gain restrictions](GAIN_CALIBRATION.md).

## Optional six-render fixed-phase pilot

Ordinary Bridge use requires neither this exploratory pilot nor the
56-render research protocol below. The pilot only characterizes repeat
variation. It cannot authorize gain changes or supply confirmatory data.

For a separately authorized offline session, choose a simple sustained
patch with a verifiable fixed oscillator start phase and retrigger setting.
Record the displayed settings and reset procedure. If phase control cannot
be verified, report that limitation and leave the fixed-phase question open.
Lock volume, patch, host, routing, transport start, note, velocity and export
window to the same paired WAV protocol. Disable modulation and effects.

1. Make three unchanged exports in one continuous session without reloading.
   Allow complete decay before each identical transport start.
2. Make three more unchanged exports, independently reloading or resetting
   the same state before each pass. Use one documented method for all three
   and verify the settings after every reset.
3. Keep the groups separate. Within each group report level and peak ranges,
   raw timing, shape, channel lags and residuals relative to its first pass.
   Retain ambiguous outcomes and stop on failed safety or integrity checks.
   Three passes cannot establish independence or isolate a mechanism.
   Group order and elapsed time may also explain differences.

## Scope and independence

1. Pre-register one patch, engine/build, host, load policy, routing, meter
   version, note, velocity, controllers, window, target relative shift T,
   two verified settings and fixed limits. Treat fresh-load and continuous
   playback as distinct populations. Never pool patches. Hold all controls
   except Performance Volume fixed. Use the [eight second export](AUDIO_ANALYSIS.md#compare-a-private-pair-of-wav-exports)
   with one steady note. If the sound needs a longer gate or tail, stop and
   predefine another protocol. No instrument connection is needed.
2. Require a trusted local operator or audited acquisition log binding each
   pass to job, block, random order, independent reset, timestamps, displayed
   readback, actual render configuration and PCM hash. Recompute measures
   from authorized exports locally. Reject unknown identities, mixed labels,
   reused pass IDs, changed settings, missing records, nonfinite fields,
   unaccounted duplicates, cached exports or unverifiable independence.
   Matching hashes warrant review and cannot establish separate renders.
   A caller flag or file hash alone cannot attest provenance. Keep simulation,
   software and instrument evidence separate. Never move private PCM.
3. First characterize unchanged A with **12 independent A/A pairs** (24
   renders), using dummy treatment labels and the same reset and timing
   schedule intended for confirmation. Record signed differences, median,
   median absolute deviation, extremes, raw tracks and feature distributions.
   Inspect order, time trends, cyclic modulation and clusters. Stop for
   unresolved drift or multimodality, any failed quality screen, absolute
   median dummy bias ≥0.25 or any absolute dummy difference ≥0.5 on either
   level measure. These are proposed feasibility checks only. A clean pilot
   cannot establish independence or a tail probability.
4. Freeze a single candidate determined outside this study. Use **16 new
   independent matched A/B blocks** (32 renders). Randomize AB or BA by
   independent fair coin per block before collection. Pair within nuisance
   conditions such as load context. Reset identically between passes, allow
   complete decay, prevent carryover, and independently sample the intended
   modulation states between blocks. If many passes share a session effect,
   use independent sessions as blocks or restrict the claim and redesign.
   Stop on material order dependence, drift, unexplained new baseline behavior
   or unknown reset semantics. Never count frames, channels or overlapping
   differences as replicates. No early success, replacing failures, extra
   draws or tuning on confirmation. Cap at 56 renders per study. Failure or
   changes require separate review before a new study. No parameter search.
   See [NIST randomized blocks](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm).

## Raw measurements and stopping rules

Keep unaltered full exports and record sample timing, onset, channel lags,
confidence margins, drift, residuals, attack and tail on every pass. Report
aligned numbers only as a secondary explanation. No shifting, time warping,
normalization, trimming or gain fitting for the primary measurements.
Inconclusive timing or material onset changes block any preservation claim.

- Require the existing per-file format, silence, noise, dropout, pitch,
  release and peak checks. Reject evidence of clipping anywhere upstream.
  Keep sample peaks strictly below −1 dBFS and any tighter project ceiling.
  Also require every channel across the full export to stay below a
  predeclared true-peak ceiling (pilot proposal −3 dBTP or tighter) with
  meter error allowance. Use an independently validated true-peak meter.
  Missing readings block the study. Never average away peak violations.
  A sample peak is insufficient. Future strikes, chords and downstream
  processing can still exceed the observed maxima.
- Primary level measures are stereo RMS over 2.100–2.900 s in dBFS and
  relative K-weighted energy over 2.000–3.000 s. For the latter filter
  continuously from file start, sum L and R mean square, and take 10 log10
  of the B/A power ratio. This is a custom fixed-window difference. Do not
  label it gated integrated LUFS. Report separate 400 ms momentary traces
  and attack, sustain and release levels. A 3 s short-term window includes
  substantial silence or release on this task. Verify meter behavior against
  reference tests before using real data. See [ITU-R BS.1770-5](https://www.itu.int/rec/R-REC-BS.1770-5-202311-S/en)
  and [EBU Tech 3341](https://tech.ebu.ch/docs/tech/tech3341.pdf).
- For each endpoint sort the 16 paired errors B minus A minus T. Report
  median, MAD, extremes and the fourth through thirteenth order-statistic
  interval. For independent identically distributed continuous block errors
  its median coverage is 1 − 2 × (1 + 16 + 120 + 560)/65536 = 97.8729%.
  Union bound across the two prespecified endpoints gives at least 95.7458%
  simultaneous coverage. No independence between endpoints is required.
  See [NIST TN 2119](https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2119.pdf#page=41).
  Retain ties, bound rounding and meter uncertainty outwards, and withhold
  the inference if the sampling assumptions cannot be defended.
- Pilot engineering budget only: allocate half a 1 dB single-pair error
  budget to median error. Require both expanded intervals strictly inside
  (−0.5, +0.5) dB, every expanded absolute error below 1 dB and each
  shift interval (add T back) separated from zero in the intended direction
  by more than the largest corresponding absolute sham difference. For a
  zero target test stability only. Predefine independent meter error bounds
  and add both pass bounds for a difference. Missing bounds, inconclusive
  intervals or excessive dispersion mean stop. These limits are hypotheses
  for blinded listening validation, neither standards nor audibility claims.
  Median intervals do not bound individual future errors. No extrapolation
  across targets, settings, velocities or repeated candidate selection.

## Separate sound-preservation veto and adversarial validation

Even a favorable result may only say **relative level consistent in this
study**. Report timing, headroom, provenance and sound preservation separately.
Leave preservation indeterminate until independent validation fixes descriptor
limits. Never set tolerances by taking the largest observed private residual.
Equal energy can mask an entirely different patch.

- Compare unchanged and changed distributions with gain removed only for
  secondary descriptors. Preserve raw waveforms locally. Inspect polarity,
  channel residuals, harmonic ratios, multi-resolution spectral bands,
  pitch trajectory in cents and tracker confidence, onset and rise times,
  transient/sustain ratio, normalized envelope, decay, modulation depth/rate,
  stereo balance, side energy, interchannel correlation and mono cancellation.
  Missing or ambiguous tracks, unexplained systematic shifts or new outliers
  veto preservation. Check signed changes as well as distances. A lack of
  statistical significance is insufficient evidence of equivalence.
- Development plan: use seed 2026 for tuning and a locked disjoint seed set
  for evaluation. Generate isolated analytic tones with randomized oscillator
  phase, mild vibrato, tremolo, stereo spread, release and timing. Include
  identical controls and known gain-only controls. Test common ±1, 31, 47,
  48 and 49 sample offsets, half-sample ties, per-channel skew, time drift
  and attack-only delays. Keep raw timing visible even if alignment is exact.
- At matched RMS inject altered harmonics, phase resets, swapped asymmetric
  channels, polarity reversal, detuning, slower attack, tremolo changes,
  compression, soft saturation, intersample overs, truncation, silence and
  dropouts. Include repeated hashes, replayed IDs, forged readbacks, missing
  passes, clustered errors and motion tied to render order. Require hard
  rejection of integrity and safety failures. Require detection or abstention
  on changed sounds. Include realistic weak effects and report missed cases.
- Freeze minimum changes of interest through independent blinded loudness-
  matched listening across registers and velocities, with a separate normal
  gain audition. Validate each fault family on 300 independent synthetic
  batches, reporting false acceptance, false rejection and abstention by
  severity. Zero misses in 300 gives a one-sided 95% upper bound of
  1 − 0.05^(1/300) ≈ 0.994% for that sampled family alone. Check positive
  controls for a useful resolution rate so blanket abstention cannot qualify.
  Before broader claims predefine multiplicity handling and repeat privately
  on held-out authorized materials. No such validation has happened here.

## Executed sensitivity check

Run `python3 -B experiments/sound_match/variable_study.py` with NumPy.
The reported run used Python 3.12.16 and NumPy 2.3.5.
The script reads no inputs and generates only synthetic scalar errors. It
exercises one interval at a time without acquisition or safety checks.
It cannot authorize a gain change. With seed 2026 and 10,000 batches per case:

| Median error | Independent SD | Shared batch SD | Intervals inside ±0.5 | Covering population median |
|---:|---:|---:|---:|---:|
| 0 | 0.1 | 0 | 10000 | 9782 |
| 0 | 0.5 | 0 | 5579 | 9774 |
| 0.5 | 0.1 | 0 | 110 | 9793 |
| 0.6 | 0.1 | 0 | 0 | 9790 |
| 0.6 | 0.1 | 0.3 | 2798 | 1977 |

A shared offset made 27.98% of out-of-band batches look favorable in this
example. More repeats in one correlated group cannot fix that design failure.
