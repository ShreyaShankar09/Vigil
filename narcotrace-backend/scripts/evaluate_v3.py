from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from ai_edge_litert.interpreter import Interpreter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ml import kits


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset_dir", type=Path)
    parser.add_argument("cache_dir", type=Path)
    parser.add_argument("model_path", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    card = json.loads((args.model_path.parent / "model_card.json").read_text(encoding="utf-8"))
    classes = card["classes"]
    cache = np.load(args.cache_dir / "cal_test.npz")
    metadata = pd.read_csv(args.cache_dir / "cal_test_meta.csv", keep_default_na=False)
    images = cache["images"].astype(np.float32)
    labels = metadata["label"].astype(str).to_numpy()
    card_found = metadata["card_found"].astype(bool).to_numpy()

    interpreter = Interpreter(model_path=str(args.model_path))
    interpreter.allocate_tensors()
    input_index = interpreter.get_input_details()[0]["index"]
    output_index = interpreter.get_output_details()[0]["index"]
    probabilities = []
    for image in images:
        interpreter.set_tensor(input_index, image[None])
        interpreter.invoke()
        probabilities.append(interpreter.get_tensor(output_index)[0].copy())
    probabilities = np.asarray(probabilities)
    predicted_ids = probabilities.argmax(axis=1)
    predicted = np.asarray([classes[index] for index in predicted_ids])
    confidence = probabilities.max(axis=1)
    correct = predicted == labels

    reagent_results = {}
    confounder_classes = {"no_reaction", "partial", "unreadable"}
    for kit_id, kit in kits.KITS.items():
        expected = set(kit["expected"]) | set(kit["ambiguous"])
        relevant = np.isin(labels, list(expected)) if expected else np.zeros(len(labels), dtype=bool)
        positive = np.zeros(len(labels), dtype=bool)
        for label_index, (predicted_label, predicted_confidence) in enumerate(zip(predicted, confidence)):
            if kit["expected"].get(predicted_label) and predicted_confidence >= kits.CONF_MIN and card_found[label_index]:
                positive[label_index] = True
        confounder = np.isin(labels, list(confounder_classes))
        reagent_results[kit_id] = {
            "reagent": kit["reagent"],
            "chart_verified": kit["chart_verified"],
            "read_window_s": kit["read_window_s"],
            "synthetic_accuracy_on_expected_colours": float(
                (predicted[relevant] == labels[relevant]).mean()
            ) if relevant.any() else None,
            "synthetic_false_drug_rate": float(positive[confounder].mean()) if confounder.any() else None,
            "ambiguous_colour_groups": [
                {"colour": colour, "interpretation": substance}
                for colour, substance in kit["ambiguous"].items()
            ],
        }

    report = {
        "dataset_version": "v3",
        "dataset_kind": "synthetic",
        "model_version": card["version"],
        "test_count": len(labels),
        "card_found_count": int(card_found.sum()),
        "accuracy": float(correct.mean()),
        "card_found_accuracy": float(correct[card_found].mean()) if card_found.any() else 0.0,
        "per_class": {
            colour: {
                "precision": float(
                    (np.asarray(predicted == colour) & np.asarray(labels == colour)).sum()
                    / max((predicted == colour).sum(), 1)
                ),
                "recall": float(correct[labels == colour].mean()),
                "f1-score": float(
                    2 * (np.asarray(predicted == colour) & np.asarray(labels == colour)).sum()
                    / max((predicted == colour).sum() + (labels == colour).sum(), 1)
                ),
                "count": int((labels == colour).sum()),
            }
            for colour in classes
        },
        "reagents": reagent_results,
        "missing_manufacturer_data": {
            "Nitric acid": "not represented in the repository kit taxonomy",
            "Mecke": "not represented in the repository kit taxonomy",
            "Mandelin": "not represented in the repository kit taxonomy",
        },
    }
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
