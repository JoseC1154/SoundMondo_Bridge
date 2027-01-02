<!-- FILE: experiments/sample_kitchen/PRINT_MAP.md -->
# One supervised diagnostic print → Sample Kitchen

Offline experiment for **original GC diagnostic signals only**. No capture,
MIDI port, playback, authenticated acquisition, installer, Yamaha writer or
converter. The existing [planner](AUTO_SAMPLER.md) and [rehearsal](REHEARSE.md)
simulate takes. The [single-take validator](CAPTURE_VALIDATION.md) expects a
different two-second sine and decay. Do not attach these crops to those
checkpoints or [receipts](CAPTURE_RECEIPTS.md).

## Shortest supervised test, after separate approval

1. In an already isolated disposable session with an authorized GC fixture,
   follow the [19-probe instructions](../zone_evidence/PRINT19.md) or the
   [stereo variant](../zone_evidence/AUDITION.md). No hardware routes,
   normalization, loop, gain automation, transposition, added effects,
   channel mixing or microphone. Verify the exact Performance and a single
   track, CH1, 120 BPM 4/4 throughout, starting from song zero. Stop if
   setup would affect existing projects or library storage. Never sample
   factory sounds or unrelated recordings.
2. Keep the original 19-probe SMF and a separate unedited track reexport.
   Make **one new real-time stereo integer PCM24 or PCM16 print** at native
   44100 Hz, bars 1–77, 152 s, exactly 6703200 frames. Use standard RIFF
   format 1, 16/18-byte fmt, one data chunk, optional matching fact and
   bounded ancillary metadata. No trimming, dither added by this tool,
   retiming, padding or conversion of an earlier float master. Float32
   remains analysis-only via print19. If integer export is unavailable, stop.
3. On a trusted offline POSIX system with Python 3.11+, NumPy and trusted
   Node 22+ on PATH, run from the repository root. Use owned, stable local
   input files and an absolute private output directory (0700, no symlink
   components, hard links and fsync supported, no other writers). The flag
   declares permission to process this specific original test and save all
   nine isolated strikes with the prescribed map. Substitute SK_GCS1 and
   its own unchanged X7L together for the stereo-source version.

       work=$(mktemp -d)
       OPENBLAS_NUM_THREADS=1 python3 -B -m experiments.sample_kitchen.print_map \
         --authorized-original-diagnostic SK_GCM1 SK_GCM1.X7L \
         SK_GCM1_19-Probes_120bpm_CH1.mid returned.mid print.wav "$work"

4. Keep the JSON stdout receipt privately with the original inputs. Compare
   the archive digest and extract only into a new empty directory.
   In local Designer → Sample Kitchen → **Save or reopen a sample project**
   select the JSON and matching WAVs, review rights and press **Check WAVs
   and reopen**. Use an empty session or save your current map first.
   [Project behavior](../../docs/SAMPLE_PROJECT.md) remains unchanged.

| Exit | Result | Action |
|---|---|---|
| 0 | complete_diagnostic | SK_Nine.json and nine WAVs. Check all declarations. Portable SFZ included. |
| 1 | partial_review | Partial.json and only the WAVs without WITHHELD- reopen. No SFZ. Keep excluded crops for investigation. |
| 2 | refusal | No usable receipt. Inspect input, slot numbers or filesystem. Never rely on an interrupted output. |

A new archive is linked create-only by status and digest. Interruption may
leave a private scratch file or complete link without receipt. Preserve it.
Recovery is a deterministic rerun into a fresh directory from unchanged
inputs. No individual slot splicing, overwrite or resume from filenames.

## Evidence and limits

The library fingerprint is a reference, not proof of audio provenance.
Reuses print19 semantic event matching, ordered harmonic/level/pitch checks
on both sides, eight joins and two exclusions. A passing pattern can still
lack the envelope tags. Review strict_tag_slots, each cut's strict_tags,
note-off changes and missing tempo. Neither delivery, exact sample selection
nor physical velocity is authenticated. An artificial control without dips
can pass the harmonic check. The receipt ties each crop to its exact
half-open frame interval, ordered PCM and whole WAV SHA-256.

Only the first nine slots become stereo files. Both sides share a cut
88 frames before the earlier 1%-peak crossing, lasting 55125 frames
(1.25 s). Each one-second GC note must have quiet margins. Peak magnitude
in discarded audio, the first 44 and last 441 retained frames must be
≤0.0001 full scale. Quieter residuals may be omitted. Long releases,
extra notes and timing changes are outside scope. No normalization,
fades, gain changes, correction of source levels or independent channel
alignment. Crops retain host response and may incur velocity scaling a
second time on playback. Metadata is replaced with a plain WAV header.
In the project, each complete WAV means the *derived crop*. Keep the
separate receipt for processing history.

The same reference_worker.js inspects all nine actual crops. A withheld
hint leaves its tile empty. Conflicting pitch, all withheld, invalid input,
or repeated PCM blocks the package. Reopen checks the hashes, pitch and
declarations again. The nine-slot limit, 64 MiB map and project rules
stay intact. No claim of conversion eligibility or hardware compatibility.

## Marked diagnostic crops

Use the same command and reopen flow. When inspecting a crop individually,
choose the map root. The ordinary whole-note and Sound Match comparison
rules are unchanged. For map hints only, a failed short pitch check can
trigger two separate screens on plain 55125-frame stereo PCM at 44100 Hz.

* **Quiet PCM24.** Below 0.001 whole-file RMS, keep the crop withheld.
  Only report a possible frequency when raw pitch checks pass throughout,
  both marker signatures fit and body RMS exceeds the quiet margins by at
  least 42 dB in both channels and their average. The denominator uses at
  least one quantization step. This is contrast to the recorded margins.
  It cannot establish in-note SNR, dynamic intent or microphone noise.
  A passing quiet screen appears as quiet_marker_review_only in the cut.
  No gain change or assignment follows.
* **Brief spectral leakage.** Above or at the original floor, require
  stable raw periods and matching peaks throughout L, R and their average.
  Allow a second analysis only for isolated harmonic-band failures around
  the two known marker times, with clean surrounding frames. Infer the
  candidate from the measured median period within three cents. Fit the
  ordered harmonic pairs from [the original generator](../zone_evidence/tags.py)
  on a clean interval and check the resulting phase, level and both dip
  shapes across the whole crop. Independently align the generator's 1.5 ms
  attack and 6 ms release at a shared offset of 44–132 frames from crop
  start per side. Use this offset for the dips too. Maximum pointwise
  residual must stay within 0.8% of fundamental amplitude throughout,
  including both tapers. Outside the aligned second also require absolute
  magnitude at most 0.0001. Cancel the predicted dips on disposable analysis
  arrays and rerun the ordinary pitch test. Only agreement can yield the
  original raw median as a pitch hint. A marker conflict with the requested
  root or strike blocks assignment. The actual WAVs are never corrected.

Both screens require the margin contrast and reject clipping. They cannot
rule out arbitrarily weak components, masked interruptions or prove any
source identity. Filters, envelope changes or timing differences can prevent
a fit. Original project permissions, tile checks, hash checks and export
restrictions remain in force. Existing partial projects stay partial.
Reprocess only an authorized original diagnostic into a new directory.

## Reproduce offline

Set HG_LIBRARIES to the directory containing the exact SK_GCM1.X7L and
SK_GCS1.X7L diagnostics. Run from the root with Node and NumPy available.

    OPENBLAS_NUM_THREADS=1 python3 -B -m unittest -v experiments.sample_kitchen.test_print_map

The file-based CLI tests skip without that directory. They generate
digital controls only and exercise the existing map handlers and worker
in the simulated DOM from test_conversion_plan.cjs. No real browser,
ESP print, device or musical audition is represented.

Run **node --test test_marked_crop.cjs** for additional worker and simulated DOM cases.

Before the marker screen, the steady PCM24 harmonic-only control reopened 9/9 and reproduced the ZIP
byte for byte on simulated export. With the original GC envelope dips,
synthetic PCM16 stereo prints reopened 7/9 for GCM1 and 3/9 for GCS1.
These particular counts depend on levels, onset and the current strict
pitch windows. Expect partial recovery on real prints. Keep all rejected
files separate and inspect them. Never remove their markers to force a
pass. With the marker screen the same synthetic marked PCM16 controls reopened
9/9 in both layouts. A separate PCM24 control with quiet strikes exercises
partial recovery. No real recording was used to qualify this change.
