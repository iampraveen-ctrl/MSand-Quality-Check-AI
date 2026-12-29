"""Smoke tests verifying Phase 0 setup: portable config, logging, and shared contracts."""

from __future__ import annotations

from pathlib import Path

from config import logging_config, settings
from src.schemas.contracts import (
    CVAnalysisResult,
    ComplianceCheckResult,
    FullAnalysisResult,
    ImageQualityReport,
    LabTestInput,
    PredictionResult,
)


def test_portable_paths_resolve_inside_repo() -> None:
    assert settings.BASE_DIR.exists()
    assert settings.BASE_DIR.is_dir()
    sample_abs = settings.UPLOADS_DIR / "sample_test.jpg"
    rel = settings.to_relative_path(sample_abs)
    assert rel == "dataset/uploads/sample_test.jpg"
    assert settings.resolve_project_path(rel) == sample_abs.resolve()


def test_runtime_directories_created() -> None:
    settings.ensure_runtime_directories()
    for folder in (
        settings.DATASET_DIR,
        settings.RAW_DATA_DIR,
        settings.PROCESSED_DATA_DIR,
        settings.METADATA_DIR,
        settings.UPLOADS_DIR,
        settings.MODELS_DIR,
        settings.REPORTS_DIR,
        settings.GENERATED_REPORTS_DIR,
        settings.NOTEBOOKS_DIR,
        settings.LOGS_DIR,
    ):
        assert isinstance(folder, Path)
        assert folder.exists()


def test_logger_initializes() -> None:
    logger = logging_config.get_logger("test_phase0")
    logger.info("Phase 0 logging smoke test passed.")
    assert logger.name == "msand.test_phase0"


def test_shared_contracts_serialize_cleanly() -> None:
    iq = ImageQualityReport(
        is_valid=True,
        width=800,
        height=600,
        file_size_bytes=120_000,
        format_name="JPEG",
        blur_score=145.5,
        brightness_mean=128.0,
        contrast_std=42.1,
        quality_score=86.0,
    )
    cv = CVAnalysisResult(
        estimated_particle_count=120,
        mean_grain_area_px2=210.5,
        median_grain_area_px2=185.0,
        std_grain_area_px2=65.2,
        mean_equivalent_diameter_px=16.3,
        image_quality=iq,
    )
    pred = PredictionResult(
        predicted_class="Good",
        confidence=0.81,
        probabilities={"Good": 0.81, "Medium": 0.14, "Poor": 0.05},
        model_version="v0-test",
    )
    lab = LabTestInput(
        sieve_percent_passing={"4.75 mm": 95.0, "600 um": 45.0, "150 um": 8.0},
        silt_fines_pct=6.5,
        fineness_modulus=2.65,
    )
    check = ComplianceCheckResult(
        parameter_name="Silt/Fines (<75 um)",
        measured_value="6.5%",
        requirement_text="<= 15.0% (Crushed Stone Sand)",
        status="Pass",
        is_mandatory_standard_limit=True,
        clause_ref="IS 383:2016 Clause 5.2.1 Table 2",
        explanation="Measured fines are within the documented limit.",
    )
    full = FullAnalysisResult(
        sample_id="MS-2026-TEST",
        image_path="dataset/uploads/sample_test.jpg",
        cv_result=cv,
        prediction=pred,
        lab_input=lab,
        compliance_checks=[check],
        recommendations=["Verify batch moisture before concrete mixing."],
    )
    payload = full.to_dict()
    assert payload["sample_id"] == "MS-2026-TEST"
    assert payload["cv_result"]["size_unit"] == "px"
    assert payload["prediction"]["predicted_class"] == "Good"
    assert payload["compliance_checks"][0]["status"] == "Pass"
    assert "cannot certify" in settings.DISCLAIMER_TEXT.lower()
