<!-- FILE: experiments/sample_kitchen/LAYOUT_RECEIPT.md -->
# One variable-duration diagnostic take

Use this offline check to answer one question. Does this WAV resemble the
specified synthetic decay for the current [rehearsal](LAYOUT_SESSION.md)
slot and attempt? It is intentionally too strict for piano recordings,
instrument output, room audio or arbitrary sample imports. No recording,
device control, output audio, normalization or session mutation occurs.

## Reproduce

From the repository root with the existing Python 3.11+ and NumPy setup,
run the disposable journal and CLI tests. The fixtures are mathematical
signals generated in memory.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m unittest -v experiments.sample_kitchen.test_layout_receipt
```

For a separately authorized diagnostic, save the repository path in REPO
before entering a trusted private 0700 rehearsal directory. Use only a
started attempt. Supply the trusted plan ID, revision and token from start,
the intended root and strike, and an independently retained lowercase WAV
SHA-256. Keep the original and any saved stdout outside the journal.

```sh
PYTHONPATH="$REPO" OPENBLAS_NUM_THREADS=1 python3 -P -B -m experiments.sample_kitchen.layout_receipt \
  --authorized --plan-id "$PLAN" --revision "$REV" --token "$TOKEN" \
  --root "$ROOT_NOTE" --velocity "$STRIKE" --wav-sha256 "$SHA" < "$WAV"
```

Exit 0 means diagnostic_match only. Exit 1 means uncertain or rejected.
Exit 2 means invalid inputs, authorization, state or format. No status
advances even a mock slot. Existing rehearsal actions alone manage retries.
A new attempt needs its own revision and token. The report includes the
session, slot, attempt, whole WAV digest, interleaved PCM digest and ordered
channel digests for measured takes. The digest excludes any RIFF pad for PCM.

The Python verify function regenerates the exact receipt with the original
bytes and independent current arguments. Use the same numerical environment
for byte comparison. Hashes detect changes but cannot authenticate the
source, prove freshness or prevent a caller from resubmitting the same
audio under new declarations. Velocity is checked against the slot only.
Journal replay before and after measurement catches intervening revisions.
It is a point-in-time check. Keep trusted heads separately and exclude
concurrent writers and directory rollback.

## Fixed-phase diagnostic profile

* Plain 44-byte-header PCM16/24, mono or stereo, 44.1 or 48 kHz. The existing
  strict decoder checks the RIFF size and odd zero pad. The manifest gives
  the exact rounded frame count. Setup and release gaps are outside the WAV.
  Process one file only, up to 8,640,044 bytes. A 1,056-take plan allocates
  metadata only for the other slots.
* Only 1–30 s and MIDI roots 24–96 are evaluated. Other valid slots stay
  uncertain. Reserve 100 ms at each end with peak at most 0.001 full scale.
  In the remaining D seconds, t starts at zero. The reference is a sine
  tuned to A4 = 440 Hz with envelope
  `min(1,t/0.02) * exp(-3*t/D) * min(1,(D-t)/0.1)`.
  Left or mono starts at phase zero. Right leads by 0.35 radians and has
  amplitude ratio 0.70 ± 0.001. Only this convention allows an order check.
* Require at least 1 dB headroom. After 50 ms of active signal, measure
  500 ms with RMS at least 0.01, at least 14 rising crossings and at most
  1.2% interval deviation. Compare with an interpolated Hann FFT peak and,
  through 1,200 Hz, the existing recurrence detector within three cents.
  Weak or ambiguous periods withhold a match. Compare with the intended
  root only afterwards, within ten cents. Stereo must agree within three.
* Independently check every active sample against the intended phase and
  decay. Fit a positive amplitude of at least 0.04 per channel for measurement
  only. Maximum absolute error is 0.0001 full scale. This catches mid-note
  gaps, switched notes and early releases that a single pitch window misses.
  These strict synthetic limits are not a perceptual quality threshold.
