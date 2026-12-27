# FILE: synth_intelligence/volume_route.py
"""Screen one manually verified Part Assignable Knob → Volume route offline."""
import argparse


def needs_review(start, volume_depth):
    """Check the observed maximum-start risk, without predicting audibility."""
    if type(start) is not int or not 0 <= start <= 1023:
        raise ValueError("Supply the reviewed 0–1023 Part knob start.")
    if type(volume_depth) is not int or not -128 <= volume_depth <= 127:
        raise ValueError("Supply the reviewed signed Volume depth (−128 to +127).")
    return start == 1023 and volume_depth < 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", required=True, type=int)
    parser.add_argument("--volume-depth", required=True, type=int)
    args = parser.parse_args()
    try:
        flagged = needs_review(args.start, args.volume_depth)
    except ValueError as error:
        parser.error(str(error))
    if flagged:
        print("Review required. Maximum knob start with negative Volume depth. "
              "Check donor links, other destinations and solo response.")
        return 1
    print("This maximum-start pattern was absent. Audibility remains unverified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
