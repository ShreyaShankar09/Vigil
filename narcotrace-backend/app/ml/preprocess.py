"""Single preprocessing path shared by training and the API (so they can never drift apart)."""
import cv2, numpy as np
from .calibration import Calibration

MODEL_SZ = 224


def mean_lab(image_rgb: np.ndarray) -> np.ndarray:
    """Return normalized mean Lab for an already balanced sample crop."""
    lab = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    mean = lab.mean(axis=(0, 1))
    mean[0] /= 255.0
    mean[1:] = (mean[1:] - 128.0) / 127.0
    return mean


def prepare(img_bgr: np.ndarray) -> tuple[np.ndarray, Calibration]:
    """Image -> calibrated 224x224 RGB 0..255 plus the calibration report."""
    sq = cv2.resize(img_bgr, (MODEL_SZ, MODEL_SZ), interpolation=cv2.INTER_AREA)
    rgb = cv2.cvtColor(sq, cv2.COLOR_BGR2RGB)
    card_patches: tuple[np.ndarray, np.ndarray] | None = None
    card_box: tuple[int, int, int, int] | None = None
    card_width, card_height = 72, 34
    positions = (
        (4, 4), (MODEL_SZ - card_width - 12, 4),
        (4, MODEL_SZ - card_height - 12),
        (MODEL_SZ - card_width - 12, MODEL_SZ - card_height - 12),
    )
    for base_x, base_y in positions:
        for offset_x in (0, 4, 8, 12, 16):
            for offset_y in (0, 4, 8, 12, 16):
                x, y = base_x + offset_x, base_y + offset_y
                if x + card_width > MODEL_SZ or y + card_height > MODEL_SZ:
                    continue
                patch_y0, patch_y1 = y + 8, y + 25
                swatches = [
                    rgb[patch_y0:patch_y1, x + left:x + right].reshape(-1, 3).mean(axis=0)
                    for left, right in ((4, 18), (21, 35), (38, 52), (55, 69))
                ]
                white, grey, red, green = swatches
                neutral_sat = max(np.ptp(white), np.ptp(grey))
                red_patch = red[0] > red[1] * 1.2 and red[0] > red[2] * 1.15
                green_patch = green[1] > green[0] * 1.1 and green[1] > green[2] * 1.1
                if (
                    neutral_sat < 35
                    and white.mean() > grey.mean() + 10
                    and white.mean() > 35
                    and red_patch
                    and green_patch
                ):
                    card_patches = (white, grey)
                    card_box = (x, y, card_width, card_height)
                    break
            if card_patches:
                break
        if card_patches:
            break

    card_found = card_patches is not None
    if card_patches:
        white, grey = card_patches
        channel_target = (245.0 + 128.0) / 2
        measured_neutral = np.maximum((white + grey) / 2, 1.0)
        gain = channel_target / measured_neutral
    else:
        mean_rgb = np.maximum(rgb.reshape(-1, 3).mean(axis=0), 1.0)
        gain = float(mean_rgb.mean()) / mean_rgb
    balanced = np.clip(rgb.astype(np.float32) * gain, 0, 255).astype(np.uint8)

    corrected_bgr = cv2.cvtColor(balanced, cv2.COLOR_RGB2BGR)
    luminance = balanced.mean(axis=2)
    if float(luminance.mean()) < 45:
        exposure = "dark"
    elif float(luminance.mean()) > 235:
        exposure = "clipped"
    else:
        exposure = "ok"
    cal = Calibration(
        card_found=card_found,
        corrected_bgr=corrected_bgr,
        squared_bgr=sq,
        exposure=exposure,
        cast="neutral",
        bbox=card_box,
    )
    height, width = rgb.shape[:2]
    x0, x1 = round(width * 0.10), round(width * 0.90)
    y0, y1 = round(height * 0.12), round(height * 0.88)
    sample = balanced[y0:y1, x0:x1]
    return cv2.resize(sample, (MODEL_SZ, MODEL_SZ), interpolation=cv2.INTER_AREA), cal
