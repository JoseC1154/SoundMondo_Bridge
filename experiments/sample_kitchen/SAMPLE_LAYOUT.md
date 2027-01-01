<!-- FILE: experiments/sample_kitchen/SAMPLE_LAYOUT.md -->
# Sample Kitchen layout preview

In Designer → Sample Kitchen choose a capture size, open **Plan a larger sample
layout**, then press **Load selected size into plan**. The size selector above
retains its quick 2 s mono PCM16 estimate. Loading replaces only the range and
centers, and clears the optional progress count. The detailed plan starts at
44.1 kHz stereo PCM24. Adjust format, duration and batch size independently.
Open **Check coverage and batches** to inspect all inclusive ranges.

Enter 1–88 increasing sampled roots inside the selected MIDI 1–127 range and
1–12 increasing strikes within 1–127. Duplicates, empty lists, out-of-range
centers and malformed entries clear the preview. The nearest center covers
each value, with ties assigned to the lower center. End bands extend to the
requested limits. For example roots 48,60,72 over 48–72 give 48–54, 55–66,
67–72. The maximum shift indicates how far a key would stretch a sample.
It does not estimate timbre or pitch quality.

The [resource estimator](RESOURCES.md) defines the guide centers, midpoint
rule and frame rounding. The preview implements its single-variant subset
in JavaScript. Its tests run the Python estimator and [session planner](AUTO_SAMPLER.md)
as independent references. In Node, require the repository's sample_layout.js
and call the pure functions as follows.

```js
const {guide, plan} = require('./sample_layout.js');
const layout = plan({...guide(1056), bits:24, channels:2, rate:44100,
                     ms:2000, batch:90, count:20});
```

Guide sizes are 1, 9, 45, 180 and 1056. Replace the guide with
`{low:21,high:108,roots:[24,48,67,96],strikes:[30,75,120]}` for uneven spacing.
Slots are numbered from 1 in ascending root then strike order with stable
note/strike IDs. Batches of 1–1056 takes may split a root across batches.
These are scheduling groups only. Count is null for unknown, otherwise an
unverified total, never evidence of which slots are filled. Editing the
sampling configuration clears that total. Estimates always cover the whole
layout, including a partial final batch.

Allow 200–30000 ms including tails plus 500 ms overhead per take. Round frames
up per take. Packed PCM bytes exclude headers. Plain WAV estimates add 44 bytes
and one pad byte for odd payloads. At 88 × 12 and the detailed defaults this
means 558,835,200 PCM bytes and 2,640 seconds, in 12 batches with 66 takes in
the last. Estimates exclude retries, effects, processing copies, RAM overhead,
filesystem allocation and packaging. No sample conversion, device limit,
capture permission or expanded library readiness follows from these values.
No samples are opened or saved. The separate 3 × 3 map is unchanged.

Run from the repository root with Node and Python 3. The DOM tests are simulated.

```sh
node --test test_sample_layout.cjs test_conversion_plan.cjs test_designer_hybrid.cjs
```
