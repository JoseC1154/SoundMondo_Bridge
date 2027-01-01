<!-- FILE: experiments/sample_kitchen/CONVERSION_PLAN.md -->
# Library workflow preview

Open Designer → Sample Kitchen → **Could this map become a Yamaha library?**
The panel checks the assigned formats. A partial project can still be saved
and reopened with its originals. All nine assignments are required for
[portable export](../../docs/SAMPLE_PROJECT.md). Stereo, 48 kHz and PCM24
maps remain portable when accepted by the existing map. Nothing is resampled
or reduced to 16 bits. An explicit download shows the SHA-256 of the ZIP
prepared in memory. Verify the saved file separately. Hashing may require
another archive-sized buffer in addition to the existing 64 MiB map budget.

## Offline rehearsal

The panel runs locally. It does not call the Python model. The model accepts
only in-memory bytes and two fixed placement labels. There is no connected
worker, upload, runner, service, storage, output release or installation.
The [Linux experiment](MOSS.md) is separate. Its exact reference is a nine-note
diagnostic. macOS execution remains blocked.

* Create one conversion_plan.Preview per session. Call prepare(raw, worker)
  on each change, including failed selections, or stop the current review.
  This replaces any old job. The full FD validator checks the ZIP, nine WAV
  digests, SFZ regions, recorded pitch hints and canonical manifest. Source
  rights, pitch accuracy and the strike are declarations. Passing the input
  profile cannot establish playback or conversion success.
* Display the returned Review. It binds the ZIP, local-linux-preview or
  remote-linux-preview placement, profile, private separate X7L policy,
  requested names and expiration. Both proposed names are fixed at SK_Nine.
  Both actual internal names remain unknown. A future verifier must decode
  both, compare with the approved request and check the destination inventory
  for collisions before installation. Renaming an output file is insufficient.
* approve(binding, consent=True) models one explicit approval. Remote placement
  also requires remote_audio=True for that job. No consent is carried over.
  consume(binding, raw, worker) rechecks the source and consumes approval
  once without dispatch. The entire review window lasts 120 monotonic seconds.
  stop(binding) cancels and stop(binding, "failed") ends a failed attempt.
  There is no retry without a fresh review.
* compare_fixture(binding, payload) accepts only the independently pinned FC
  diagnostic input and corresponding output hash. Its terminal state is
  fixture-bytes-only. A repeated call, substituted bytes, wrong binding or
  unpinned pair is refused. Identical bytes cannot prove a new render or job.
  No new audio or X7L is produced.

Bindings are deterministic local correlation values with a process-local
sequence. They are neither secrets nor authenticated tickets. This test
model cannot prevent cross-process replay, enforce caller honesty, authenticate
a worker or establish how an output was produced. Real integration requires
authenticated identities and capabilities, independent per-job authorization,
durable replay protection, revocation on context changes and cancellation,
bounded private scratch, and independent PCM, region and output identity
checks. For any remote route first disclose operator, destination, costs,
retention, deletion and data-use rules, and obtain separate informed consent
to send the audio. No real remote policy is defined in this rehearsal.

Run the offline checks from the repository root with
`python3 -B -m unittest experiments.sample_kitchen.test_conversion_plan`
and `node --test test_conversion_plan.cjs`. The Node tests simulate the DOM
and use the existing analyzer and map handlers. Full browser regression
still requires Chromium.
