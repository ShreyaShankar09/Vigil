"""TFLite inference for the reagent-conditioned presumptive drug classifier."""
from __future__ import annotations

import json
import pathlib
import threading
from typing import Any

import cv2
import numpy as np

from . import kits
from .calibration import jpeg_b64
from .preprocess import mean_lab, prepare

HERE = pathlib.Path(__file__).parent / "models"


def _read_artifact(filename: str) -> Any:
    path = HERE / filename
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Unable to load model metadata from {path}") from exc


CARD = _read_artifact("model_card.json")
LABELS: dict[str, list[str]] = _read_artifact("labels.json")
MODEL_VERSION = CARD["model_version"]
if set(LABELS) != set(kits.KITS):
    raise ValueError("Model labels and reagent taxonomy do not match")
if list(LABELS) != list(kits.KITS):
    raise ValueError("Model reagent ordering does not match the reagent taxonomy")
if any(LABELS[reagent] != kit["classes"] for reagent, kit in kits.KITS.items()):
    raise ValueError("Model labels do not match the reagent class ordering")
FLAT_LABELS = [(reagent, label) for reagent, labels in LABELS.items() for label in labels]
if len(FLAT_LABELS) != CARD["output_size"]:
    raise ValueError("Model output size does not match labels.json")

try:
    from ai_edge_litert.interpreter import Interpreter
except ImportError:  # pragma: no cover - TensorFlow is the supported fallback runtime.
    from tensorflow.lite.python.interpreter import Interpreter

_tflite_artifact = CARD["artifacts"].get("tflite_float16") or CARD["artifacts"].get("tflite_float32")
if not _tflite_artifact:
    raise ValueError("model_card.json does not identify a usable TFLite artifact")
_model_path = HERE / _tflite_artifact
_interpreter = Interpreter(model_path=str(_model_path))
_interpreter.allocate_tensors()
_inputs = _interpreter.get_input_details()
_image_input = next((item for item in _inputs if len(item["shape"]) == 4), None)
_reagent_input = next((item for item in _inputs if len(item["shape"]) == 1), None)
_lab_input = next(
    (item for item in _inputs if len(item["shape"]) == 2 and int(item["shape"][-1]) == 3),
    None,
)
_outputs = _interpreter.get_output_details()
_expects_lab = bool(CARD.get("training", {}).get("mean_lab_features", False))
if (
    _image_input is None
    or _reagent_input is None
    or (_lab_input is not None) != _expects_lab
    or len(_outputs) != 1
):
    raise ValueError("TFLite model inputs do not match model_card.json and the image/reagent contract")
if int(_outputs[0]["shape"][-1]) != len(FLAT_LABELS):
    raise ValueError("TFLite output size does not match labels.json")
_lock = threading.Lock()


def _probabilities(
    image: np.ndarray,
    reagent_index: int,
    lab: np.ndarray | None = None,
) -> np.ndarray:
    with _lock:
        _interpreter.set_tensor(
            _image_input["index"],
            image[None].astype(_image_input["dtype"], copy=False),
        )
        _interpreter.set_tensor(
            _reagent_input["index"],
            np.asarray([reagent_index], dtype=_reagent_input["dtype"]),
        )
        if _lab_input is not None:
            if lab is None:
                raise ValueError("The selected TFLite model requires mean Lab input")
            _interpreter.set_tensor(
                _lab_input["index"],
                lab[None].astype(_lab_input["dtype"], copy=False),
            )
        _interpreter.invoke()
        logits = _interpreter.get_tensor(_outputs[0]["index"])[0].astype(np.float32)
    selected = [
        index for index, (class_reagent, _) in enumerate(FLAT_LABELS)
        if class_reagent == list(LABELS)[reagent_index]
    ]
    selected_logits = logits[selected]
    shifted = selected_logits - selected_logits.max()
    probabilities = np.exp(shifted)
    probabilities /= probabilities.sum()
    return probabilities


def model_info() -> dict[str, Any]:
    return {
        "name": CARD["name"],
        "version": MODEL_VERSION,
        "model_version": MODEL_VERSION,
        "status": CARD["status"],
        "classes": LABELS,
        "output_size": CARD["output_size"],
        "metrics": CARD.get("metrics"),
        "limitations": CARD["limitations"],
    }


def analyze(image_bytes: bytes, kit_id: str) -> dict[str, Any]:
    if kit_id not in kits.KITS:
        raise ValueError(f"Unknown reagent: {kit_id}")
    image_bgr = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
    if image_bgr is None:
        raise ValueError("Could not decode image")
    image_rgb, calibration = prepare(image_bgr)
    reagent_index = list(LABELS).index(kit_id)
    lab = mean_lab(image_rgb) if _lab_input is not None else None
    probabilities = _probabilities(image_rgb, reagent_index, lab)
    class_names = LABELS[kit_id]
    class_index = int(probabilities.argmax())
    predicted_class = class_names[class_index]
    confidence = float(probabilities[class_index])
    decision = kits.decide(
        kit_id,
        predicted_class,
        confidence,
        calibration.card_found,
        calibration.exposure,
    )
    kit = kits.KITS[kit_id]
    notices: list[dict[str, Any]] = list(decision["reasons"])
    if calibration.card_found and calibration.exposure == "dim":
        notices.append({"code": "EXPOSURE_DIM"})
    if calibration.card_found and calibration.exposure == "bright":
        notices.append({"code": "EXPOSURE_BRIGHT"})
    if calibration.delta_e_after is not None and calibration.delta_e_after > 12:
        notices.append({"code": "CALIBRATION_RESIDUAL_HIGH", "max_delta_e": 12})
    return {
        "verdict": decision["verdict"],
        "substance": predicted_class if decision["verdict"] == "positive" else "Undetermined",
        "reaction_color": decision["reaction_color"],
        "reasons": decision["reasons"],
        "warnings": notices[len(decision["reasons"]):],
        "colour_class": predicted_class,
        "predicted_class": predicted_class,
        "presumptive_group": decision["presumptive_group"],
        "candidates": decision["candidates"],
        "reagent_id": kit["reagent_id"],
        "confidence": round(confidence * 100, 1),
        "probs": {
            name: round(float(value), 6)
            for name, value in zip(class_names, probabilities)
        },
        "kit": {
            "id": kit_id,
            "reagent": kit["reagent"],
            "reagent_id": kit["reagent_id"],
            "classes": kit["classes"],
            "chart_verified": kit["chart_verified"],
            "read_window_s": None,
            "note": kits.COMMON_NOTE,
        },
        "calibration": {
            "card_found": calibration.card_found,
            "exposure": calibration.exposure,
            "cast": calibration.cast,
            "cct_k": round(calibration.cct_k) if calibration.cct_k else None,
            "delta_e_before": (
                None if calibration.delta_e_before is None else round(calibration.delta_e_before, 1)
            ),
            "delta_e_after": (
                None if calibration.delta_e_after is None else round(calibration.delta_e_after, 1)
            ),
            "bbox": calibration.bbox,
        },
        "images": {
            "raw": jpeg_b64(calibration.squared_bgr),
            "calibrated": jpeg_b64(calibration.corrected_bgr),
        },
        "model": {
            "name": CARD["name"],
            "version": MODEL_VERSION,
            "model_version": MODEL_VERSION,
            "status": CARD["status"],
        },
    }
