"""Unit tests for laboratory calculations, IS 383:2016 rule engine, and recommendations."""

from __future__ import annotations

import pytest

from src.lab.calculations import (
    build_psd_dataframe,
    calculate_fineness_modulus,
    detect_matching_zones,
    validate_lab_input,
)
from src.lab.is383_engine import evaluate_compliance, load_is383_rules, summarize_compliance
from src.lab.recommendations import generate_recommendations
from src.schemas.contracts import LabTestInput, PredictionResult
from src.utils.validators import ValidationError

ZONE_II_MSAND_SIEVES = {
    "10 mm": 100.0,
    "4.75 mm": 95.0,
    "2.36 mm": 84.0,
    "1.18 mm": 68.0,
    "600 um": 46.0,
    "300 um": 22.0,
    "150 um": 14.0,  # >10% (passes M-Sand Note 1 <=20%, fails Natural Sand <=10%)
}


def test_fineness_modulus_exact_calculation() -> None:
    fm = calculate_fineness_modulus(ZONE_II_MSAND_SIEVES)
    # Retained on 6 fine sieves: 5 + 16 + 32 + 54 + 78 + 86 = 271 -> 2.71
    assert fm == 2.71
    assert calculate_fineness_modulus({"4.75 mm": 95.0}) is None


def test_psd_dataframe_and_zone_detection() -> None:
    rules = load_is383_rules()
    df = build_psd_dataframe(ZONE_II_MSAND_SIEVES)
    assert len(df) == 7
    assert df.iloc[0]["sieve"] == "10 mm"
    assert df.iloc[-1]["sieve"] == "150 um"

    msand_zones = detect_matching_zones(ZONE_II_MSAND_SIEVES, rules, "Crushed Stone Sand (M-Sand)")
    natural_zones = detect_matching_zones(ZONE_II_MSAND_SIEVES, rules, "Natural Sand (Uncrushed)")
    assert "Zone II" in msand_zones
    assert "Zone II" not in natural_zones  # 14% at 150 um exceeds natural limit 10%


def test_is383_note1_relaxation_and_fines_table2() -> None:
    rules = load_is383_rules()
    msand_lab = LabTestInput(
        aggregate_type="Crushed Stone Sand (M-Sand)",
        grading_zone="Zone II",
        sieve_percent_passing=ZONE_II_MSAND_SIEVES,
        silt_fines_pct=11.0,  # Pass M-Sand <=15%, Fail Natural <=3%
        water_absorption_pct=2.4,
        specific_gravity=2.66,
        moisture_content_pct=3.0,
    )
    checks_msand, warnings = evaluate_compliance(msand_lab, rules)
    assert warnings == []
    by_name = {c.parameter_name: c for c in checks_msand}
    assert by_name["Sieve 150 um"].status == "Pass"
    assert "Note 1" in by_name["Sieve 150 um"].clause_ref
    assert by_name["Silt / Fines (<75 um)"].status == "Pass"
    # Water absorption is test & report (not mandatory pass/fail)
    assert by_name["Water Absorption"].is_mandatory_standard_limit is False
    assert by_name["Water Absorption"].status == "Not Assessed"

    summary = summarize_compliance(checks_msand)
    assert summary["mandatory_fail"] == 0
    assert summary["mandatory_pass"] == 8  # 7 sieves + fines <75 um

    # Same numbers checked as Natural Sand must fail both 150 um sieve and fines <75 um
    nat_lab = LabTestInput(
        aggregate_type="Natural Sand (Uncrushed)",
        grading_zone="Zone II",
        sieve_percent_passing=ZONE_II_MSAND_SIEVES,
        silt_fines_pct=11.0,
    )
    checks_nat, _ = evaluate_compliance(nat_lab, rules)
    nat_by_name = {c.parameter_name: c for c in checks_nat}
    assert nat_by_name["Sieve 150 um"].status == "Fail"
    assert nat_by_name["Silt / Fines (<75 um)"].status == "Fail"


def test_missing_lab_input_returns_not_assessed() -> None:
    checks, warnings = evaluate_compliance(None)
    assert warnings == []
    assert len(checks) == 1
    assert checks[0].status == "Not Assessed"
    assert "cannot assess or certify" in checks[0].explanation.lower()


def test_non_monotonic_sieve_warns_and_invalid_range_raises() -> None:
    bad_curve = LabTestInput(sieve_percent_passing={"4.75 mm": 80.0, "2.36 mm": 90.0})
    _, warnings = validate_lab_input(bad_curve)
    assert len(warnings) == 1
    assert "higher than coarser" in warnings[0]

    out_of_range = LabTestInput(silt_fines_pct=140.0)
    with pytest.raises(ValidationError, match="out of valid range"):
        validate_lab_input(out_of_range)


def test_recommendations_cover_visual_and_lab_failures() -> None:
    lab = LabTestInput(
        aggregate_type="Natural Sand (Uncrushed)",
        grading_zone="Zone II",
        sieve_percent_passing={"600 um": 70.0},  # Fails Zone II (35-59%)
        silt_fines_pct=9.0,  # Fails Natural <=3%
        water_absorption_pct=3.8,
    )
    checks, _ = evaluate_compliance(lab)
    pred = PredictionResult(
        predicted_class="Poor",
        confidence=0.52,
        probabilities={"Good": 0.15, "Medium": 0.33, "Poor": 0.52},
        model_version="v1.0",
    )
    recs = generate_recommendations(prediction=pred, lab_input=lab, compliance_checks=checks)
    joined = " ".join(recs).lower()
    assert "poor" in joined
    assert "confidence" in joined
    assert "silt/fines" in joined
    assert "sieve 600 um" in joined
    assert "water absorption" in joined
    assert "accredited laboratory" in joined
