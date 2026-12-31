"""Reagent taxonomy, presumptive groups, and conservative result policy."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).parent
CONTROL_LABELS = {"no_reaction", "partial", "unreadable"}
CONF_MIN = 0.70
REQUIRE_CARD = True
COMMON_NOTE = "Presumptive result only - confirmatory laboratory analysis is required."


def _read_json(filename: str) -> Any:
    path = DATA_DIR / filename
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Unable to load reagent metadata from {path}") from exc


def load_kits() -> dict[str, dict[str, Any]]:
    raw = _read_json("kits.json")
    references = _read_json("reference_colors.json")
    if not isinstance(raw, dict) or not raw:
        raise ValueError("kits.json must be a non-empty reagent map")
    if not isinstance(references, list):
        raise ValueError("reference_colors.json must contain a list")
    reference_map: dict[tuple[str, str], dict[str, Any]] = {}
    for entry in references:
        if not isinstance(entry, dict):
            raise ValueError("Reference colour entries must be objects")
        key = (entry.get("reagent", ""), entry.get("analyte", ""))
        if not all(key) or key in reference_map:
            raise ValueError(f"Invalid or duplicate reference colour entry: {key}")
        reference_map[key] = entry

    kits: dict[str, dict[str, Any]] = {}
    for reagent, values in raw.items():
        if not isinstance(values, dict):
            raise ValueError(f"Invalid reagent entry for {reagent}")
        reagent_id = values.get("reagent_id")
        classes = values.get("classes")
        chart_verified = values.get("chart_verified", False)
        verified_by = values.get("verified_by")
        verified_on = values.get("verified_on")
        if not isinstance(reagent_id, str) or not reagent_id:
            raise ValueError(f"Missing reagent identifier for {reagent}")
        if not isinstance(classes, list) or not classes or len(set(classes)) != len(classes):
            raise ValueError(f"Invalid class list for reagent {reagent}")
        if not isinstance(chart_verified, bool):
            raise ValueError(f"Invalid chart verification status for {reagent}")
        if verified_by is not None and not isinstance(verified_by, str):
            raise ValueError(f"Invalid chart verifier for {reagent}")
        if verified_on is not None and not isinstance(verified_on, str):
            raise ValueError(f"Invalid chart verification date for {reagent}")
        class_details: dict[str, dict[str, Any]] = {}
        for label in classes:
            if label in CONTROL_LABELS:
                class_details[label] = {
                    "presumptive_group": None,
                    "kind": "control_class",
                    "colour_name": label.replace("_", " "),
                }
                continue
            reference = reference_map.get((reagent, label))
            if reference is None:
                raise ValueError(f"No reference colour for class {reagent}/{label}")
            group = reference.get("group")
            kind = reference.get("kind")
            if not isinstance(group, str) or not group or kind not in {
                "drug_or_pharmaceutical", "confounder",
            }:
                raise ValueError(f"Invalid group or kind for {reagent}/{label}")
            class_details[label] = {
                "presumptive_group": group,
                "kind": kind,
                "colour_name": reference.get("colour_name", ""),
            }
        kits[reagent] = {
            "reagent_id": reagent_id,
            "reagent": reagent,
            "classes": classes,
            "expected": classes,
            "chart_verified": chart_verified,
            "verified_by": verified_by,
            "verified_on": verified_on,
            "read_window_s": None,
            "class_details": class_details,
        }
    return kits


KITS = load_kits()
REAGENT_IDS = {kit["reagent_id"]: reagent for reagent, kit in KITS.items()}
CLASS_DETAILS = {
    (reagent, label): details
    for reagent, kit in KITS.items()
    for label, details in kit["class_details"].items()
}
GROUP_CANDIDATES: dict[tuple[str, str], list[str]] = {}
for reagent, kit in KITS.items():
    for label, details in kit["class_details"].items():
        group = details["presumptive_group"]
        if group is not None:
            GROUP_CANDIDATES.setdefault((reagent, group), []).append(label)

NOTICE_MESSAGES = {
    "CARD_NOT_FOUND": "Reference card was not detected.",
    "EXPOSURE_DARK": "Image exposure is too dark.",
    "EXPOSURE_CLIPPED": "Image exposure is clipped.",
    "TEST_REGION_UNREADABLE": "The reaction image is unreadable.",
    "PARTIAL_REACTION": "The reaction is partial.",
    "LOW_CONFIDENCE": "Model confidence is below the required threshold.",
    "PREDICTED_CONFOUNDER": "The predicted reaction is consistent with a non-target confounder.",
}


def notice_message(notice: dict[str, Any]) -> str:
    return NOTICE_MESSAGES.get(notice["code"], "Analysis notice.")


def decide(
    reagent: str,
    label: str,
    confidence: float,
    card_found: bool,
    exposure: str,
) -> dict[str, Any]:
    if reagent not in KITS or label not in KITS[reagent]["classes"]:
        raise ValueError(f"Unknown reagent/class pair: {reagent}/{label}")
    details = CLASS_DETAILS[(reagent, label)]
    reasons: list[dict[str, Any]] = []
    if REQUIRE_CARD and not card_found:
        reasons.append({"code": "CARD_NOT_FOUND"})
    if exposure == "dark":
        reasons.append({"code": "EXPOSURE_DARK"})
    if exposure == "clipped":
        reasons.append({"code": "EXPOSURE_CLIPPED"})
    if label == "unreadable":
        reasons.append({"code": "TEST_REGION_UNREADABLE"})
    if label == "partial":
        reasons.append({"code": "PARTIAL_REACTION"})
    if confidence < CONF_MIN:
        reasons.append({"code": "LOW_CONFIDENCE", "min": CONF_MIN})
    if details["kind"] == "confounder":
        reasons.append({"code": "PREDICTED_CONFOUNDER"})

    if reasons:
        verdict = "inconclusive"
    elif label == "no_reaction":
        verdict = "inconclusive"
        reasons.append({"code": "TEST_REGION_UNREADABLE"})
    else:
        verdict = "positive"
    return {
        "verdict": verdict,
        "reasons": reasons,
        "presumptive_group": details["presumptive_group"],
        "candidates": (
            GROUP_CANDIDATES.get((reagent, details["presumptive_group"]), [])
            if details["presumptive_group"] is not None
            else []
        ),
        "kind": details["kind"],
        "reaction_color": details["colour_name"],
    }
