"""Record a human reagent-chart verification.

Run: python -m app.ml.verify_chart marquis --by "Verifier Name"
"""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

KITS_PATH = Path(__file__).with_name("kits.json")


def verify_chart(reagent: str, verifier: str, path: Path = KITS_PATH) -> str:
    verifier = verifier.strip()
    if not verifier:
        raise ValueError("--by must not be empty")

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Unable to load reagent charts from {path}") from exc
    if not isinstance(data, dict):
        raise ValueError("kits.json must be a reagent map")
    chart = data.get(reagent)
    if not isinstance(chart, dict) or not isinstance(chart.get("classes"), list):
        raise ValueError(f"Unknown reagent: {reagent}")

    verified_on = datetime.now(timezone.utc).date().isoformat()
    chart["chart_verified"] = True
    chart["verified_by"] = verifier
    chart["verified_on"] = verified_on

    temporary_path = path.with_suffix(path.suffix + ".tmp")
    try:
        temporary_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)
    return verified_on


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("reagent")
    parser.add_argument("--by", required=True)
    args = parser.parse_args()
    try:
        verified_on = verify_chart(args.reagent, args.by)
    except (RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Verified {args.reagent} by {args.by.strip()} on {verified_on}")


if __name__ == "__main__":
    main()
