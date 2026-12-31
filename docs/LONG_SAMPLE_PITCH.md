<!-- FILE: docs/LONG_SAMPLE_PITCH.md -->
# Long isolated note inspection

Select a permitted isolated WAV in Sample Kitchen and run the inspector.
The existing short-note estimator covers at most 48 overlapping 4,096-frame
windows (100,352 frames). Stretching the hop to fit longer spans would leave
untested gaps. For longer active spans in files up to 20 seconds, the worker
can now return a separate frequency hint. The assignment field remains null.
The session map still requires a separate eligible PCM16 note up to two seconds.
There is no source, root, velocity, tuning standard or instrument identification
and no Yamaha format or playback validation.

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
  initial strike. At 48 kHz the cap is 468 windows × three views. The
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

Run `CHROMIUM_PATH=/path/to/chromium python3 -B -m unittest test_long_sample test_sample_note test_session_map test_sample_trim`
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
