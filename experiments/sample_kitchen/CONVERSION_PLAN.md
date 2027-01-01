<!-- FILE: experiments/sample_kitchen/CONVERSION_PLAN.md -->
# Library workflow preview

For the two pinned diagnostic maps only, see the [manual JSON exchange](DIAGNOSTIC_EXCHANGE.md). The separate Linux command requires new operator approval.

Open Designer → Sample Kitchen → **Could this map become a Yamaha library?**
The panel checks the assigned formats. A partial project can still be saved
and reopened with its originals. All nine assignments are required for
[portable export](../../docs/SAMPLE_PROJECT.md). PCM24 and 48 kHz remain
portable. The tested converter reduces 24-bit precision or resamples 48 kHz,
so those sources cannot enter exact conversion review. This preview makes no
reduced copies. Existing project and ZIP formats are unchanged.

Choose the profile for all nine plain 44.1 kHz PCM16 WAVs. Mono is the default
(30 seconds each). Explicit stereo selection requires 15 seconds or less each
and 18 distinct channel blocks. Even dual mono fails this conservative check.
Both allow 2,646,000 PCM bytes per original and a 24 MiB ZIP. Select the
simulated placement and press **Check originals locally**. This rebuilds the
portable archive in memory, checks the assignments and rounded pitch hints,
hashes every original, and displays the ZIP digest and simulated capability.
The stereo check hashes each side separately without changing interleaving
in the original. Review can require a second ZIP-sized buffer while hashing.

Rehearse once within two minutes or cancel. A simulated remote job requires
a second checkbox for the recordings. This is never permission for a real
upload. Changes to the map or profile invalidate the review. Saving and
reopening use separate permissions. Only the explicit portable download
creates a ZIP for the user. Verify that saved file separately.

## Offline rehearsal

The panel runs locally. It does not call the Python model. The model accepts
only in-memory bytes and two fixed placement labels. There is no connected
worker, upload, runner, service, storage, output release or installation.
The [Linux experiment](MOSS.md) is separate. Its two pinned diagnostic
pairs cover mono and stereo. macOS execution remains blocked.

* Create one conversion_plan.Preview per session. Call prepare(raw, worker)
  on each change, including failed selections, or stop the current review.
  This replaces any old job. Pass the keyword `capability=plan.STEREO` to
  both prepare and consume for stereo. Omitting it selects mono and cannot
  consume a stereo approval. The FD/FR validator checks the ZIP, nine WAV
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
  mono or FR stereo input and its matching output length and hash. The FQ
  stereo library has different names and cannot stand in for the FR output. Its terminal state is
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

For fixture rechecks, set `SK_FQ_WAV_DIR` to the original FQ S16_44100/source
directory before the Node suite. This also checks the review and portable
ZIP against the FR input pin. Set `SK_REVIEW_ZIP` and `SK_REVIEW_X7L` to
the saved FR files before the Python suite. Repeat with the FC pair. These
tests read synthetic fixtures only and never launch a converter.
