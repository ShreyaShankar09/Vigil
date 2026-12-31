"""Export float16 and validation-qualified dynamic-int8 TFLite model artifacts."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import tensorflow as tf
from tensorflow import keras

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from ml.model import dataset, load_taxonomy, split_rows

ML_DIR = Path(__file__).resolve().parent
DEFAULT_DATASET = BACKEND_DIR.parent / "data" / "narcotrace-drug-dataset"
DEFAULT_MODEL_DIR = BACKEND_DIR / "app" / "ml" / "models"


def convert(model: keras.Model, *, float16: bool, optimize: bool = True) -> bytes:
    converter_model = keras.Model(
        inputs=model.inputs,
        outputs=model.outputs,
        name=f"{model.name}_tflite",
    )
    converter = tf.lite.TFLiteConverter.from_keras_model(converter_model)
    if optimize:
        converter.optimizations = [tf.lite.Optimize.DEFAULT]
    if float16:
        converter.target_spec.supported_types = [tf.float16]
    return converter.convert()


def predictions(model_bytes: bytes, data: tf.data.Dataset) -> np.ndarray:
    interpreter = tf.lite.Interpreter(model_content=model_bytes)
    interpreter.allocate_tensors()
    input_details = interpreter.get_input_details()
    image_detail = next(detail for detail in input_details if len(detail["shape"]) == 4)
    reagent_detail = next(detail for detail in input_details if len(detail["shape"]) == 1)
    lab_detail = next(
        (detail for detail in input_details if len(detail["shape"]) == 2 and detail["shape"][-1] == 3),
        None,
    )
    output_detail = interpreter.get_output_details()[0]
    results: list[np.ndarray] = []
    for inputs, _ in data:
        images = inputs["image"].numpy()
        reagents = inputs["reagent_id"].numpy()
        labs = inputs["mean_lab"].numpy() if lab_detail is not None else None
        batch_size = len(images)
        for detail in input_details:
            expected_batch = int(detail["shape"][0])
            if expected_batch != batch_size:
                interpreter.resize_tensor_input(detail["index"], [batch_size, *detail["shape"][1:]])
        interpreter.allocate_tensors()
        image_detail = next(detail for detail in interpreter.get_input_details() if len(detail["shape"]) == 4)
        reagent_detail = next(detail for detail in interpreter.get_input_details() if len(detail["shape"]) == 1)
        lab_detail = next(
            (
                detail for detail in interpreter.get_input_details()
                if len(detail["shape"]) == 2 and detail["shape"][-1] == 3
            ),
            None,
        )
        output_detail = interpreter.get_output_details()[0]
        interpreter.set_tensor(image_detail["index"], images.astype(image_detail["dtype"]))
        interpreter.set_tensor(reagent_detail["index"], reagents.astype(reagent_detail["dtype"]))
        if lab_detail is not None:
            if labs is None:
                raise ValueError("TFLite model requires mean_lab inputs but the dataset did not provide them")
            interpreter.set_tensor(lab_detail["index"], labs.astype(lab_detail["dtype"]))
        interpreter.invoke()
        output = interpreter.get_tensor(output_detail["index"]).copy()
        if not np.isfinite(output).all():
            raise ValueError("TFLite model produced non-finite validation logits")
        results.append(output)
    return np.concatenate(results, axis=0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()
    dataset_dir = args.dataset_dir.resolve()
    model_dir = args.model_dir.resolve()
    taxonomy = load_taxonomy(dataset_dir)
    labels_path = model_dir / "labels.json"
    exported_labels = json.loads(labels_path.read_text(encoding="utf-8"))
    if exported_labels != taxonomy["labels"]:
        raise ValueError("labels.json does not match the current kits.json class ordering")
    model_path = model_dir / "narcotrace_drug_classifier.keras"
    model = keras.models.load_model(model_path)
    card_path = model_dir / "model_card.json"
    card = json.loads(card_path.read_text(encoding="utf-8"))
    lab_features = bool(card.get("training", {}).get("mean_lab_features", False))
    model_input_names = {tensor.name.split(":")[0] for tensor in model.inputs}
    if ("mean_lab" in model_input_names) != lab_features:
        raise ValueError("model_card.json mean_lab_features does not match the Keras model inputs")
    expected_outputs = sum(len(classes) for classes in exported_labels.values())
    if model.output_shape[-1] != expected_outputs:
        raise ValueError("Keras model output size does not match labels.json")

    val_rows = split_rows(taxonomy, "val", 1.0, 7)
    val_data = dataset(
        val_rows, dataset_dir, taxonomy,
        batch_size=args.batch_size, training=False, seed=7,
        lab_features=lab_features,
    )
    val_truth = np.asarray([
        taxonomy["class_indices"][(row.reagent, row.label)]
        for row in val_rows.itertuples(index=False)
    ])
    baseline = model.predict(val_data, verbose=0).argmax(axis=1)
    baseline_accuracy = float(np.mean(baseline == val_truth))

    float16_bytes = convert(model, float16=True)
    float16_accuracy = float(np.mean(predictions(float16_bytes, val_data).argmax(axis=1) == val_truth))
    float16_drop = baseline_accuracy - float16_accuracy
    quantization = {
        "validation_split": "synthetic val",
        "float32_substance_top1_accuracy": baseline_accuracy,
        "float16_substance_top1_accuracy": float16_accuracy,
        "float16_drop": float16_drop,
    }

    int8_path = model_dir / "narcotrace_drug_classifier_int8dyn.tflite"
    int8_exported = False
    artifacts = card["artifacts"]
    if float16_drop < 0.01:
        float16_path = model_dir / "narcotrace_drug_classifier_fp16.tflite"
        float16_path.write_bytes(float16_bytes)
        artifacts["tflite_float16"] = float16_path.name
        artifacts.pop("tflite_float32", None)
        int8_bytes = convert(model, float16=False)
        int8_accuracy = float(np.mean(predictions(int8_bytes, val_data).argmax(axis=1) == val_truth))
        quantization["int8_dynamic_substance_top1_accuracy"] = int8_accuracy
        quantization["int8_dynamic_drop"] = baseline_accuracy - int8_accuracy
        if baseline_accuracy - int8_accuracy < 0.01:
            int8_path.write_bytes(int8_bytes)
            int8_exported = True
        else:
            quantization["int8_dynamic_exported"] = False
            print(f"Dynamic int8 omitted: validation accuracy drop {baseline_accuracy - int8_accuracy:.4f} >= 0.0100.")
    else:
        quantization["int8_dynamic_exported"] = False
        print(f"Dynamic int8 omitted: float16 validation accuracy drop {float16_drop:.4f} >= 0.0100.")
        float32_bytes = convert(model, float16=False, optimize=False)
        float32_accuracy = float(np.mean(predictions(float32_bytes, val_data).argmax(axis=1) == val_truth))
        quantization["float32_fallback_substance_top1_accuracy"] = float32_accuracy
        quantization["float32_fallback_drop"] = baseline_accuracy - float32_accuracy
        float32_path = model_dir / "narcotrace_drug_classifier.tflite"
        float32_path.write_bytes(float32_bytes)
        artifacts["tflite_float32"] = float32_path.name
        artifacts.pop("tflite_float16", None)
        artifacts.pop("tflite_int8", None)

    if int8_exported:
        artifacts["tflite_int8"] = int8_path.name
    else:
        artifacts.pop("tflite_int8", None)
        quantization["int8_dynamic_exported"] = False
    card["quantization_validation"] = quantization
    card_path.write_text(json.dumps(card, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if "tflite_float16" in artifacts:
        print(f"Float16 TFLite: {model_dir / artifacts['tflite_float16']}")
    if "tflite_float32" in artifacts:
        print(f"Float32 TFLite: {model_dir / artifacts['tflite_float32']}")
    if int8_exported:
        print(f"Dynamic int8 TFLite: {int8_path}")


if __name__ == "__main__":
    main()
