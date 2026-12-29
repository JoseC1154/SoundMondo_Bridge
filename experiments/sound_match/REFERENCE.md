<!-- FILE: experiments/sound_match/REFERENCE.md -->
# Local Sound Match reference inspector

Open Sound Match → Inspect a reference WAV on the local Bridge. Select a
permitted isolated instrument note. Use the peak overview to choose start
and end in seconds. Include quiet space on both sides for envelope timing.
For pitch, try the steady portion. Clear reference releases the selection.
The panel is independent of the supervised ESP flow. No file upload,
playback, downloads, persistent storage, engine inference or gain changes.

A dedicated worker reads a file snapshot for each run. New inputs, clearing
and page exit terminate the prior worker. Only a matching worker can
display a result. The UI retains summary data and a 600-bin peak overview.
Browser-managed file access and memory reclamation remain browser behavior.

* Little-endian RIFF WAV, up to 128 bounded chunks, 32 MiB and 0.2–60 s.
  One fmt before data, optional four-byte fact count. Other metadata payloads
  are not validated. Mono/stereo 44.1 or 48 kHz PCM16/24 or float32.
  Reject nonfinite samples and float magnitudes above 8.
* Round to nearest frame, end excluded. Allow half a microsecond for the
  displayed duration rounding. Intervals span 0.2–12 s. Joint RMS and
  peak use all samples. Full-scale hits suggest possible clipping.
  Below −80 dBFS RMS, report levels only.
* As in match.py, use joint 10 ms RMS and independent channel power.
  Require at least ten complete blocks spanning the 10% crossings and no
  intervening drop below 5%. Each measurable edge needs three quiet blocks
  below 5% and no reverse step above 10% of maximum block RMS during
  the transition. A loud trailing partial block suppresses fade timing.
  Report approximate 10–90% rise and 90–10% fade. Effects and decay can
  dominate. Key-off and actual envelope parameters remain unknown.
* Centroid is the power-weighted mean frequency across up to 32 evenly
  spaced 4096-frame Hann windows, after channel mean removal, excluding DC.
  Narrow transients may be missed. Compare similar pitches.
* Estimate pitch by log-parabolic peak interpolation only for 80–1600 Hz.
  At least three windows within 10 dB of the strongest must all agree
  within 1%. Each needs at least 60% power within two bins of the peak,
  90% near harmonics 1–20 and at most 2% below that fundamental band.
  Clipping suppresses pitch and timing. These heuristics can miss bright
  notes and vibrato or confuse nearby tones and octaves. No separation,
  reconstruction, source authentication or articulation classification.

With existing Python Playwright and NumPy for synthetic tests, run
`CHROMIUM_PATH=/absolute/path/to/chromium python3 -B -m unittest test_reference_web test_audition_web -v`.
The 440 Hz opposite-polarity fixture should measure −9.03 dBFS RMS,
−6.02 dBFS peak and about 440 Hz for both spectral measures. The timed
ramp should yield roughly 160 ms rise and 240 ms fade. Noise, alternating
pitch, clipping and silence should withhold pitch.
