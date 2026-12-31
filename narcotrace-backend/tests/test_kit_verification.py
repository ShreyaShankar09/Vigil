import json
from pathlib import Path
from unittest.mock import patch

import pytest

from app.ml.kits import KITS, decide, load_charts
from app.ml import verify_chart


def test_kit_charts_loaded_correctly():
    load_charts()
    assert len(KITS) >= 5
    for kit_id, kit in KITS.items():
        assert "reagent" in kit
        assert "expected" in kit
        assert "source_citation" in kit
        assert len(kit["expected"]) > 0
        assert "UNODC" in kit["source_citation"] or "NIJ" in kit["source_citation"]


def test_verify_chart_workflow(tmp_path, monkeypatch):
    test_charts = {
        "KIT-TEST-01": {
            "reagent": "Test Reagent",
            "expected": {"blue": "Test Substance"},
            "ambiguous": {},
            "read_window_s": 60,
            "source_citation": "Standard citation",
            "chart_verified": False,
            "verified_by": None,
            "verified_on": None,
        }
    }
    chart_file = tmp_path / "kit_charts.json"
    chart_file.write_text(json.dumps(test_charts, indent=2), encoding="utf-8")

    monkeypatch.setattr(verify_chart, "_CHART_PATH", chart_file)

    # Verify using CLI main mock
    test_args = ["verify_chart.py", "KIT-TEST-01", "--by", "Forensic Chemist Jane Doe"]
    with patch("sys.argv", test_args):
        verify_chart.main()

    updated = json.loads(chart_file.read_text(encoding="utf-8"))
    assert updated["KIT-TEST-01"]["chart_verified"] is True
    assert updated["KIT-TEST-01"]["verified_by"] == "Forensic Chemist Jane Doe"
    assert updated["KIT-TEST-01"]["verified_on"] is not None


def test_verify_chart_unknown_kit(tmp_path, monkeypatch):
    chart_file = tmp_path / "kit_charts.json"
    chart_file.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(verify_chart, "_CHART_PATH", chart_file)

    test_args = ["verify_chart.py", "KIT-NONEXISTENT", "--by", "Tester"]
    with patch("sys.argv", test_args):
        with pytest.raises(SystemExit):
            verify_chart.main()
