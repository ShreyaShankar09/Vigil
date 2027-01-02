from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from ai_edge_litert.interpreter import Interpreter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ml import kits


THRESHOLDS = tuple(round(value / 100, 2) for value in range(70, 96, 5))


def probabilities(
    model_path: Path,
    cache_dir: Path,
    split: str,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    cache = np.load(cache_dir / f"cal_{split}.npz")
    metadata = pd.read_csv(cache_dir / f"cal_{split}_meta.csv", keep_default_na=False)
    images = cache["images"].astype(np.float32)
    true_colours = metadata["label"].astype(str).to_numpy()
    card_found = metadata["card_found"].astype(bool).to_numpy()
    exposure = metadata["exposure"].astype(str).to_numpy()

    interpreter = Interpreter(model_path=str(model_path))
    interpreter.allocate_tensors()
    input_index = interpreter.get_input_details()[0]["index"]
    output_index = interpreter.get_output_details()[0]["index"]
    all_probabilities = []
    for image in images:
        interpreter.set_tensor(input_index, image[None])
        interpreter.invoke()
        all_probabilities.append(interpreter.get_tensor(output_index)[0].copy())
    return np.asarray(all_probabilities), true_colours, card_found, exposure


def measure(
    probabilities: np.ndarray,
    true_colours: np.ndarray,
    card_found: np.ndarray,
    exposure: np.ndarray,
    kit_id: str,
    threshold: float,
) -> dict:
    card = json.loads((Path(__file__).resolve().parents[1] / "app" / "ml" / "models" / "model_card.json").read_text())
    classes = card["classes"]
    predicted_ids = probabilities.argmax(axis=1)
    predicted_colours = np.asarray([classes[index] for index in predicted_ids])
    confidence = probabilities.max(axis=1)
    kit = kits.KITS[kit_id]

    definite = np.zeros(len(true_colours), dtype=bool)
    exact_correct = np.zeros(len(true_colours), dtype=bool)
    group_correct = np.zeros(len(true_colours), dtype=bool)
    exact_definite_correct = np.zeros(len(true_colours), dtype=bool)
    group_definite_correct = np.zeros(len(true_colours), dtype=bool)

    exact_drug_samples = np.zeros(len(true_colours), dtype=bool)
    group_drug_samples = np.zeros(len(true_colours), dtype=bool)
    exact_definite_samples = np.zeros(len(true_colours), dtype=bool)
    group_definite_samples = np.zeros(len(true_colours), dtype=bool)

    exact_map = {colour: drug for colour, drug in kit["expected"].items()}
    group_map: dict[str, set[str]] = {}
    if kit_id == "KIT-OPI-01":
        group_map = {
            "purple": {"Heroin / Opiates"},
            "purple_black": {"Heroin / Opiates", "MDMA / MDA"},
        }
    elif kit_id == "KIT-MDMA-03":
        group_map = {
            "purple": {"Heroin / Opiates", "MDMA / MDA"},
            "purple_black": {"MDMA / MDA"},
        }
    elif kit_id == "KIT-METH-05":
        group_map = {
            "orange_brown": {"Amphetamine-type"},
            "orange_red": {"Amphetamine-type"},
        }
    elif kit_id == "KIT-COC-04":
        group_map = {"blue": {"Cocaine"}}
    elif kit_id == "KIT-THC-02":
        group_map = {"purple": {"Cannabis (THC)"}}

    for index, actual in enumerate(true_colours):
        if actual in exact_map:
            exact_drug_samples[index] = True
        if actual in group_map:
            group_drug_samples[index] = True

    for index, (predicted, actual, conf, found, light) in enumerate(
        zip(predicted_colours, true_colours, confidence, card_found, exposure)
    ):
        if not found or light in ("dark", "clipped") or conf < threshold:
            continue
        if predicted in kit["expected"]:
            definite[index] = True
            predicted_drug = kit["expected"][predicted]
            actual_drug = kit["expected"].get(actual)
            if actual_drug is not None:
                exact_correct[index] = predicted_drug == actual_drug
                predicted_group = {predicted_drug}
                actual_group = group_map.get(actual)
                if actual_group is not None:
                    group_correct[index] = bool(predicted_group & actual_group)
            if actual in exact_map:
                exact_definite_samples[index] = True
                exact_definite_correct[index] = predicted_drug == exact_map[actual]
            if actual in group_map:
                group_definite_samples[index] = True
                predicted_group = {predicted_drug}
                group_definite_correct[index] = bool(
                    predicted_group & group_map[actual]
                )
        elif predicted == "no_reaction":
            definite[index] = True

    coverage = float(definite.mean())
    exact_accuracy = (
        float(exact_correct[exact_drug_samples].mean())
        if exact_drug_samples.any()
        else None
    )
    group_accuracy = (
        float(group_correct[group_drug_samples].mean())
        if group_drug_samples.any()
        else None
    )
    exact_definite_accuracy = (
        float(exact_definite_correct[exact_definite_samples].mean())
        if exact_definite_samples.any()
        else None
    )
    group_definite_accuracy = (
        float(group_definite_correct[group_definite_samples].mean())
        if group_definite_samples.any()
        else None
    )
    return {
        "threshold": threshold,
        "coverage": coverage,
        "definite_count": int(definite.sum()),
        "exact_drug_top1": exact_accuracy,
        "exact_drug_count": int(exact_drug_samples.sum()),
        "exact_non_inconclusive_top1": exact_definite_accuracy,
        "exact_non_inconclusive_count": int(exact_definite_samples.sum()),
        "group_drug_top1": group_accuracy,
        "group_drug_count": int(group_drug_samples.sum()),
        "group_non_inconclusive_top1": group_definite_accuracy,
        "group_non_inconclusive_count": int(group_definite_samples.sum()),
    }


def choose_threshold(validation: dict[str, list[dict]]) -> dict[str, float]:
    selected = {}
    for kit_id, candidates in validation.items():
        eligible = [row for row in candidates if row["group_drug_top1"] is not None]
        target_met = [row for row in eligible if row["group_drug_top1"] >= 0.85]
        if target_met:
            chosen = max(target_met, key=lambda row: (row["coverage"], row["group_drug_top1"]))
        else:
            chosen = max(
                eligible,
                key=lambda row: (row["group_drug_top1"] or 0.0, row["coverage"]),
            )
        selected[kit_id] = chosen["threshold"]
    return selected


def oracle_top1(
    probabilities: np.ndarray,
    true_colours: np.ndarray,
    card_found: np.ndarray,
    exposure: np.ndarray,
    kit_id: str,
) -> dict:
    card = json.loads(
        (
            Path(__file__).resolve().parents[1]
            / "app"
            / "ml"
            / "models"
            / "model_card.json"
        ).read_text()
    )
    classes = card["classes"]
    predicted_colours = np.asarray(
        [classes[index] for index in probabilities.argmax(axis=1)]
    )
    kit = kits.KITS[kit_id]

    exact_map = {colour: drug for colour, drug in kit["expected"].items()}
    if kit_id == "KIT-OPI-01":
        group_map = {
            "purple": {"Heroin / Opiates"},
            "purple_black": {"Heroin / Opiates", "MDMA / MDA"},
        }
    elif kit_id == "KIT-MDMA-03":
        group_map = {
            "purple": {"Heroin / Opiates", "MDMA / MDA"},
            "purple_black": {"MDMA / MDA"},
        }
    elif kit_id == "KIT-METH-05":
        group_map = {
            "orange_brown": {"Amphetamine-type"},
            "orange_red": {"Amphetamine-type"},
        }
    elif kit_id == "KIT-COC-04":
        group_map = {"blue": {"Cocaine"}}
    elif kit_id == "KIT-THC-02":
        group_map = {"purple": {"Cannabis (THC)"}}
    else:
        group_map = {}

    quality = card_found & np.isin(exposure, ["ok", "dim", "bright", "unknown"])
    exact_correct = []
    group_correct = []
    exact_count = 0
    group_count = 0
    for predicted, actual, usable in zip(predicted_colours, true_colours, quality):
        if not usable:
            continue
        if actual in exact_map:
            exact_count += 1
            exact_correct.append(exact_map[actual] == kit["expected"].get(predicted))
        if actual in group_map:
            group_count += 1
            predicted_group = (
                {kit["expected"][predicted]}
                if predicted in kit["expected"]
                else set()
            )
            if predicted in kit["ambiguous"]:
                if kit_id == "KIT-OPI-01" and predicted == "purple_black":
                    predicted_group = {"Heroin / Opiates", "MDMA / MDA"}
                elif kit_id == "KIT-MDMA-03" and predicted == "purple":
                    predicted_group = {"Heroin / Opiates", "MDMA / MDA"}
            group_correct.append(
                bool(predicted_group & group_map[actual])
                or (
                    predicted in kit["expected"]
                    and bool(
                        {kit["expected"][predicted]} & group_map[actual]
                    )
                )
            )
    return {
        "exact_oracle_top1": float(np.mean(exact_correct)) if exact_count else None,
        "exact_oracle_count": exact_count,
        "group_oracle_top1": float(np.mean(group_correct)) if group_count else None,
        "group_oracle_count": group_count,
    }


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    cache_dir = root.parent / ".accuracy-cache"
    model_path = root / "app" / "ml" / "models" / "narcotrace_cnn_fp32.tflite"

    val_probabilities, val_true, val_card_found, val_exposure = probabilities(
        model_path, cache_dir, "val"
    )
    val_results = {}
    for kit_id in kits.KITS:
        val_results[kit_id] = [
            measure(
                val_probabilities,
                val_true,
                val_card_found,
                val_exposure,
                kit_id,
                threshold,
            )
            for threshold in THRESHOLDS
        ]

    selected = choose_threshold(val_results)

    test_probabilities, test_true, test_card_found, test_exposure = probabilities(
        model_path, cache_dir, "test"
    )
    test_results = {}
    for kit_id, threshold in selected.items():
        test_results[kit_id] = measure(
            test_probabilities,
            test_true,
            test_card_found,
            test_exposure,
            kit_id,
            threshold,
        )
        test_results[kit_id]["oracle"] = oracle_top1(
            test_probabilities,
            test_true,
            test_card_found,
            test_exposure,
            kit_id,
        )

    report = {
        "dataset": "narcotrace-synthetic-dataset/v3",
        "dataset_kind": "synthetic",
        "model": "0.2-synthetic-baseline",
        "threshold_selection": "validation_only",
        "minimum_threshold": 0.70,
        "validation_threshold_candidates": list(THRESHOLDS),
        "selected_thresholds": selected,
        "test": test_results,
        "limitations": [
            "v3 contains synthetic colour/control classes, not drug or reagent-labelled drug samples",
            "Exact-drug top-1 below is chart-colour interpretation only, not real drug identification accuracy",
            "Ambiguous drug colour pairs are marked inconclusive and excluded from exact/group drug accuracy",
            "Nitric acid, Mecke and Mandelin have no repository kit taxonomy",
        ],
    }
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    output_path = root / "app" / "ml" / "models" / "v3_policy_accuracy.json"
    output_path.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
