import numpy as np
import pytest

from ml_training.compare_models import (
    compute_metrics,
    evaluate_regression_gates,
    generate_comparison_markdown,
)


def test_compute_metrics():
    classes = ["blue", "purple", "no_reaction"]
    labels_true = np.array([0, 1, 2, 0, 1, 2])
    labels_pred = np.array([0, 1, 1, 0, 1, 2])  # 5 out of 6 correct
    card_found = np.array([True, True, True, False, False, False])

    metrics = compute_metrics(labels_true, labels_pred, card_found, classes)

    # Total: 5/6 = 83.3%
    assert abs(metrics["accuracy"] - 5 / 6) < 1e-4
    # Card found: first 3 samples: [0, 1, 2] vs [0, 1, 1] -> 2/3 = 66.7%
    assert abs(metrics["card_found_accuracy"] - 2 / 3) < 1e-4
    assert metrics["card_found_count"] == 3
    assert metrics["total_count"] == 6

    # Per-class checks
    assert "blue" in metrics["per_class"]
    assert metrics["per_class"]["blue"]["precision"] == 1.0


def test_evaluate_regression_gates():
    config = {
        "baseline_accuracy_floor": 0.87,
        "regression_accuracy_tolerance": 0.01,
    }

    # Case 1: Pass
    results_pass = {
        "small_cnn": {"card_found_accuracy": 0.925},
        "mobilenetv3_small": {"card_found_accuracy": 0.910},
        "lab_nn": {"card_found_accuracy": 0.850},
    }
    passed, failures = evaluate_regression_gates(results_pass, config)
    assert passed is True
    assert len(failures) == 0

    # Case 2: Fail because best model is below floor
    results_fail = {
        "small_cnn": {"card_found_accuracy": 0.800},
        "mobilenetv3_small": {"card_found_accuracy": 0.810},
    }
    passed, failures = evaluate_regression_gates(results_fail, config)
    assert passed is False
    assert any("below baseline floor" in f for f in failures)


def test_generate_comparison_markdown():
    classes = ["blue", "purple"]
    results = {
        "small_cnn": {
            "accuracy": 0.88,
            "card_found_accuracy": 0.92,
            "card_found_count": 92,
            "total_count": 100,
            "per_class": {
                "blue": {"f1": 0.94},
                "purple": {"f1": 0.91},
            },
        },
        "lab_nn": {
            "accuracy": 0.80,
            "card_found_accuracy": 0.84,
            "card_found_count": 84,
            "total_count": 100,
            "per_class": {
                "blue": {"f1": 0.85},
                "purple": {"f1": 0.82},
            },
        },
    }

    md = generate_comparison_markdown(
        results,
        selected_model="small_cnn",
        classes=classes,
        passed_gates=True,
        failures=[],
        run_date="2026-11-25 09:00 UTC",
    )

    assert "# Model comparison status" in md
    assert "`small_cnn` (Selected)" in md
    assert "SYNTHETIC BASELINE" in md
    assert "| Candidate Model |" in md
    assert "| `blue` |" in md
