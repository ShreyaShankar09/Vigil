import json
from datetime import date

import pytest

from app.ml import verify_chart
from app.ml.kits import KITS, load_kits


def test_reagent_taxonomy_uses_reference_colors_and_stays_unverified():
    loaded = load_kits()

    assert loaded.keys() == KITS.keys()
    assert loaded["cobalt_thiocyanate"]["classes"] == KITS["cobalt_thiocyanate"]["classes"]
    assert loaded["cobalt_thiocyanate"]["class_details"]["cocaine"]["kind"] == "drug_or_pharmaceutical"
    assert loaded["duquenois_levine_modified"]["class_details"]["nutmeg_extract"]["kind"] == "confounder"
    assert all(not kit["chart_verified"] for kit in loaded.values())


def test_verify_chart_records_human_review_for_one_reagent(tmp_path):
    chart_file = tmp_path / "kits.json"
    chart_file.write_text(
        json.dumps({
            "marquis": {
                "reagent_id": "A5",
                "classes": ["d_methamphetamine"],
                "chart_verified": False,
            },
        }),
        encoding="utf-8",
    )

    verified_on = verify_chart.verify_chart("marquis", " Forensic Chemist ", chart_file)

    updated = json.loads(chart_file.read_text(encoding="utf-8"))
    assert updated["marquis"]["chart_verified"] is True
    assert updated["marquis"]["verified_by"] == "Forensic Chemist"
    assert date.fromisoformat(updated["marquis"]["verified_on"]).isoformat() == verified_on


def test_verify_chart_rejects_unknown_reagent_without_modifying_file(tmp_path):
    chart_file = tmp_path / "kits.json"
    original = "{}"
    chart_file.write_text(original, encoding="utf-8")

    with pytest.raises(ValueError, match="Unknown reagent"):
        verify_chart.verify_chart("missing_reagent", "Tester", chart_file)

    assert chart_file.read_text(encoding="utf-8") == original
