import pytest

from app.ml.kits import KITS, decide


def verdict(reagent, label, confidence=0.95, card=True, exposure="ok"):
    return decide(reagent, label, confidence, card, exposure)["verdict"]


def test_known_drug_classes_are_presumptive_positive():
    assert verdict("cobalt_thiocyanate", "cocaine") == "positive"
    assert verdict("marquis", "d_methamphetamine") == "positive"
    assert verdict("duquenois_levine_modified", "thc_cannabis") == "positive"


def test_confounding_class_is_inconclusive():
    result = decide("duquenois_levine_modified", "nutmeg_extract", 0.95, True, "ok")

    assert result["verdict"] == "inconclusive"
    assert result["reasons"] == [{"code": "PREDICTED_CONFOUNDER"}]


def test_no_reaction_is_never_negative():
    assert verdict("cobalt_thiocyanate", "no_reaction") == "inconclusive"
    assert verdict("cobalt_thiocyanate", "no_reaction", card=False) == "inconclusive"
    assert verdict("cobalt_thiocyanate", "no_reaction", confidence=0.5) == "inconclusive"


def test_bad_capture_and_unreadable_classes_are_inconclusive():
    for exposure in ("dark", "clipped"):
        assert verdict("cobalt_thiocyanate", "cocaine", exposure=exposure) == "inconclusive"
    for label in ("partial", "unreadable"):
        assert verdict("cobalt_thiocyanate", label) == "inconclusive"
    assert verdict("cobalt_thiocyanate", "cocaine", card=False) == "inconclusive"


def test_policy_never_returns_negative_for_any_known_class():
    for reagent, kit in KITS.items():
        for label in kit["classes"]:
            assert verdict(reagent, label) in {"positive", "inconclusive"}


def test_unknown_reagent_class_pair_is_rejected():
    with pytest.raises(ValueError, match="Unknown reagent/class pair"):
        decide("cobalt_thiocyanate", "purple", 0.95, True, "ok")


def test_every_chart_stays_unverified_until_human_review():
    assert all(not kit["chart_verified"] for kit in KITS.values())


def test_decision_reasons_are_machine_codes_with_parameters():
    result = decide("cobalt_thiocyanate", "cocaine", 0.5, True, "ok")

    assert result["reasons"] == [{"code": "LOW_CONFIDENCE", "min": 0.7}]
