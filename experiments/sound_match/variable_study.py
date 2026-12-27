# FILE: experiments/sound_match/variable_study.py
# SoundMondo Bridge | synthetic interval study | source signature: smbridge-variable-study-v1
"""Fixed synthetic sensitivity study only. No input files, audio or gain decisions."""
import json
from math import comb

import numpy as np


def simulate():
    rng = np.random.default_rng(2026)
    count = 10000
    results = {}
    # Errors in dB relative to a hypothetical fixed target, one endpoint at a time.
    for label, bias, scatter, common in (
        ("centered", 0, .1, 0), ("broad", 0, .5, 0),
        ("boundary", .5, .1, 0), ("outside", .6, .1, 0),
        ("shared_drift_outside", .6, .1, .3),
    ):
        errors = rng.normal(bias, scatter, (count, 16)) + rng.normal(0, common, (count, 1))
        errors.sort(axis=1)
        lo, hi = errors[:, 3], errors[:, 12]
        inside = (lo > -.5) & (hi < .5)
        results[label] = dict(
            intervals_covering_population_median=int(np.sum((lo <= bias) & (hi >= bias))),
            intervals_inside_band=int(inside.sum()),
            also_all_errors_within_one_db=int(np.sum(inside & (abs(errors).max(axis=1) < 1))),
        )
    coverage = 1 - 2 * sum(comb(16, k) for k in range(4)) / 2**16
    return dict(synthetic_only=True, gain_authorized=False, batches_per_case=count,
                iid_continuous_coverage=coverage, two_endpoint_lower_bound=2*coverage-1,
                results=results)


if __name__ == "__main__":
    print(json.dumps(simulate(), indent=2))
