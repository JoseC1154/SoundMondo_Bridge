<!-- FILE: experiments/sample_kitchen/MAP_QUALIFICATION.md -->
# Variable 3×3 map qualification

Offline Linux lab only. The CLI generates nine isolated synthetic notes from
a recipe number (0–999) and a channel profile. No filename, web request,
browser consent, recording or external command is accepted. The trusted Python
harness can qualify other locally generated diagnostic FC ZIP bytes. Its
synthetic-only declaration is a caller restriction, not proof of provenance.
Never connect this interface to untrusted input or an endpoint.

Use the same private Linux kit as [the pinned proof](DIAGNOSTIC_WORKER.md)
with the verified extracted 22.2.0 runtime in `$SK_DIAGNOSTIC_HOME/pkg`.
No fixed ZIPs are needed. Use a trusted private local filesystem and dedicated
offline account, no concurrent same-user writers. This is not a sandbox.
From the checkout run one command per review.

```sh
python3 -B -m experiments.sample_kitchen.map_qualification mono 4
python3 -B -m experiments.sample_kitchen.map_qualification stereo 7
```

Check the generated SK_Nine.zip digest, profile, expiry and unique private
destination in review.json. Only approve a known synthetic job by typing
the displayed APPROVE line. The terminal is the trust boundary. A spent
marker consumes the job before conversion even on refusal or failure.
Monotonic and boot-time limits of 120 s gate success, including after linking
and syncing. They do not interrupt an in-progress process at 120 s. Each of
at most five converter invocations has its own 90 s timeout. Normal failures
clean scratch. A crash can leave scratch or a complete linked output without
a success receipt. Keep the review and claim, never resume or overwrite.
Retry from a new review. Standard output reports the resulting hashes.

## What is checked

- Same [strict portable profile](MOSS.md), numeric roots 48/60/72 covering
  48–54, 55–66, 67–72 and strikes 40/80/120 covering 1–60, 61–100,
  101–127. Canonical filenames, SFZ, fixed SK_Nine name and JSON only.
  ZIP ≤24 MiB, PCM16 44100 Hz only, ≤30 s mono or ≤15 s stereo per WAV.
  No conversion of bit depth or sample rate, independent gain adjustment,
  padding or trimming. Frequency hints are declarations. The validator
  checks structure and integrity, not acoustic suitability, rights or pitch.
- Recipes vary duration by zone, harmonic, decay and level by recipe, level
  by strike, upper partial and phase by side. Variants 4 and 7 exercise
  sustained and decaying signals. No claims of instrument realism.
- Existing converter checks structure, exact ordered PCM and two reverse
  reads. After its temporary workspace closes, fresh waveform and Performance
  reads each receive only a new copy of the resulting X7L. Exact SFZ boundaries,
  sample frames and interleaved PCM must agree. A separate Python container
  check verifies 9 or 18 ordered PCM blocks. Both reverse modes use the same
  pinned tool, so shared converter errors remain possible. No expected output
  hash is invented for a new input. The printed receipt records observed bytes,
  not authentication, Yamaha compatibility or playback. Names may collide.
- No changes to the published worker, browser or fixed approvals. No install,
  upload, native Y2L, device access or publication.

## Repeatable tests

```sh
python3 -B -m unittest experiments.sample_kitchen.test_map_qualification
SK_RUN_MAPS=yes python3 -B -m unittest experiments.sample_kitchen.test_map_qualification
```

The second invocation authorizes the synthetic-only four-job CLI integration
test on a prepared kit. Each run creates new private folders. Compare the ZIP
and X7L digests across runs, never the per-run ticket. Observed Linux values
for this generator and runtime follow (floating-point synthesis can vary by
platform).

```
profile variant ZIP-SHA256 X7L-SHA256
mono 4 ec8c91a02fa2a8f15b7d78504b01eff990c6f539868cd5e764114138de1db582 46476fffa9cce686ccd47f56d8394d0599d399cb5069a8a29187d74df1154607
mono 7 598df0088ffd670d34242e8d5d48e142e10e6c61f01fbc11b4fafa6a2be21a5a cad1e6c2859d6df73d41bd68f08a21cd5cc04689eb5f032f1ebac07ed0fe0e48
stereo 4 9d14d5196cf07e364c958e4bed5d6008582b68991ba4d3b86515b381849568d6 40227b19000cd9edfa7290a25d851928e17a2c483c459f79f2c9e406ad30c2c5
stereo 7 81e5f42d7ef7524f54d093e619c30d93e89e0f5be8190ef713f4104f48d2587b 28e86412c077e1ebc41eb39ceecf2fc00fc363f43bd41c25b111812ad75d9553
```
