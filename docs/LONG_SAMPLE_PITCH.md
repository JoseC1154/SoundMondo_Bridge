<!-- FILE: docs/LONG_SAMPLE_PITCH.md -->
# Long isolated note inspection

Select a permitted isolated WAV in Sample Kitchen and run the inspector.
The existing short-note estimator covers at most 48 overlapping 4,096-frame
windows (100,352 frames). Stretching the hop to fit longer spans would leave
untested gaps. For longer active spans in files up to 20 seconds, the worker
can return a separate frequency hint. Choosing expected MIDI root 48, 60 or
72 before analysis extends the file budget for this hint to 30 seconds.
The root declaration never steers pitch estimation.
There is no source, root, velocity, tuning standard or instrument identification
and no Yamaha format or playback validation.

## Assignment preview

1. Declare the expected root before analysis for PCM24 or takes longer than
   two seconds. Short PCM16 takes still allow choosing the root on the grid.
2. Analyze the whole plain integer WAV, choose the matching tile and confirm
   its strike and root. A withheld estimate, a pitch difference above 35 cents,
   silence, clipping or a mismatched declaration prevents assignment. The
   measured frequency is advisory. Acoustic instruments with ambiguous
   fundamentals can still be refused.
3. All nine slots share one sample rate (44.1 or 48 kHz) and channel count
   (mono or stereo). The first take locks the bit depth until the map
   is empty. Exact interleaved sample copies with changed RIFF padding
   are refused. Other transformations can evade duplicate checks.
4. Session entries share the transferred original buffers, with a cumulative
   64 MiB WAV limit including headers and padding. Replacement subtracts
   the outgoing slot. Nine 18.172 s stereo PCM24 takes at 44.1 kHz fit,
   while nine 30 s stereo PCM24 takes exceed the cap. The selected take and temporary
   analysis memory are separate. One 30 s stereo PCM24 WAV at 48 kHz
   takes 8,640,044 bytes, decoded float channels 11,520,000 bytes and
   the mono cross-check up to 5,760,000 bytes. With a full map and one
   pending replacement these buffers total at most 93,028,908 bytes
   (64 MiB + 8,640,044 + 11,520,000 + 5,760,000). The 64 MiB cap
   leaves room for these transient buffers. At 48 kHz, nine 30 s stereo
   PCM16 takes with 44-byte headers fit. Larger inspection-only WAVs can use up to
   32 MiB input plus 23,040,000 decoded bytes, without a long hint over
   30 seconds of activity. Worker scratch, browser
   overhead and garbage collection add memory. The inspector keeps its
   32 MiB and 60 s input limits. Trim limits are separate.
   Clearing the map releases its references. Clear the inspector separately
   or leave Sample Kitchen to release both.

## Download a trimmed copy

Analyze a plain mono or stereo integer WAV at 44.1 or 48 kHz. The editor
accepts PCM16 through 60 seconds and PCM24 through 30 seconds. A root
declaration is optional for trimming. Float32, extra chunks and extended
headers remain analysis-only where the inspector can read them.

Shorten the range by entering whole frames. The start is included and the
end is excluded. Keep at least 0.2 seconds, then choose **Download trimmed
WAV**. Save under a new name. The original file and session tiles stay
unchanged. To assign the copy, analyze it separately.

The download uses a 44-byte header copy and a byte view over the exact
interleaved source frames. The browser snapshots the selected bytes in
a Blob on the user click. A 30-second stereo PCM24 input at 48 kHz is
8,640,044 bytes and a shortened download is smaller. At most one trim
URL is retained, revoked after one second or on range or source reset.
This cannot recall a download already handed to the browser. Odd mono
PCM24 payloads receive a zero padding byte counted in RIFF size only.
No fades or level changes are applied. Hard cuts may click.

## Evidence and bounds

* Peak, RMS and full-scale counts include the entire original file. Clipping
  or RMS below −60 dBFS prevents a hint. First through last samples exceeding
  0.001 absolute amplitude in either channel define one inclusive span.
  All intervening frames are checked, including any dips. Outside margins
  remain unverified. The worker reports exact frame bounds (end exclusive).
* Every channel and stereo mean must pass the existing periodicity and Hann
  spectrum checks with at least half overlap and both edges included. Require
  a dominant fundamental (≥70% power), ≥98% harmonic concentration, ≤1%
  below, FFT and period agreement within 0.8% and global frequency spread
  under 0.5%. The advisory uses an absolute Hann power floor of
  (0.0002 × 4096)² and ≥1% of the strongest view per window. This lets a
  decay approach the activity threshold without scaling the floor to the
  initial strike. At 48 kHz the cap is 468 windows by default or 703 with a map root, each with up to three views. The
  existing 15-second worker timeout can still interrupt slow machines.
* Short rectangular windows of at least 10 ms or two cycles overlap by at
  least half. Compare the waveform with linearly interpolated delayed copies.
  Squared difference divided by combined energy must be ≤0.02 after one
  period and ≥1 after half a period. The first demands close repetition,
  the second rejects high positive correlation at twice the frequency.
  These conservative engineering thresholds can reject strong harmonics,
  transients, vibrato, beating strings and noisy tails. Tiny events,
  buried layers and changes below the activity threshold can escape detection.

## Reproduction

Run `CHROMIUM_PATH=/path/to/chromium python3 -B -m unittest test_map_pcm test_long_sample test_sample_note test_session_map test_sample_trim`
from the repository root with the existing Python test environment and Node
with global File support. All fixtures are mathematical isolated tones.
No recording is bundled.

A separate manual check of the VCSL CC0 Steinway B NoSus Close C4 vl3 rr1
at revision `c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e` yielded 801,389
frames, stereo PCM24 at 44.1 kHz, peak −4.77 and RMS −32.65 dBFS. The
inspector withheld pitch. The first left window had a 522.55 Hz peak,
261.78 Hz period estimate and only 38% fundamental power. Independent
one-second channel spectra peaked at 523 and 262 Hz. A local correlation
peak near middle C alone cannot establish continuous pitch through this decay.

## Manual review for changing harmonics

The local inspector can show **Manual review only** after a strict refusal.
Check the octave by ear, inspect the indicated section and analyze a separate
dry isolated take for mapping. The interval marks the longest run of windows
with strong fundamental energy. It is not a recommended edit or a guarantee
that trimming would qualify. The selected root can produce a mismatch warning
after estimation. It cannot set the measured frequency.

This optional worker reply is outside the sample used for assignment.
It never fills the strict fields, enables a tile or changes saved projects.
Project reopening requests only the original analysis. Below 80 Hz is outside
the strict estimator. The grid still uses MIDI 48, 60 and 72.

### Evidence limits

* Consider only files lasting 1–6 seconds with at least 0.8 s of activity.
  Reject full-scale samples or RMS below −60 dBFS. Check the complete span
  between first and last samples exceeding 0.001, including internal dips.
  Quieter margins outside the span are unverified.
* Limit the additional pass to 140 overlapping 4,096-frame windows per
  channel and stereo mean. Require the independent period estimate in
  120–550 Hz throughout, overall spread below 0.5%, at least 98% harmonic
  power, at most 1% below and at least 15% in the first and third combined.
  Retain the channel balance check and absolute frame floor. The strongest
  peak must agree within 0.8% with one of the first four harmonics.
* All views must share a continuous 0.6 s interval with fundamental power
  at least 70% and the strongest peak at the fundamental. Also require
  evidence of changing dominance elsewhere. Persistent octave dominance
  alone cannot qualify.
* Full-period normalized residual must stay at or below 0.02 except for
  the first attack window, capped at 0.10 with the first six averaging
  at most 0.02. Half-period residual must reach 0.25 throughout to check for
  odd harmonics. Compare both boundary cycles with their neighbors using
  a local lag search within about 8%. Require correlation of at least 0.8
  and lag agreement within 1.5% or one sample, whichever is larger.
* These are conservative engineering screens. Octave ambiguity, very short
  changes, synchronized layers and natural pitch drift remain unresolved.
  The existing 15 s timeout still applies. No automatic low-register support,
  instrument recognition or gain control is provided.

Run `CHROMIUM_PATH=/path/to/chromium python3 -B -m unittest test_harmonic_review test_sample_project`.
Run `node test_review_edges.cjs` with an optional trusted prior worker path
to compare strict decisions. All committed tests use synthetic signals.
