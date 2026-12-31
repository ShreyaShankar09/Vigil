"""Ingestion pipeline for authentic laboratory narcotics photographs.

Validates reference card presence, checks image integrity, extracts metadata,
enforces session-level train/val/test holdout separation, and writes a row-aligned manifest.
Real lab photos are marked is_synthetic=False and source="real_lab".
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import shutil
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np

# Ensure backend directory is in sys.path
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.images import MAX_IMAGE_BYTES, sniff_image_media_type, validate_image
from app.ml.calibration import find_card
from app.ml.kits import KITS

VALID_CLASSES = {
    "blue",
    "purple",
    "purple_black",
    "orange_brown",
    "orange_red",
    "no_reaction",
    "partial",
    "unreadable",
}


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_photo_file(path: Path) -> tuple[bytes, bool, int, int]:
    """Validate photo format, dimensions, and detect reference card."""
    data = path.read_bytes()
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError(f"Image {path.name} exceeds maximum allowed size ({len(data)} > {MAX_IMAGE_BYTES})")
    
    media_type = sniff_image_media_type(data)
    if media_type is None:
        raise ValueError(f"Image {path.name} has unsupported or invalid media type")

    validate_image(data)
    image_bgr = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image_bgr is None:
        raise ValueError(f"Failed to decode image {path.name}")

    h, w = image_bgr.shape[:2]
    image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    
    # Check for printed reference card
    card = find_card(image_rgb)
    has_card = card is not None
    return data, has_card, w, h


def assign_session_splits(
    sessions: list[str],
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    seed: int = 42,
) -> dict[str, str]:
    """Assign sessions to train/val/test splits without sample leakage."""
    unique_sessions = sorted(set(sessions))
    rng = random.Random(seed)
    shuffled = list(unique_sessions)
    rng.shuffle(shuffled)

    n = len(shuffled)
    train_count = max(1, int(round(n * train_ratio)))
    val_count = max(1, int(round(n * val_ratio))) if n > 2 else (1 if n == 2 else 0)

    splits: dict[str, str] = {}
    for i, s in enumerate(shuffled):
        if i < train_count:
            splits[s] = "train"
        elif i < train_count + val_count:
            splits[s] = "val"
        else:
            splits[s] = "test"

    # Edge case: if test count ended up 0 and n >= 3, move last val to test
    if "test" not in splits.values() and n >= 3:
        splits[shuffled[-1]] = "test"

    return splits


def ingest_real_photos(
    input_dir: Path,
    output_dir: Path,
    lab_manifest_path: Path | None = None,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Ingest, validate, split, and copy real photos to output directory."""
    input_dir = Path(input_dir).resolve()
    output_dir = Path(output_dir).resolve()

    if not input_dir.is_dir():
        raise FileNotFoundError(f"Input directory does not exist: {input_dir}")

    # Load optional lab manifest if provided
    lab_metadata: dict[str, dict[str, str]] = {}
    if lab_manifest_path and Path(lab_manifest_path).is_file():
        with open(lab_manifest_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                key = Path(row.get("filename", "")).name
                lab_metadata[key] = row

    # Discover images: look for .jpg, .jpeg, .png
    candidates = sorted([
        p for p in input_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
    ])

    if not candidates:
        raise ValueError(f"No valid image files found in {input_dir}")

    records: list[dict[str, Any]] = []

    for path in candidates:
        rel_parts = path.relative_to(input_dir).parts
        meta = lab_metadata.get(path.name, {})

        # Extract label and kit from metadata or directory structure
        label = meta.get("label")
        kit = meta.get("kit_id") or meta.get("kit")
        session = meta.get("session_id") or meta.get("session")
        confirmed_substance = meta.get("confirmed_substance") or meta.get("substance", "Unknown")

        if not label:
            if len(rel_parts) >= 2:
                label = rel_parts[-2]
            else:
                label = "unreadable"

        if label not in VALID_CLASSES:
            raise ValueError(f"Invalid label '{label}' for {path.name}; must be one of {VALID_CLASSES}")

        if not kit:
            kit = rel_parts[-3] if len(rel_parts) >= 3 else "KIT-GENERIC"

        if not session:
            # Default session naming: S001_00.jpg -> S001
            stem_parts = path.stem.split("_")
            session = stem_parts[0] if len(stem_parts) > 1 else path.stem

        data, has_card, w, h = validate_photo_file(path)
        sha256 = compute_sha256(data)

        records.append({
            "source_path": path,
            "filename": path.name,
            "data": data,
            "label": label,
            "kit_id": kit,
            "session": session,
            "confirmed_substance": confirmed_substance,
            "has_card": 1 if has_card else 0,
            "width": w,
            "height": h,
            "sha256": sha256,
        })

    # Compute session-separated splits
    sessions = [r["session"] for r in records]
    session_splits = assign_session_splits(sessions, train_ratio, val_ratio, seed)

    # Prepare output structure and copy files
    manifest_rows: list[dict[str, Any]] = []

    for r in records:
        split = session_splits[r["session"]]
        target_dir = output_dir / split / r["label"]
        target_dir.mkdir(parents=True, exist_ok=True)
        dest_filename = f"{r['session']}_{r['sha256'][:8]}.jpg"
        dest_path = target_dir / dest_filename
        dest_path.write_bytes(r["data"])

        rel_dest = f"{split}/{r['label']}/{dest_filename}"
        manifest_rows.append({
            "file": rel_dest,
            "label": r["label"],
            "split": split,
            "session": r["session"],
            "source": "real_lab",
            "kit_id": r["kit_id"],
            "confirmed_substance": r["confirmed_substance"],
            "lab_confirmed": 1,
            "has_reference_card": r["has_card"],
            "image_sha256": r["sha256"],
            "is_synthetic": 0,
        })

    # Write manifest.csv
    manifest_csv = output_dir / "manifest.csv"
    with open(manifest_csv, "w", newline="", encoding="utf-8") as f:
        fieldnames = [
            "file",
            "label",
            "split",
            "session",
            "source",
            "kit_id",
            "confirmed_substance",
            "lab_confirmed",
            "has_reference_card",
            "image_sha256",
            "is_synthetic",
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(manifest_rows)

    print(
        f"Successfully ingested {len(manifest_rows)} photos from {len(set(sessions))} sessions "
        f"into {output_dir} (Manifest: {manifest_csv})"
    )
    return manifest_rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest authentic lab photos with session holdout separation")
    parser.add_argument("input_dir", type=Path, help="Directory containing raw photos")
    parser.add_argument("output_dir", type=Path, help="Destination dataset directory")
    parser.add_argument("--lab-manifest", type=Path, default=None, help="Optional CSV manifest with lab confirmations")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for deterministic splitting")
    parser.add_argument("--train-ratio", type=float, default=0.70, help="Train ratio (default 0.70)")
    parser.add_argument("--val-ratio", type=float, default=0.15, help="Val ratio (default 0.15)")
    args = parser.parse_args()

    ingest_real_photos(
        args.input_dir,
        args.output_dir,
        lab_manifest_path=args.lab_manifest,
        train_ratio=args.train_ratio,
        val_ratio=args.val_ratio,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
