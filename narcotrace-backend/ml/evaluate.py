"""Evaluate the trained model once on the held-out test split and save reports."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import tensorflow as tf
from sklearn.metrics import confusion_matrix
from tensorflow import keras

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from ml.model import dataset, load_taxonomy, split_rows

ML_DIR = Path(__file__).resolve().parent
DEFAULT_DATASET = BACKEND_DIR.parent / "data" / "narcotrace-drug-dataset"
DEFAULT_MODEL_DIR = BACKEND_DIR / "app" / "ml" / "models"
DEFAULT_REPORT_DIR = ML_DIR / "reports"


def _write_class_metrics(path: Path, taxonomy: dict, truth: np.ndarray, predicted: np.ndarray) -> None:
    fields = ("reagent", "class", "precision", "recall", "f1", "support")
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for reagent in taxonomy["reagents"]:
            for name in taxonomy["labels"][reagent]:
                class_id = taxonomy["class_indices"][(reagent, name)]
                true_mask = truth == class_id
                predicted_mask = predicted == class_id
                tp = int(np.count_nonzero(true_mask & predicted_mask))
                support = int(np.count_nonzero(true_mask))
                precision = tp / int(np.count_nonzero(predicted_mask)) if predicted_mask.any() else 0.0
                recall = tp / support if support else 0.0
                f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
                writer.writerow({
                    "reagent": reagent,
                    "class": name,
                    "precision": f"{precision:.6f}",
                    "recall": f"{recall:.6f}",
                    "f1": f"{f1:.6f}",
                    "support": support,
                })


def _save_confusion_matrices(
    report_dir: Path,
    taxonomy: dict,
    rows,
    truth: np.ndarray,
    predicted: np.ndarray,
    split: str,
) -> None:
    for reagent in taxonomy["reagents"]:
        labels = taxonomy["labels"][reagent]
        ids = [taxonomy["class_indices"][(reagent, name)] for name in labels]
        selected = np.asarray([value == reagent for value in rows["reagent"]])
        matrix = confusion_matrix(truth[selected], predicted[selected], labels=ids)
        figure_width = max(9, min(22, len(labels) * 0.65))
        figure, axis = plt.subplots(figsize=(figure_width, figure_width * 0.78))
        image = axis.imshow(matrix, interpolation="nearest", cmap="Blues")
        figure.colorbar(image, ax=axis, fraction=0.046, pad=0.04)
        axis.set(
            title=f"Synthetic {split} confusion matrix: {reagent}",
            xlabel="Predicted class",
            ylabel="True class",
            xticks=np.arange(len(labels)),
            yticks=np.arange(len(labels)),
            xticklabels=labels,
            yticklabels=labels,
        )
        axis.tick_params(axis="x", labelrotation=70, labelsize=7)
        axis.tick_params(axis="y", labelsize=7)
        figure.tight_layout()
        figure.savefig(report_dir / f"confusion_{reagent}.png", dpi=160)
        plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT_DIR)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--split", choices=("val", "test"), default="test")
    parser.add_argument(
        "--baseline-preprocessing",
        action="store_true",
        help="Evaluate an archived baseline model with the original full-frame resize pipeline.",
    )
    parser.add_argument(
        "--lab-features",
        action="store_true",
        help="Supply the mean Lab input expected by a model trained with --lab-features.",
    )
    args = parser.parse_args()
    dataset_dir = args.dataset_dir.resolve()
    model_dir = args.model_dir.resolve()
    report_dir = args.report_dir.resolve()
    metrics_path = report_dir / "metrics.json"
    if args.split == "test" and metrics_path.exists():
        raise FileExistsError(
            f"Test evaluation report already exists at {metrics_path}; "
            "refusing to evaluate or tune against the test split again."
        )
    report_dir.mkdir(parents=True, exist_ok=True)
    taxonomy = load_taxonomy(dataset_dir)
    rows = split_rows(taxonomy, args.split, 1.0, 7)
    model_path = model_dir / "narcotrace_drug_classifier.keras"
    model = keras.models.load_model(model_path)
    test_data = dataset(
        rows, dataset_dir, taxonomy,
        batch_size=args.batch_size, training=False, seed=7,
        baseline_preprocessing=args.baseline_preprocessing,
        lab_features=args.lab_features,
    )
    logits = model.predict(test_data, verbose=0)
    truth = np.asarray([
        taxonomy["class_indices"][(row.reagent, row.label)]
        for row in rows.itertuples(index=False)
    ])
    predicted = logits.argmax(axis=1)
    top_k = np.argpartition(logits, -min(3, logits.shape[1]), axis=1)[:, -min(3, logits.shape[1]):]
    substance_top3 = np.any(top_k == truth[:, None], axis=1)

    true_groups = np.asarray([row.presumptive_group for row in rows.itertuples(index=False)])
    predicted_groups = np.asarray([
        taxonomy["class_metadata"][(row.reagent, taxonomy["class_names"][class_id])]["presumptive_group"]
        for row, class_id in zip(rows.itertuples(index=False), predicted)
    ])
    grouped = true_groups != ""
    group_top1 = float(np.mean(predicted_groups[grouped] == true_groups[grouped]))
    class_top1 = float(np.mean(predicted == truth))
    class_top3 = float(np.mean(substance_top3))

    per_reagent: dict[str, dict[str, float | int]] = {}
    for reagent in taxonomy["reagents"]:
        selected = np.asarray([value == reagent for value in rows["reagent"]])
        reagent_truth = truth[selected]
        reagent_predicted = predicted[selected]
        per_reagent[reagent] = {
            "top1_accuracy": float(np.mean(reagent_truth == reagent_predicted)),
            "count": int(selected.sum()),
        }

    confounder_mask = rows["kind"].to_numpy() == "confounder"
    confounder_count = int(confounder_mask.sum())
    predicted_drug = np.asarray([
        taxonomy["class_metadata"][(row.reagent, taxonomy["class_names"][class_id])]["kind"]
        == "drug_or_pharmaceutical"
        for row, class_id in zip(rows.itertuples(index=False), predicted)
    ])
    false_drug_count = int(np.count_nonzero(confounder_mask & predicted_drug))
    false_drug_rate = false_drug_count / confounder_count if confounder_count else None

    confounder_groups: set[tuple[str, str]] = set()
    for (reagent, label), metadata in taxonomy["class_metadata"].items():
        group = metadata["presumptive_group"]
        if metadata["kind"] == "confounder" and group:
            confounder_groups.add((reagent, group))
    group_false_drug_count = int(sum(
        1 for row, class_id in zip(rows.itertuples(index=False), predicted)
        if row.kind == "confounder"
        and (row.reagent, taxonomy["class_metadata"][
            (row.reagent, taxonomy["class_names"][class_id])
        ]["presumptive_group"]) not in confounder_groups
    ))
    group_false_drug_rate = group_false_drug_count / confounder_count if confounder_count else None
    control_accuracy: dict[str, dict[str, float | int]] = {}
    for control in ("no_reaction", "partial", "unreadable"):
        selected = rows["label"].to_numpy() == control
        support = int(selected.sum())
        control_accuracy[control] = {
            "accuracy": float(np.mean(predicted[selected] == truth[selected])) if support else 0.0,
            "count": support,
        }

    metrics = {
        "evaluation_data": f"synthetic {args.split} split",
        "evaluation_images": len(rows),
        "test_images": len(rows) if args.split == "test" else None,
        "group_top1_accuracy": group_top1,
        "group_top1_support": int(grouped.sum()),
        "substance_top1_accuracy": class_top1,
        "substance_top3_accuracy": class_top3,
        "per_reagent_accuracy": per_reagent,
        "false_drug_rate_on_confounders": {
            "rate": false_drug_rate,
            "predicted_as_drug": false_drug_count,
            "confounder_images": confounder_count,
        },
        "group_false_drug_rate_on_confounders": {
            "rate": group_false_drug_rate,
            "predicted_group_has_no_confounder": group_false_drug_count,
            "confounder_images": confounder_count,
        },
        "control_class_accuracy": control_accuracy,
        "test_evaluated_once": args.split == "test",
    }
    _write_class_metrics(report_dir / "per_class_metrics.csv", taxonomy, truth, predicted)
    _save_confusion_matrices(report_dir, taxonomy, rows, truth, predicted, args.split)
    metrics_path.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")

    model_card_path = model_dir / "model_card.json"
    card = json.loads(model_card_path.read_text(encoding="utf-8"))
    card["metrics"] = metrics
    card["evaluation_report"] = str(metrics_path.relative_to(model_dir)) if metrics_path.is_relative_to(model_dir) else str(metrics_path)
    model_card_path.write_text(json.dumps(card, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Synthetic {args.split} evaluation")
    print("| Metric | Result |")
    print("|---|---:|")
    print(f"| Presumptive-group top-1 ({int(grouped.sum())} samples) | {group_top1:.4f} |")
    print(f"| Substance top-1 ({len(rows)} samples) | {class_top1:.4f} |")
    print(f"| Substance top-3 ({len(rows)} samples) | {class_top3:.4f} |")
    print(f"| False-drug rate on confounders | {false_drug_count}/{confounder_count} ({false_drug_rate:.4f}) |")
    for control, result in control_accuracy.items():
        print(f"| {control} accuracy | {result['accuracy']:.4f} ({result['count']} samples) |")
    print(f"Reports: {report_dir}")


if __name__ == "__main__":
    main()
