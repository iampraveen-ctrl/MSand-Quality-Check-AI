"""Unit tests for the SQLite + SQLAlchemy ORM persistence layer."""

from __future__ import annotations

from pathlib import Path

from src.db.repository import MSandRepository
from src.lab.is383_engine import evaluate_compliance
from src.schemas.contracts import (
    CVAnalysisResult,
    FullAnalysisResult,
    LabTestInput,
    PredictionResult,
)


def _make_sample_analysis(sample_id: str, pred_class: str = "Good", conf: float = 0.84) -> FullAnalysisResult:
    cv = CVAnalysisResult(
        estimated_particle_count=64,
        mean_grain_area_px2=195.4,
        median_grain_area_px2=180.0,
        std_grain_area_px2=44.2,
        mean_equivalent_diameter_px=15.8,
        texture_score=72.5,
        fine_particle_indicator_pct=14.3,
        size_unit="px",
    )
    pred = PredictionResult(
        predicted_class=pred_class,
        confidence=conf,
        probabilities={"Good": conf, "Medium": round((1 - conf) * 0.6, 3), "Poor": round((1 - conf) * 0.4, 3)},
        model_version="v1.0.0",
    )
    lab = LabTestInput(
        aggregate_type="Crushed Stone Sand (M-Sand)",
        grading_zone="Zone II",
        sieve_percent_passing={"4.75 mm": 96.0, "600 um": 45.0, "150 um": 12.0},
        silt_fines_pct=9.5,
        water_absorption_pct=2.1,
        specific_gravity=2.67,
        fineness_modulus=2.68,
    )
    checks, _ = evaluate_compliance(lab)
    return FullAnalysisResult(
        sample_id=sample_id,
        image_path=f"dataset/uploads/{sample_id}.jpg",
        source_location="Coimbatore Quarry A",
        notes="Test batch sample",
        cv_result=cv,
        prediction=pred,
        lab_input=lab,
        compliance_checks=checks,
        recommendations=["Verify official BIS report before structural concreting."],
    )


def _temp_repo(tmp_path: Path) -> MSandRepository:
    db_file = tmp_path / "test_msand.db"
    return MSandRepository(database_url=f"sqlite:///{db_file.as_posix()}")


def test_save_and_retrieve_full_analysis(tmp_path: Path) -> None:
    repo = _temp_repo(tmp_path)
    repo.register_model_version("v1.0.0", metrics_dict={"accuracy": 0.88})

    bundle = _make_sample_analysis("MS-2026-0001", "Good", 0.84)
    analysis_id = repo.save_analysis(bundle)
    assert analysis_id > 0

    detail = repo.get_analysis_detail(analysis_id)
    assert detail is not None
    assert detail["sample_id"] == "MS-2026-0001"
    assert detail["model_version"] == "v1.0.0"
    assert detail["predicted_class"] == "Good"
    assert detail["lab_test"] is not None
    assert detail["lab_test"]["silt_fines_pct"] == 9.5
    assert len(detail["compliance_checks"]) >= 5

    by_sid = repo.get_analysis_by_sample_id("MS-2026-0001")
    assert by_sid is not None
    assert by_sid["analysis_id"] == analysis_id


def test_search_filter_and_dashboard_stats(tmp_path: Path) -> None:
    repo = _temp_repo(tmp_path)
    repo.save_analysis(_make_sample_analysis("MS-GOOD-1", "Good", 0.90))
    repo.save_analysis(_make_sample_analysis("MS-MED-1", "Medium", 0.72))
    repo.save_analysis(_make_sample_analysis("MS-POOR-1", "Poor", 0.81))

    assert len(repo.list_analyses()) == 3
    assert len(repo.list_analyses(quality_filter="Poor")) == 1
    assert len(repo.list_analyses(search_query="MED")) == 1
    assert len(repo.list_analyses(search_query="Coimbatore")) == 3

    stats = repo.get_dashboard_stats()
    assert stats["total_analyses"] == 3
    assert stats["lab_assessed_count"] == 3
    assert stats["class_distribution"]["Good"] == 1
    assert stats["class_distribution"]["Medium"] == 1
    assert stats["class_distribution"]["Poor"] == 1
    assert len(stats["daily_trend"]) == 1


def test_csv_export_and_cascade_delete(tmp_path: Path) -> None:
    repo = _temp_repo(tmp_path)
    repo.save_analysis(_make_sample_analysis("MS-DEL-1", "Medium", 0.65))

    rows = repo.export_rows_for_csv()
    assert len(rows) == 1
    assert rows[0]["sample_id"] == "MS-DEL-1"
    assert rows[0]["confidence_pct"] == 65.0

    assert repo.delete_sample("MS-DEL-1") is True
    assert repo.delete_sample("MS-DOES-NOT-EXIST") is False
    assert repo.list_analyses() == []
