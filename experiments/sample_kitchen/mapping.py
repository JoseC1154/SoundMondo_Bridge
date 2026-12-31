# FILE: experiments/sample_kitchen/mapping.py
"""Fixed abstract nine-cell plan. Only stdin and stdout, no sample access."""
import argparse
import json
import sys

if __package__:
    from . import proof, resources
else:
    import proof
    import resources

LIMIT = 16384


def decode(raw):
    proof.require(type(raw) is bytes and len(raw) <= LIMIT, "expected at most 16 KiB")
    try:
        return json.loads(raw.decode("utf8"), object_pairs_hook=resources.unique)
    except (ValueError, RecursionError):
        raise ValueError("invalid JSON or duplicate field") from None


def plan(raw):
    # Exact canonical comparison distinguishes booleans and floats from integers.
    grid = decode(raw)
    proof.require(proof.canonical(grid) == proof.manifest(True),
                  "expected the unchanged nine-cell proof.py grid")
    profile = resources.template("nine")
    estimate = resources.estimate(profile)
    for axis in ("key_coverage", "velocity_coverage"):
        proof.require(estimate[axis] == dict(maximum=1, gaps=[], overlaps=[]),
                      "invalid profile coverage")
    proof.require(estimate["samples"] == 9 and estimate["frames_each"] == grid["frames"]
                  and grid["rate"] == profile["rate"] and grid["channels"] == profile["channels"]
                  and grid["encoding"] == "PCM16" and profile["bits"] == 16,
                  "grid and resource profile differ")
    slots = []
    for root, low, high in profile["keys"]:
        for strike, soft, loud in profile["velocities"]:
            index = len(slots)
            cell = grid["cells"][index]
            proof.require((root, strike) == (cell["note"], cell["velocity"]),
                          "profile centers differ from grid")
            slots.append(dict(source_index=index, root=root, velocity=strike,
                              notes=[low, high], velocities=[soft, loud]))
    return dict(schema="sk-nine-map/1", grid_sha256=proof.sha(proof.canonical(grid)),
                slots=slots, normalization=False, gain_change_db=0,
                requirements=estimate["requirements"], stops=estimate["budget_or_mapping_stops"],
                target_status=estimate["target_status"], capture_authorized=False,
                export_authorized=False, abstract_only=True)


def validate(raw):
    data = decode(raw)
    expected = plan(proof.manifest(True))
    resources.fields(data, " ".join(expected))
    slots = data["slots"]
    proof.require(type(slots) is list and len(slots) == 9, "expected nine slots")
    seen = set()
    for row in slots:
        resources.fields(row, " ".join(expected["slots"][0]))
        pair = (resources.integer(row["root"], 48, 72),
                resources.integer(row["velocity"], 1, 127))
        proof.require(pair not in seen, "duplicate root and velocity")
        seen.add(pair)
    # Fixed order and exact generated bounds also bind each cell to its source.
    proof.require(proof.canonical(data) == proof.canonical(expected),
                  "slot order, mapping bounds, source or policy differs from fixed plan")
    return dict(schema="sk-nine-check/1", status="abstract_map_valid",
                map_sha256=proof.sha(proof.canonical(expected)), slots=len(seen),
                target_status=expected["target_status"], stops=expected["stops"],
                capture_authorized=False, export_authorized=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("mode", choices=("plan", "validate"))
    args = parser.parse_args()
    try:
        action = plan if args.mode == "plan" else validate
        sys.stdout.buffer.write(proof.canonical(action(sys.stdin.buffer.read(LIMIT+1))))
    except (ValueError, RecursionError) as exc:
        parser.error(str(exc))
