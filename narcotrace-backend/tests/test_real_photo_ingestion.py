import csv
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from dataset_tools.ingest_real_photos import (
    assign_session_splits,
    ingest_real_photos,
    validate_photo_file,
)


def _create_sample_jpeg(path: Path, color=(0, 0, 255), size=(224, 224)):
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", size, color)
    img.save(path, format="JPEG")


def test_assign_session_splits_no_leakage():
    sessions = [f"SESSION_{i:03d}" for i in range(20)]
    splits = assign_session_splits(sessions, train_ratio=0.70, val_ratio=0.15, seed=42)

    assert len(splits) == 20
    train_sessions = {s for s, sp in splits.items() if sp == "train"}
    val_sessions = {s for s, sp in splits.items() if sp == "val"}
    test_sessions = {s for s, sp in splits.items() if sp == "test"}

    # Strict zero-leakage check
    assert train_sessions.isdisjoint(val_sessions)
    assert train_sessions.isdisjoint(test_sessions)
    assert val_sessions.isdisjoint(test_sessions)
    assert train_sessions | val_sessions | test_sessions == set(sessions)


def test_validate_photo_file(tmp_path):
    img_path = tmp_path / "test.jpg"
    _create_sample_jpeg(img_path)

    data, has_card, w, h = validate_photo_file(img_path)
    assert len(data) > 0
    assert w == 224
    assert h == 224
    # Plain blue image should not match reference card swatches
    assert has_card is False


def test_ingest_real_photos_flow(tmp_path):
    raw_dir = tmp_path / "raw"
    out_dir = tmp_path / "processed"

    # Create 4 test sessions across 2 classes
    _create_sample_jpeg(raw_dir / "KIT-COC-04" / "blue" / "S001_01.jpg", (0, 0, 255))
    _create_sample_jpeg(raw_dir / "KIT-COC-04" / "blue" / "S001_02.jpg", (0, 0, 240))
    _create_sample_jpeg(raw_dir / "KIT-COC-04" / "blue" / "S002_01.jpg", (0, 0, 230))
    _create_sample_jpeg(raw_dir / "KIT-OPI-01" / "purple" / "S003_01.jpg", (128, 0, 128))
    _create_sample_jpeg(raw_dir / "KIT-OPI-01" / "purple" / "S004_01.jpg", (140, 0, 140))

    manifest_rows = ingest_real_photos(raw_dir, out_dir, seed=42)

    assert len(manifest_rows) == 5
    manifest_path = out_dir / "manifest.csv"
    assert manifest_path.is_file()

    with open(manifest_path, "r", encoding="utf-8") as f:
        reader = list(csv.DictReader(f))
        assert len(reader) == 5
        for row in reader:
            assert row["source"] == "real_lab"
            assert row["is_synthetic"] == "0"
            assert row["lab_confirmed"] == "1"
            assert row["label"] in {"blue", "purple"}
            assert (out_dir / row["file"]).is_file()


def test_ingest_real_photos_invalid_label_fails(tmp_path):
    raw_dir = tmp_path / "raw"
    out_dir = tmp_path / "processed"
    _create_sample_jpeg(raw_dir / "KIT-TEST" / "invalid_color_label" / "S001_01.jpg")

    with pytest.raises(ValueError, match="Invalid label"):
        ingest_real_photos(raw_dir, out_dir)
