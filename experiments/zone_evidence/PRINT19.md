<!-- FILE: experiments/zone_evidence/PRINT19.md -->
# Checking one SK_GCM1 audition

Read-only local analysis of three existing authorized files. Run from the
repository root with Python 3.10+ and NumPy. Use regular single-link files.

```sh
python3 -B -m experiments.zone_evidence.print19 SK_GCM1_19-Probes_120bpm_CH1.mid returned.mid print.wav
python3 -B -m unittest -v experiments.zone_evidence.test_print19
```

1. Confirm the mono SK_GCM1 Performance, isolated ESP instrument track,
   channel 1, no other instrument or hardware routes, no added processing,
   transpose, velocity transforms or normalization. Confirm constant 120 BPM
   in the song. Supply the **original** 224-byte diagnostic SMF (SHA-256
   `6b48d5b715d78c7e6760cc88caa544a2dd3c239ba574cab9ca9891c8e3391698`)
   and a distinct reexport of the single track from song zero. The report
   cannot establish export provenance or what the plugin received.
2. Use the full 152 s real-time stereo print from zero through bar 77 at
   4/4, without downmix, padding, rate conversion or trimming. Require
   6,703,200 frames at 44.1 kHz IEEE float32 RIFF format 3. Optional fact
   must match. Other accepted metadata is bounded and opaque. Up to 128
   chunks, 1 MiB overhead. No microphone, player or MIDI device access.
3. Read the one JSON object on stdout. Exit 2 means unusable inputs or
   mismatched MIDI. Exit 1 requires reviewing slot/channel issues. Exit 0
   means harmonic and timing consistency for the 17 active probes plus
   quiet exclusions. A quiet slot alone cannot establish note delivery.
   Check the reported off-velocity differences separately for release
   effects. Tempo absent in a reexport requires independent DAW confirmation.

SMF 0 or 1, PPQ timing, up to 64 KiB, 16 tracks and 512 events per track.
One note-bearing track. Text, time signature and key metadata are ignored.
Only an initial 120 BPM on track zero or no tempo is supported. Unexpected
controllers, system data and other metadata stop analysis. Compare exact
rational beats, allowing different PPQ and running status. A velocity-zero
note-on is a release. All 19 strikes start at beat 4 + 16 × zero-based slot,
last three beats and have two seconds of initial quiet per eight-second
slot. Slot onset_s is scheduled, channel onset_frame is measured within
that slot. One-shot sound length varies with transposition.

## Evidence levels

The [GC fixture](README.md) uses these ordered harmonics at nominal
amplitude ratios 0.12 and 0.09 relative to the fundamental.

| Root | v40 | v80 | v120 |
|---|---|---|---|
| 48 | 2,3 | 2,4 | 2,5 |
| 60 | 2,6 | 2,7 | 2,8 |
| 72 | 2,9 | 3,4 | 3,5 |

After these nine centers, check 54/55 and 66/67 at v80, then MIDI 60 at
v60/61 and v100/101, then quiet 47/73 at v80. The same GC zone function
selects expected roots and strikes. Each side independently ranks h2–h12
at 20%, 50% and 80% of the expected sound length. Require the expected
ordered pair in each window, ratios 0.09–0.15 and 0.065–0.115, third at
most 0.015 and relative residual at most 0.10. These exploratory margins
allow moderate filtering while excluding weak or competing markers.
They are specific to this synthetic probe.

Estimate dominant pitch independently with a Hann-windowed interpolated
FFT over the central 75%, within five cents. Check 1% peak onset within
25 ms, stereo skew within 1 ms, duration within 5%, all 20 RMS bins at
least 5% of peak, quiet lead and tail. Active peak must reach 0.001 and
remain below 0.999. Exclusion ceiling is 0.001 peak. There is no guarantee
against small alterations between windows or other sounds sharing tags.

Separately, strict_tag_slots counts active slots where both channels meet
the existing GC three-window identification and two-dip marker criteria
against the same mono source. It counts tags alone. The original strict
dry checker still requires matching channel layouts and waveform checks.
A processed stereo print of mono samples cannot receive that dry pass.
No result authenticates the source, engine, PCM or subjective quality.
Future stereo-source, loop and hardware protocols need separate reference
signals, timing and qualification. No hardware test is implied.
