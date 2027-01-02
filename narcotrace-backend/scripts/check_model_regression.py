from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--accuracy-tolerance", type=float, default=0.01)
    parser.add_argument("--false-drug-tolerance", type=float, default=0.01)
    args = parser.parse_args()

    baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    candidate = json.loads(args.candidate.read_text(encoding="utf-8"))
    failures = []

    if candidate["accuracy"] + args.accuracy_tolerance < baseline["accuracy"]:
        failures.append(
            f"overall accuracy regressed: {baseline['accuracy']:.4f} -> {candidate['accuracy']:.4f}"
        )

    baseline_reagents = baseline.get("reagents", {})
    candidate_reagents = candidate.get("reagents", {})
    for kit_id in sorted(set(baseline_reagents) & set(candidate_reagents)):
        old_reagent = baseline_reagents[kit_id]
        new_reagent = candidate_reagents[kit_id]
        old_accuracy = old_reagent.get("synthetic_accuracy_on_expected_colours")
        new_accuracy = new_reagent.get("synthetic_accuracy_on_expected_colours")
        if old_accuracy is not None and new_accuracy is not None:
            if new_accuracy + args.accuracy_tolerance < old_accuracy:
                failures.append(
                    f"{kit_id} reagent accuracy worsened: {old_accuracy:.4f} -> {new_accuracy:.4f}"
                )
        old_false = old_reagent.get("synthetic_false_drug_rate")
        new_false = new_reagent.get("synthetic_false_drug_rate")
        if old_false is not None and new_false is not None:
            if new_false > old_false + args.false_drug_tolerance:
                failures.append(
                    f"{kit_id} false-drug rate worsened: {old_false:.4f} -> {new_false:.4f}"
                )

    if failures:
        print("MODEL REGRESSION CHECK FAILED", file=sys.stderr)
        for failure in failures:
            print(f"- {failure}", file=sys.stderr)
        raise SystemExit(1)
    print("MODEL REGRESSION CHECK PASSED")


if __name__ == "__main__":
    main()
