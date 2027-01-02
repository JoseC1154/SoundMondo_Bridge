<!-- FILE: experiments/zone_evidence/AUDITION.md -->
# Two isolated print checks

One approved fixture at a time. No converter, MIDI I/O, audio playback or
device access in this CLI. Use the [19-probe file](PRINT19.md) again for
stereo. Only the loop needs a new SMF. From the repository root run

```sh
python3 -B -m experiments.zone_evidence.audition stereo SK_GCS1.X7L SK_GCM1_19-Probes_120bpm_CH1.mid returned.mid stereo.wav
python3 -B -m experiments.zone_evidence.audition loop SK_GQL1.X7L SK_GQL1_short_long.mid returned-loop.mid loop.wav
```

Supply the **original** X7L matching the requested profile. Its hash binds
the comparison reference only. The CLI checks the pinned SMF against a
distinct track reexport and prints JSON with SHA-256 receipts. Reexport can
omit tempo or change note-off velocities. Inspect both and confirm actual
120 BPM. Exit 2 means invalid inputs, 1 requires review, 0 means the
provisional pattern matched. No result authenticates routing, delivery,
sample bytes, playback engine, exact runtime loop points or musical quality.

## Later supervised test

1. Obtain separate approval and backup. Check free space and a free slot,
   and exclude duplicate Performance, Waveform and Library names. Stop on
   any ambiguity, replacement, merge, existing session risk or shared
   settings change. A scratch song alone cannot isolate library storage.
2. For ESP use the existing approved Studio One real-time workflow in a
   disposable 120 BPM 4/4 song. Bridge disconnected, ESP hardware IN/OUT
   unassigned, no external routes. Use only the intended library and one
   instrument track, channel 1, low monitoring. No Store or Sync.
3. Start at bar 1 with no offsets, other events, pedals, transpose, time
   stretch, effects added or velocity processing. Export the track MIDI
   and the full stereo float32 44.1 kHz print from song zero with no
   normalization, downmix, trimming or padding. Preserve channel order.
   Listen separately for clicks, balance, held stability and release.
4. M6 requires separate authorization, a verified backup and isolated
   destination, independently logged event delivery and a confirmed
   stereo Main L/R return. Never change device mode or clock to fit this
   test. Other rates, channel mixing and unsynchronized captures are
   outside scope. Do not infer an M6 result from ESP.

## Stereo

Use bars 1–77 (152 s). Follow [PRINT19](PRINT19.md) exactly. Expect nine
centers, eight joins and two quiet exclusions. [GC](README.md) codes 9–17
belong to the left channel and 18–26 to the right. Each code indexes
lexicographic pairs of harmonics 2 through 9, zero-based. All three windows
must independently find the expected ordered pair on **each** side. The
two-dip check and strict vector match are separate supporting evidence.
Dual mono, mono-source tags, crossfeed and swaps can fail even if pitch
and levels look right. Strong filtering can also obscure real stereo tags.
The exact source ZIP regenerated in memory has SHA-256
80ba068359aff1c1ddf1b532adfebb1f7277e0e08a47f0be6b2e06a7ec3732dc.

## Loop

Use bars 1–9 (16 s). Type 0, 480 PPQ, CH1 note 60 velocity 80 at 2–3.5
and 10–14 seconds, explicit releases. The [GQ](../sample_kitchen/NAMED_LOOP.md)
center is a detuned 261.146 Hz two-harmonic tone, 88200 frames before
looping. Its natural tail ends at 1.7 s. The 29721-frame loop starts at
14400, exclusive stop 44121. Its first wrap occurs 1.00048 s after onset,
then every 0.67395 s. Expect one wrap during the short hold and five
during the long hold. Check that signal persists past the source length
only when held and that both prints settle within one second of note-off.

The carrier makes just under 176 cycles per loop. Relative to a continuous
carrier the source should therefore advance about 0.013 radians at each
wrap. Using 40 ms Hann windows every 10 ms after 200 ms, compare phases
75 ms either side of every wrap (±15 ms averages). Require each advance
within 0.006 radians, corrected phase range ≤0.025 and long-hold RMS
difference at the loop lag ≤5%. A steady tone at exactly 176 cycles per
loop can pass a lag check alone. Also require carrier spread ≤1 dB,
pitch within 0.25 Hz, h2 ratio 0.17 ±0.06, h3–12 ≤0.03, residual ≤10%,
R/L peak ratio within 1 dB of 0.67 and relative phase 0.22 ±0.08 radians.
Peak must be at least 0.001 and below 0.999, onset within 25 ms and
channel skew ≤44 frames. These are synthetic screens. Processing, clock
error or interpolation can move the tiny phase steps. A phase-matched
retrigger or a recording of an already looped signal can be indistinguishable.
The post-off levels are descriptive only. This is no test of sustain mode.

A separate per-channel continuity screen covers the attack before carrier
analysis starts. For this steady diagnostic, use every 20 ms RMS window
(882 frames, one-frame hop, about five carrier cycles) from detected onset
through the hold. Flag held_dropout below 5% of body RMS. The reference
omits the first 200 ms and last 20 ms. weakest_window_frame is relative to
detected onset. Starting with the last held window, follow the running
minimum through the first second after estimated note-off, including
windows crossing that boundary. Flag renewed_after_off when RMS more than
doubles from the minimum and exceeds 3% of the reference. The floor avoids
flagging tiny fluctuations in a quiet tail. The reported end frame of the
first such window is relative to note-off. The existing outside-gate
quiet check still applies after that second.

These provisional thresholds caught the reviewed 140 ms early silences
and a 500 ms second attack during release. They can miss short or masked
interruptions, weak renewal and phase-matched retriggers. Slow attacks,
tremolo and nonmonotonic releases can trigger review. The screen cannot
establish a particular release envelope, absence of clicks or audible
quality. release_verified remains false even on a consistent wrap pattern.

## Reading a period discrepancy

Only the long hold gets a per-channel `lag_screen`. Inspect its raw best
integer lag even if the joint `lag_advisory` is withheld. Use the same
overlap starting 0.5 seconds after detected onset for all candidates.
Minimize RMS difference divided by reference RMS over 29721 ±32 frames.
Check competing lags one through five carrier cycles either way (nearest
frame ±1). Withhold if an alternative is better or within 0.001 relative
error, if the best lag hits a search edge, or if left and right disagree.
An uninterrupted oscillator can yield a perfect lag match.

For an estimate, require the original non-wrap screens, ≤5% best-lag
error, all six steps per side within 0.006 rad of
`2π(176 − lag × 176 / 29721.35)`, and ≤0.025 rad corrected long-hold
phase range outside ±40 ms of nominal wraps. These are provisional
diagnostic bounds. Even a real period shift can trip the original
spectrum residual. Larger aliases, fractional periods and phase-matched
retriggering remain unresolved. The estimate never changes exit status,
identifies exact endpoints or establishes release behavior.

For example, 29728 frames adds 0.159 ms. The predicted phase step changes
from +0.0130 to −0.2474 rad. An otherwise identical two-harmonic signal
with h2 = 0.17 would differ by about 27% RMS at the nominal lag. A fixed
recording delay alone would shift onset without changing the period.

The [pinned converter fields](../sample_kitchen/LOOP_QUALIFICATION.md)
encode the start as 900 × 16 + 0 and the inclusive end directly as 44120
on both sides. The remainder allows sub-16 starts in this representation.
The [Yamaha Waveform Edit guide](https://manual.yamaha.com/mi/synth/montage_m/en/om02screenparameters0090.html)
does not specify an alignment rule here. Rounding the exclusive stop
44121 upward to 8, 16 or 32 frames would always give 44128. A single
measurement cannot distinguish those hypotheses or establish rounding.

For a separate future approved experiment, keep the same rate and start
14400. Compare a 44128 aligned control with exclusive stop 44101
(ceilings 44104, 44112, 44128), then offset the start to 14403 with
stop unchanged to distinguish endpoint from length rounding. Verify
each serialization and channel independently. Use separately prepared
reference models for those fixtures. This CLI remains pinned to GQL1.

## Reproduce

Set GY_STEREO and GY_LOOP to the two original library paths for the CLI
tests. Run `python3 -B -m unittest -v experiments.zone_evidence.test_audition`.
The original short/long MIDI bytes are in test_audition.MID. No Yamaha
sample data or actual recordings are included. See audition.PINS and SMF
for file fingerprints. No conversion or rehearsal checkpoint is required.
