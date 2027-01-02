<!-- FILE: experiments/sample_kitchen/CAPTURE_GAIN.md -->
# Can one recording level cover every strike?

Use this offline report before considering a **new** recording pass. The
[planner](AUTO_SAMPLER.md) supplies the grid. The [PCM checks](CAPTURE_VALIDATION.md)
report individual levels. This experiment asks whether the quietest channel
can reach a chosen whole-take RMS floor while the loudest sample peak
retains a chosen reserve. It reads JSON only. It never changes recordings,
routes, faders, velocities, thresholds or permissions.

## Example

From the repo root run this synthetic three-strike example. The numbers
illustrate the arithmetic and carry no equipment qualification.

```sh
python3 -B -m experiments.sample_kitchen.capture_gain <<'JSON'
{
  "schema":"sk-capture-gain/1","source":"synthetic",
  "roots":[60],"strikes":[40,80,120],
  "floor_dbfs":-54,"reserve_db":12,"trial_db":10,
  "measurements":[
    {"root":60,"velocity":40,"setup":1,"rate":44100,"bits":24,"frames":55125,
     "channels":[{"active":true,"clipped":false,"rms_dbfs":-63.3,"peak_dbfs":-59}]},
    {"root":60,"velocity":80,"setup":1,"rate":44100,"bits":24,"frames":55125,
     "channels":[{"active":true,"clipped":false,"rms_dbfs":-45,"peak_dbfs":-38}]},
    {"root":60,"velocity":120,"setup":1,"rate":44100,"bits":24,"frames":55125,
     "channels":[{"active":true,"clipped":false,"rms_dbfs":-35,"peak_dbfs":-29.47}]}
  ]
}
JSON
```

The minimum change is floor minus lowest RMS (+9.30 dB). The maximum
is minus reserve minus highest peak (+17.47 dB). A common +10 dB predicts
−53.30 dBFS at the quiet end and −19.47 dBFS peak at the loud end.
Every channel receives the same arithmetic offset. All level differences
are preserved under the linear model. Negative offsets represent attenuation.
If the minimum exceeds the maximum, **no common setting fits**. Inspect
the limiting strikes, routing, tails and unexpected spikes before trying
another profile. Never drop an inconvenient strike or normalize separately.

## Use measured summaries carefully

* Submit every combination of 1–3 ascending roots and 1–3 ascending
  velocities (integers 1–127). Include the strongest expected strikes.
  Use one positive setup number per unchanged source and chain. Use
  `operator-checked` only after independent source, activity and routing
  review. Use `uncertain` to withhold. Labels cannot authenticate a source.
* Supply equal measurement windows (0.2–30 seconds), stereo L then R or
  mono, matching PCM16/24 at 44100 or 48000. Use each channel's **whole**
  RMS and absolute sample peak in dBFS, including attack and release, e.g.
  `per_channel[i].whole` from capture_validation. Never substitute held
  levels, summed mono or a full multi-note print. For a crop include its
  margins. Round RMS down and peak up to 0.001 dB. Round conservatively
  for actual measurement uncertainty too.
* Mark silent channels inactive with both levels null. Report any upstream
  clipping or rail hits even after attenuation. If activity, continuity,
  phase, clipping or source is uncertain, withhold. The report checks
  declarations and numerical consistency only. A missing channel, transient
  between samples, noise or a different future performance can defeat
  these estimates.
* Prototype bounds are −60 to −6 dBFS floor, 1–24 dB reserve and ±60 dB
  trial. The −60 floor corresponds to 0.001 RMS. Each channel is screened
  separately here. The actual map and hold checks remain independent.
  Input peaks above −1 dBFS, RMS below −80 dBFS, crest above 30 dB or
  stereo RMS imbalance above 12 dB withhold arithmetic for manual review.
  These are conservative experiment rules, not Yamaha limits.
* Exit 0 means trial_inside for these summaries only. Exit 1 means
  trial_outside, infeasible or withheld. Exit 2 means invalid input
  (including duplicate keys, unknown fields or more than 32 KiB).
  Only an in-range trial shows predicted channel levels. No gain is chosen.

Common gain cannot fix an altered envelope, noise, cancellation or weak
pitch evidence. Changing gain changes the setup. Never combine new louder
soft strikes with old loud strikes under the same setup identity. Any
future authorized remeasurement must repeat all independent PCM checks.

Run `python3 -B -m unittest -v experiments.sample_kitchen.test_capture_gain`.
