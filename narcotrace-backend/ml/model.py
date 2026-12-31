"""Shared MobileNetV3-Small architecture and reagent/class taxonomy."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import cv2
import tensorflow as tf
from tensorflow import keras
from tensorflow.keras import layers
from app.ml.preprocess import mean_lab, prepare

IMAGE_SIZE = 224
EMBEDDING_SIZE = 16
FINE_TUNE_LAYERS = 20
REQUIRED_COLUMNS = {
    "file", "reagent", "reagent_id", "label", "label_kind",
    "presumptive_group", "kind", "split", "session",
}


def load_taxonomy(dataset_dir: Path) -> dict[str, Any]:
    kits_path = dataset_dir / "kits.json"
    manifest_path = dataset_dir / "manifest.csv"
    kits = json.loads(kits_path.read_text(encoding="utf-8"))
    manifest = pd.read_csv(manifest_path, keep_default_na=False)
    missing = REQUIRED_COLUMNS - set(manifest.columns)
    if missing:
        raise ValueError(f"Dataset manifest is missing columns: {sorted(missing)}")
    if not isinstance(kits, dict) or not kits:
        raise ValueError("kits.json must contain reagent class lists")

    reagents = list(kits)
    reagent_indices = {name: index for index, name in enumerate(reagents)}
    labels: dict[str, list[str]] = {}
    class_indices: dict[tuple[str, str], int] = {}
    class_names: list[str] = []
    for reagent in reagents:
        classes = kits[reagent].get("classes")
        if not isinstance(classes, list) or not classes or len(set(classes)) != len(classes):
            raise ValueError(f"Invalid or duplicate classes for reagent {reagent}")
        labels[reagent] = classes
        for name in classes:
            class_indices[(reagent, name)] = len(class_names)
            class_names.append(name)

    expected_pairs = set(class_indices)
    observed_pairs = set(zip(manifest["reagent"], manifest["label"]))
    if expected_pairs != observed_pairs:
        raise ValueError(
            "Manifest reagent/label pairs do not match kits.json; "
            f"missing={sorted(expected_pairs - observed_pairs)[:5]}, "
            f"unexpected={sorted(observed_pairs - expected_pairs)[:5]}"
        )
    if set(manifest["split"]) != {"train", "val", "test"}:
        raise ValueError("Manifest must contain train, val, and test splits")
    if manifest["session"].eq("").any():
        raise ValueError("Every dataset row must identify its capture session")
    split_sessions = {
        split: set(manifest.loc[manifest["split"] == split, "session"])
        for split in ("train", "val", "test")
    }
    for first, second in (("train", "val"), ("train", "test"), ("val", "test")):
        overlap = split_sessions[first] & split_sessions[second]
        if overlap:
            raise ValueError(f"Capture sessions overlap between {first} and {second}: {sorted(overlap)[:5]}")

    class_metadata: dict[tuple[str, str], dict[str, str]] = {}
    for (reagent, label), records in manifest.groupby(["reagent", "label"], sort=False):
        groups = set(records["presumptive_group"])
        kinds = set(records["kind"])
        if len(groups) != 1 or len(kinds) != 1:
            raise ValueError(f"Inconsistent group or kind for {reagent}/{label}")
        class_metadata[(reagent, label)] = {
            "presumptive_group": next(iter(groups)),
            "kind": next(iter(kinds)),
            "label_kind": records.iloc[0]["label_kind"],
        }

    valid_mask = np.zeros((len(reagents), len(class_names)), dtype=bool)
    for reagent, classes in labels.items():
        for name in classes:
            valid_mask[reagent_indices[reagent], class_indices[(reagent, name)]] = True
    return {
        "kits": kits,
        "reagents": reagents,
        "labels": labels,
        "class_names": class_names,
        "reagent_indices": reagent_indices,
        "class_indices": class_indices,
        "class_metadata": class_metadata,
        "valid_mask": valid_mask.tolist(),
        "manifest": manifest,
    }


def split_rows(taxonomy: dict[str, Any], split: str, fraction: float, seed: int) -> pd.DataFrame:
    rows = taxonomy["manifest"].loc[taxonomy["manifest"]["split"] == split].copy()
    if rows.empty:
        raise ValueError(f"Dataset split is empty: {split}")
    if fraction < 1:
        selected: list[int] = []
        for _, group in rows.groupby(["reagent", "label"], sort=False):
            count = max(1, int(np.ceil(len(group) * fraction)))
            selected.extend(group.sample(n=count, random_state=seed).index.tolist())
        rows = rows.loc[sorted(selected)].copy()
    return rows.reset_index(drop=True)


def _augment_image(image: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    pixels = image.astype(np.float32)
    contrast = float(rng.uniform(0.96, 1.04))
    brightness = float(rng.uniform(-5.0, 5.0))
    white_balance = rng.uniform(0.97, 1.03, size=(1, 1, 3)).astype(np.float32)
    pixels = (pixels - 127.5) * contrast + 127.5 + brightness
    pixels *= white_balance
    pixels = np.clip(pixels, 0, 255).astype(np.uint8)
    if rng.random() < 0.15:
        pixels = cv2.GaussianBlur(pixels, (3, 3), 0.35)
    if rng.random() < 0.25:
        noise = rng.normal(0, 1.2, pixels.shape).astype(np.float32)
        pixels = np.clip(pixels.astype(np.float32) + noise, 0, 255).astype(np.uint8)
    return pixels


def dataset(
    rows: pd.DataFrame,
    dataset_dir: Path,
    taxonomy: dict[str, Any],
    *,
    batch_size: int,
    training: bool,
    seed: int,
    baseline_preprocessing: bool = False,
    label_smoothing: float = 0.0,
    lab_features: bool = False,
) -> tf.data.Dataset:
    if not 0.0 <= label_smoothing < 1.0:
        raise ValueError("label_smoothing must be in [0, 1)")
    records = rows.to_dict("records")
    iteration = 0

    def generate():
        nonlocal iteration
        epoch = iteration
        iteration += 1
        for row_index, row in enumerate(records):
            relative = Path(str(row["file"]))
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError(f"Dataset image path escapes dataset root: {relative}")
            image_path = dataset_dir / relative
            image = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
            if image is None:
                raise FileNotFoundError(f"Unable to read dataset image: {image_path}")
            if training:
                image = _augment_image(
                    image,
                    np.random.default_rng(np.random.SeedSequence([seed, epoch, row_index])),
                )
            if baseline_preprocessing:
                baseline = cv2.resize(image, (IMAGE_SIZE, IMAGE_SIZE), interpolation=cv2.INTER_AREA)
                prepared = cv2.cvtColor(baseline, cv2.COLOR_BGR2RGB)
            else:
                prepared, _ = prepare(image)
            if prepared.shape != (IMAGE_SIZE, IMAGE_SIZE, 3):
                raise ValueError(f"Unexpected preprocessed image shape: {prepared.shape}")
            reagent_index = taxonomy["reagent_indices"][row["reagent"]]
            class_index = taxonomy["class_indices"][(row["reagent"], row["label"])]
            if label_smoothing:
                valid_indices = [
                    taxonomy["class_indices"][(row["reagent"], name)]
                    for name in taxonomy["labels"][row["reagent"]]
                ]
                target = np.zeros(len(taxonomy["class_names"]), dtype=np.float32)
                target[valid_indices] = label_smoothing / max(len(valid_indices) - 1, 1)
                target[class_index] = 1.0 - label_smoothing
                label: np.ndarray | np.int32 = target
            else:
                label = np.int32(class_index)
            inputs: dict[str, np.ndarray | np.int32] = {
                "image": prepared.astype(np.float32, copy=False),
                "reagent_id": np.int32(reagent_index),
            }
            if lab_features:
                inputs["mean_lab"] = mean_lab(prepared)
            yield inputs, label

    label_spec: tf.TensorSpec
    if label_smoothing:
        label_spec = tf.TensorSpec((len(taxonomy["class_names"]),), tf.float32)
    else:
        label_spec = tf.TensorSpec((), tf.int32)
    input_spec: dict[str, tf.TensorSpec] = {
        "image": tf.TensorSpec((IMAGE_SIZE, IMAGE_SIZE, 3), tf.float32),
        "reagent_id": tf.TensorSpec((), tf.int32),
    }
    if lab_features:
        input_spec["mean_lab"] = tf.TensorSpec((3,), tf.float32)
    signature = (input_spec, label_spec)
    result = tf.data.Dataset.from_generator(generate, output_signature=signature)
    if training:
        result = result.shuffle(len(records), seed=seed, reshuffle_each_iteration=True)
    options = tf.data.Options()
    options.experimental_deterministic = True
    return result.with_options(options).batch(batch_size).prefetch(1)


@keras.utils.register_keras_serializable(package="NarcoTrace")
class MaskedLogits(layers.Layer):
    def __init__(self, valid_mask: list[list[bool]], **kwargs: Any):
        super().__init__(**kwargs)
        self.valid_mask = valid_mask

    def call(self, inputs: tuple[tf.Tensor, tf.Tensor]) -> tf.Tensor:
        logits, reagent_ids = inputs
        mask = tf.gather(tf.constant(self.valid_mask, dtype=tf.bool), reagent_ids)
        return tf.where(mask, logits, tf.cast(-1e9, logits.dtype))

    def get_config(self) -> dict[str, Any]:
        return {**super().get_config(), "valid_mask": self.valid_mask}


def build_model(
    taxonomy: dict[str, Any],
    *,
    imagenet_weights: bool = True,
    lab_features: bool = False,
) -> keras.Model:
    image = keras.Input((IMAGE_SIZE, IMAGE_SIZE, 3), dtype="float32", name="image")
    reagent_id = keras.Input((), dtype="int32", name="reagent_id")
    backbone = keras.applications.MobileNetV3Small(
        input_shape=(IMAGE_SIZE, IMAGE_SIZE, 3),
        include_top=False,
        weights="imagenet" if imagenet_weights else None,
        include_preprocessing=True,
        name="mobilenetv3_small",
    )
    backbone.trainable = False
    features = backbone(image, training=False)
    features = layers.GlobalAveragePooling2D(name="image_pool")(features)
    model_inputs: dict[str, keras.KerasTensor] = {
        "image": image,
        "reagent_id": reagent_id,
    }
    if lab_features:
        mean_lab = keras.Input((3,), dtype="float32", name="mean_lab")
        features = layers.Concatenate(name="image_lab_features")([features, mean_lab])
        model_inputs["mean_lab"] = mean_lab
    reagent = layers.Embedding(
        input_dim=len(taxonomy["reagents"]),
        output_dim=EMBEDDING_SIZE,
        name="reagent_embedding",
    )(reagent_id)
    combined = layers.Concatenate(name="image_reagent_features")([features, reagent])
    combined = layers.Dense(256, activation="relu", name="classifier_hidden")(combined)
    combined = layers.Dropout(0.25, name="classifier_dropout")(combined)
    logits = layers.Dense(len(taxonomy["class_names"]), name="class_logits")(combined)
    outputs = MaskedLogits(taxonomy["valid_mask"], name="reagent_class_mask")([logits, reagent_id])
    return keras.Model(
        inputs=model_inputs,
        outputs=outputs,
        name=(
            "narcotrace_drug_mobilenetv3_small_lab"
            if lab_features
            else "narcotrace_drug_mobilenetv3_small"
        ),
    )


def unfreeze_top_layers(model: keras.Model, count: int = FINE_TUNE_LAYERS) -> None:
    backbone = model.get_layer("mobilenetv3_small")
    backbone.trainable = True
    trainable_from = max(0, len(backbone.layers) - count)
    for index, layer in enumerate(backbone.layers):
        layer.trainable = index >= trainable_from and not isinstance(layer, layers.BatchNormalization)
