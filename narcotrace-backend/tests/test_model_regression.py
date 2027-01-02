import json
import subprocess
import sys
from pathlib import Path


def test_regression_check_rejects_worse_reagent_or_false_drug(tmp_path):
    baseline = {
        "accuracy": 0.80,
        "reagents": {
            "KIT-COC-04": {
                "synthetic_accuracy_on_expected_colours": 0.75,
                "synthetic_false_drug_rate": 0.02,
            }
        },
    }
    candidate = {
        "accuracy": 0.79,
        "reagents": {
            "KIT-COC-04": {
                "synthetic_accuracy_on_expected_colours": 0.70,
                "synthetic_false_drug_rate": 0.08,
            }
        },
    }
    baseline_path = tmp_path / "baseline.json"
    candidate_path = tmp_path / "candidate.json"
    baseline_path.write_text(json.dumps(baseline), encoding="utf-8")
    candidate_path.write_text(json.dumps(candidate), encoding="utf-8")
    script = Path(__file__).resolve().parents[1] / "scripts" / "check_model_regression.py"
    completed = subprocess.run(
        [sys.executable, str(script), str(baseline_path), str(candidate_path)],
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 1
    assert "reagent accuracy worsened" in completed.stderr
    assert "false-drug rate worsened" in completed.stderr
