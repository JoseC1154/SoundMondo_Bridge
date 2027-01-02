<!-- FILE: experiments/sample_kitchen/RETRY_MAP.md -->
# Fill one missing GC diagnostic tile

Sample Kitchen already reopens partial projects and checks individual WAVs.
The missing piece was a repeatable link from a replacement to a specific
[original print](PRINT_MAP.md), prior project and operator decision.
The [rehearsal](REHEARSE.md) generates its own tones. Its journal and
[variable decay receipt](LAYOUT_RECEIPT.md) cannot attest a GC take.

This Linux CLI only accepts the original GCM1 or GCS1 diagnostic and a
partial HG result reproducible with this checkout. Keep the original
library, two MIDI files, 152 s integer stereo print, original stdout JSON,
partial ZIP and every retry WAV and review. Nothing is sent to a port.
An isolated project JSON or a different version's incompatible receipt
is insufficient. If necessary, rerun the original recovery from the
unchanged inputs into a new folder and compare every previously accepted
WAV before proceeding. Stop on any discrepancy.

## Evidence and limits

* Recompute the exact original archive and receipt with all 17 strict tag
  checks. Only bytes generated locally by the validator are opened as ZIP.
  Bind the fixed nine regions, fixture, source hashes, original receipt,
  archive, stereo PCM format and operator's session settings digest.
* A retry is one independent, plain eight-second stereo WAV, same depth
  (16 or 24) at 44.1 kHz. It must contain the missing diagnostic root and
  strike at two seconds, in the same dry configuration. Check both channel
  tags, timing, skew, pitch and levels. Fit the original one-second
  diagnostic per channel at positive scale with a maximum pointwise error
  of 0.8% of fitted peak and quiet margins at most 0.0001. Scale is used
  only for comparison. This intentionally rejects many real envelopes.
* Crop the original bytes with the HG rule. Run the existing Node worker
  on all nine crops. No override, forced pitch, normalization or promotion
  of another cell. Reject quiet, duplicate, conflicting or occupied takes.
  Each review includes the previous head, unique attempt, WAV and crop
  hashes, exact cut, projected map digest and missing list. Failed reviews
  are never committed. Use a fresh attempt ID even after a failure.
* Replaying the inputs verifies consistency only. The original HG receipt
  has no authenticated session identifier. The settings digest is a new
  operator declaration. Compare the independently retained settings for
  **each** take, including instrument state, routing, mixer, gain and
  session identifier. Stop if unknown or changed. Audio cannot establish
  those settings, source, performance dynamics, velocity or freshness.
  A genuinely repeated quiet take may still fail. Do not boost it to pass.
* Use one trusted, private, local version directory and one writer. Keep
  a separate trusted latest head. Atomic create-only links block two
  writers for the same revision. Rollback of a whole directory, a fork
  elsewhere or a dishonest declaration cannot be detected here. No journal
  changes, device commands, export authorization or replay protection
  outside this local history.

## Operator example

Use Python 3.11+, NumPy, Node 22+ and a Linux filesystem supporting
O_TMPFILE, /proc/self/fd hard links and fsync. Start from the repo root
in Bash. Keep all inputs and review files outside the empty version folder.
Use only already authorized original diagnostic tests. This example
performs no recording.

```bash
export OPENBLAS_NUM_THREADS=1
set -C
versions=$(mktemp -d)
tool=experiments.sample_kitchen.retry_map
# SETTINGS is the independently checked lowercase SHA-256 of the settings record.
base=(--authorized-original-diagnostic SK_GCM1 SK_GCM1.X7L source.mid returned.mid
      print.wav hg.json partial.zip "$versions" --settings "$SETTINGS")
python3 -B -m "$tool" status "${base[@]}"
# PRIOR is the checked head from status. ATTEMPT is a fresh 32-hex ID.
take=(--head "$PRIOR" --take 48 40 "$ATTEMPT" retry48.wav)
python3 -B -m "$tool" review "${base[@]}" "${take[@]}" > review1.json
# Inspect all fields. Only if correct, set APPROVED to review1.json's head.
python3 -B -m "$tool" save "${base[@]}" "${take[@]}" --approve "$APPROVED"
base+=(--previous review1.json retry48.wav)
python3 -B -m "$tool" status "${base[@]}"
```

Compare the last head with APPROVED. Repeat for another missing cell using
the new head and adding each review/WAV pair in order. On interruption
check status with the retained review and WAV if its numbered ZIP exists.
Never delete a mismatching version to continue. Exit 2 means refusal.
Exit 0 means the requested check or save succeeded, even for a partial map.

HM-1.zip and later versions each contain Review.json, Project.json and
only accepted WAVs. Retain the provenance files separately when reopening
Project.json plus its WAVs through **Check WAVs and reopen**. A browser
re-export does not carry this history. No SFZ is emitted even at nine
cells. Review rights, dynamics and the existing export gates separately.

Run synthetic tests with HG_LIBRARIES pointing to the existing directory
containing the pinned original SK_GCM1.X7L. Without that variable the
integration tests skip. Browser handlers run in a simulated DOM.

```bash
python3 -B -m unittest -v experiments.sample_kitchen.test_retry_map
```
