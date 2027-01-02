from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ml.preprocess import prepare
from app.ml.calibration import find_card
from app.ml.classifier import model_info


def test_model_info_does_not_request_removed_model_card_keys():
    info = model_info()
    assert info["version"] == "0.2-synthetic-baseline"
    assert "test_accuracy_synthetic" in info


def test_prepare_is_deterministic_float32_tensor_with_mean_lab():
    image_paths = list((Path(__file__).resolve().parents[2] / "narcotrace-synthetic-dataset" / "v3" / "test" / "blue").glob("*.jpg"))
    assert image_paths
    image_path = image_paths[0]
    image_bgr = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    training_tensor, training_calibration = prepare(image_bgr)
    inference_tensor, inference_calibration = prepare(image_bgr)

    assert training_tensor.shape == (96, 96, 3)
    assert training_tensor.dtype == np.float32
    np.testing.assert_array_equal(training_tensor, inference_tensor)
    assert training_calibration.mean_lab is not None
    assert len(training_calibration.mean_lab) == 3
    assert all(np.isfinite(training_calibration.mean_lab))
    assert training_calibration.mean_lab == inference_calibration.mean_lab


def test_reference_card_is_detected_in_four_rotations_and_corner_positions():
    base_card = np.full((30, 72, 3), 30, np.uint8)
    patch_colours = [
        (240, 240, 240),
        (128, 128, 128),
        (200, 40, 40),
        (40, 160, 70),
    ]
    for i, colour in enumerate(patch_colours):
        base_card[3:27, 3 + i * 17:16 + i * 17] = colour

    positions = ((10, 10), (142, 10), (10, 184), (142, 184))
    for rotation in range(4):
        card = np.rot90(base_card, rotation).copy()
        card_h, card_w = card.shape[:2]
        for x, y in positions:
            rgb = np.full((224, 224, 3), 180, np.uint8)
            if y + card_h <= 224 and x + card_w <= 224:
                rgb[y:y + card_h, x:x + card_w] = card
                assert find_card(rgb) is not None

