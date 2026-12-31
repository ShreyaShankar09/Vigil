"""Train the reagent-conditioned drug reaction classifier using fixed manifest splits."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import tensorflow as tf
from tensorflow import keras

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from ml.model import (
    IMAGE_SIZE,
    build_model,
    dataset,
    load_taxonomy,
    split_rows,
    unfreeze_top_layers,
)

ML_DIR = Path(__file__).resolve().parent
DEFAULT_DATASET = BACKEND_DIR.parent / "data" / "narcotrace-drug-dataset"
DEFAULT_OUTPUT = BACKEND_DIR / "app" / "ml" / "models"


def atomic_json(path: Path, value: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def dataset_version(dataset_dir: Path) -> str:
    card = (dataset_dir / "DATASET_CARD.md").read_text(encoding="utf-8")
    match = re.search(r"Dataset\s+v([\w.-]+)", card, re.IGNORECASE)
    if match:
        return f"v{match.group(1)}"
    title_match = re.search(r"Dataset\s+(.+)$", card, re.IGNORECASE | re.MULTILINE)
    if not title_match:
        raise ValueError("DATASET_CARD.md does not identify the dataset version")
    return title_match.group(1).strip()


def compile_model(
    model: keras.Model,
    learning_rate: float,
    *,
    decay_steps: int,
    label_smoothing: float,
) -> None:
    schedule = (
        keras.optimizers.schedules.CosineDecay(
            initial_learning_rate=learning_rate,
            decay_steps=max(decay_steps, 1),
            alpha=0.1,
        )
        if decay_steps > 0
        else learning_rate
    )
    categorical_targets = label_smoothing > 0
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=schedule),
        loss=(
            keras.losses.CategoricalCrossentropy(from_logits=True)
            if categorical_targets
            else keras.losses.SparseCategoricalCrossentropy(from_logits=True)
        ),
        metrics=[
            keras.metrics.CategoricalAccuracy(name="accuracy")
            if categorical_targets
            else keras.metrics.SparseCategoricalAccuracy(name="accuracy")
        ],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--epochs", type=int, help="Total epoch budget across both stages.")
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--fraction", type=float, default=1.0, help="Stratified train/validation fraction for smoke runs.")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--smoke", action="store_true", help="Run a 1-epoch, 5%-data pipeline smoke test.")
    parser.add_argument("--long-training", action="store_true", help="Use the 40-epoch cosine/smoothed fine-tuning setup.")
    parser.add_argument("--lab-features", action="store_true", help="Append mean Lab from the prepared sample crop.")
    args = parser.parse_args()
    if args.epochs is None:
        args.epochs = 40 if args.long_training else 20
    if args.smoke:
        args.epochs = 1
        args.fraction = 0.05
    if args.epochs < 1 or args.batch_size < 1 or not 0 < args.fraction <= 1:
        parser.error("--epochs and --batch-size must be positive; --fraction must be in (0, 1]")
    dataset_dir = args.dataset_dir.resolve()
    output_dir = args.output_dir.resolve()
    if not dataset_dir.is_dir():
        raise FileNotFoundError(f"Dataset directory not found: {dataset_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)

    tf.keras.utils.set_random_seed(args.seed)
    tf.config.experimental.enable_op_determinism()
    taxonomy = load_taxonomy(dataset_dir)
    train_rows = split_rows(taxonomy, "train", args.fraction, args.seed)
    val_rows = split_rows(taxonomy, "val", args.fraction, args.seed)
    full_train_count = int((taxonomy["manifest"]["split"] == "train").sum())
    print(
        f"Training on {len(train_rows)}/{full_train_count} "
        f"train images; validating on {len(val_rows)} manifest val images; "
        f"{len(taxonomy['class_names'])} reagent/class outputs.",
        flush=True,
    )
    label_smoothing = 0.05 if args.long_training else 0.0
    train_data = dataset(
        train_rows, dataset_dir, taxonomy,
        batch_size=args.batch_size, training=True, seed=args.seed,
        label_smoothing=label_smoothing,
        lab_features=args.lab_features,
    )
    val_data = dataset(
        val_rows, dataset_dir, taxonomy,
        batch_size=args.batch_size, training=False, seed=args.seed,
        label_smoothing=label_smoothing,
        lab_features=args.lab_features,
    )
    model = build_model(taxonomy, lab_features=args.lab_features)
    stage1_epochs = max(1, args.epochs // 2)
    stage2_epochs = args.epochs - stage1_epochs
    patience = 6 if args.long_training else 4
    steps_per_epoch = (len(train_rows) + args.batch_size - 1) // args.batch_size
    callbacks = lambda stage: [
        keras.callbacks.EarlyStopping(
            monitor="val_loss",
            patience=patience,
            restore_best_weights=True,
            verbose=1,
        ),
        keras.callbacks.CSVLogger(str(output_dir / f"{stage}_history.csv")),
    ]

    compile_model(
        model,
        1e-3,
        decay_steps=steps_per_epoch * stage1_epochs if args.long_training else 0,
        label_smoothing=label_smoothing,
    )
    model.fit(
        train_data,
        validation_data=val_data,
        epochs=stage1_epochs,
        callbacks=callbacks("frozen"),
        verbose=2,
    )
    if stage2_epochs:
        unfreeze_top_layers(model, count=40 if args.long_training else 20)
        compile_model(
            model,
            1e-5,
            decay_steps=steps_per_epoch * stage2_epochs if args.long_training else 0,
            label_smoothing=label_smoothing,
        )
        model.fit(
            train_data,
            validation_data=val_data,
            epochs=stage2_epochs,
            callbacks=callbacks("fine_tune"),
            verbose=2,
        )

    model_path = output_dir / "narcotrace_drug_classifier.keras"
    model.save(model_path)
    labels_path = output_dir / "labels.json"
    atomic_json(labels_path, taxonomy["labels"])
    manifest_hash = hashlib.sha256((dataset_dir / "manifest.csv").read_bytes()).hexdigest()
    model_variant = "-lab" if args.lab_features else ""
    version = (
        f"narcotrace-drug-mobilenetv3-small{model_variant}-"
        f"{date.today().strftime('%Y%m%d')}"
    )
    card = {
        "name": "NarcoTrace drug reaction classifier",
        "model_version": version,
        "architecture": (
            "MobileNetV3-Small + mean Lab + reagent embedding + reagent-masked logits"
            if args.lab_features
            else "MobileNetV3-Small + reagent embedding + reagent-masked logits"
        ),
        "status": "SYNTHETIC DATA ONLY - not validated on real laboratory photos",
        "dataset_version": dataset_version(dataset_dir),
        "dataset_manifest_sha256": manifest_hash,
        "date": datetime.now(timezone.utc).date().isoformat(),
        "seed": args.seed,
        "input": [None, IMAGE_SIZE, IMAGE_SIZE, 3],
        "reagent_input": [None],
        "output_size": len(taxonomy["class_names"]),
        "class_count_by_reagent": {name: len(items) for name, items in taxonomy["labels"].items()},
        "training": {
            "epochs_budget": args.epochs,
            "train_fraction": args.fraction,
            "train_images": len(train_rows),
            "validation_images": len(val_rows),
            "split_sessions_verified": True,
            "hue_augmentation": False,
            "augmentation": "small brightness/contrast/white-balance jitter, blur, and sensor noise",
            "early_stopping_patience": patience,
            "unfrozen_backbone_layers": 40 if args.long_training else 20,
            "cosine_learning_rate_decay": args.long_training,
            "label_smoothing": label_smoothing,
            "mean_lab_features": args.lab_features,
        },
        "metrics": None,
        "artifacts": {"keras": model_path.name, "labels": labels_path.name},
        "limitations": [
            "All training and evaluation images are synthetic.",
            "The model is a presumptive screening aid and cannot identify or confirm a substance.",
            "Real-kit laboratory validation is required before operational use.",
        ],
    }
    if args.lab_features:
        card["lab_input"] = [None, 3]
    atomic_json(output_dir / "model_card.json", card)
    print(f"Saved model: {model_path}", flush=True)
    print(f"Saved labels: {labels_path}", flush=True)


if __name__ == "__main__":
    main()
