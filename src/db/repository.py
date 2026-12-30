"""Repository layer providing CRUD, search, dashboard stats, and export queries."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Engine, desc, or_, select
from sqlalchemy.orm import Session, joinedload, sessionmaker

from config.settings import DATABASE_URL
from src.db.models import (
    AnalysisRecord,
    ComplianceCheckRecord,
    LabTestRecord,
    ModelVersionRecord,
    SampleRecord,
)
from src.db.session import create_db_engine, create_session_factory, init_db, session_scope
from src.schemas.contracts import FullAnalysisResult


def _parse_iso_datetime(value: str | None) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    try:
        dt = datetime.fromisoformat(value)
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return datetime.now(timezone.utc)


def _analysis_to_dict(record: AnalysisRecord) -> dict[str, Any]:
    lab_dict: dict[str, Any] | None = None
    compliance_list: list[dict[str, Any]] = []

    if record.lab_test is not None:
        lt = record.lab_test
        lab_dict = {
            "standard_edition": lt.standard_edition,
            "aggregate_type": lt.aggregate_type,
            "grading_zone": lt.grading_zone,
            "sieve_percent_passing": dict(lt.sieve_data_json or {}),
            "fineness_modulus": lt.fineness_modulus,
            "silt_fines_pct": lt.silt_fines_pct,
            "water_absorption_pct": lt.water_absorption_pct,
            "specific_gravity": lt.specific_gravity,
            "moisture_content_pct": lt.moisture_content_pct,
            "bulk_density_kg_m3": lt.bulk_density_kg_m3,
            "methylene_blue_value": lt.methylene_blue_value,
        }
        compliance_list = [
            {
                "parameter_name": chk.parameter_name,
                "measured_value": chk.measured_value,
                "requirement_text": chk.requirement_text,
                "status": chk.status,
                "is_mandatory_standard_limit": chk.is_mandatory_standard_limit,
                "clause_ref": chk.clause_ref,
                "explanation": chk.explanation,
            }
            for chk in lt.compliance_checks
        ]

    return {
        "analysis_id": record.id,
        "sample_id": record.sample_id,
        "image_path": record.sample.image_path if record.sample else "",
        "source_location": record.sample.source_location if record.sample else "",
        "notes": record.sample.notes if record.sample else "",
        "model_version": record.model_version.version_tag if record.model_version else "None",
        "predicted_class": record.predicted_class,
        "confidence": float(record.confidence),
        "probabilities": dict(record.probabilities_json or {}),
        "estimated_particle_count": record.estimated_particle_count,
        "mean_grain_area_px2": float(record.mean_grain_area_px2),
        "texture_score": float(record.texture_score),
        "fine_particle_indicator_pct": float(record.fine_particle_indicator_pct),
        "size_unit": record.size_unit,
        "cv_metrics": dict(record.cv_metrics_json or {}),
        "recommendations": list(record.recommendations_json or []),
        "analyzed_at": record.analyzed_at.isoformat() if record.analyzed_at else "",
        "lab_test": lab_dict,
        "compliance_checks": compliance_list,
    }


class MSandRepository:
    """High-level database access class encapsulating all SQLAlchemy queries."""

    def __init__(self, database_url: str | None = None, engine: Engine | None = None) -> None:
        self.engine = engine if engine is not None else create_db_engine(database_url or DATABASE_URL)
        init_db(self.engine)
        self._session_factory: sessionmaker[Session] = create_session_factory(self.engine)

    def register_model_version(
        self,
        version_tag: str,
        cnn_backbone: str = "MobileNetV2",
        classifier_type: str = "RandomForestClassifier",
        metrics_dict: dict[str, Any] | None = None,
    ) -> int:
        """Create or update a trained model version record and return its primary key."""
        with session_scope(self._session_factory) as session:
            existing = session.scalar(
                select(ModelVersionRecord).where(ModelVersionRecord.version_tag == version_tag)
            )
            if existing is not None:
                existing.cnn_backbone = cnn_backbone
                existing.classifier_type = classifier_type
                existing.metrics_json = dict(metrics_dict or {})
                existing.trained_at = datetime.now(timezone.utc)
                session.flush()
                return existing.id

            record = ModelVersionRecord(
                version_tag=version_tag,
                cnn_backbone=cnn_backbone,
                classifier_type=classifier_type,
                metrics_json=dict(metrics_dict or {}),
            )
            session.add(record)
            session.flush()
            return record.id

    def save_analysis(
        self,
        result: FullAnalysisResult,
        model_version_tag: str | None = None,
    ) -> int:
        """Persist a complete analysis run atomically and return the new analysis ID."""
        with session_scope(self._session_factory) as session:
            sample = session.get(SampleRecord, result.sample_id)
            if sample is None:
                sample = SampleRecord(
                    id=result.sample_id,
                    image_path=result.image_path,
                    source_location=result.source_location,
                    notes=result.notes,
                    created_at=_parse_iso_datetime(result.analyzed_at),
                )
                session.add(sample)
                session.flush()
            else:
                sample.image_path = result.image_path
                sample.source_location = result.source_location
                sample.notes = result.notes

            model_version_id: int | None = None
            tag_to_lookup = model_version_tag or (
                result.prediction.model_version if result.prediction and result.prediction.is_model_available else None
            )
            if tag_to_lookup:
                mv = session.scalar(
                    select(ModelVersionRecord).where(ModelVersionRecord.version_tag == tag_to_lookup)
                )
                if mv is not None:
                    model_version_id = mv.id

            cv = result.cv_result
            pred = result.prediction
            analysis = AnalysisRecord(
                sample_id=sample.id,
                model_version_id=model_version_id,
                predicted_class=pred.predicted_class if pred else "Not Assessed",
                confidence=float(pred.confidence) if pred else 0.0,
                probabilities_json=dict(pred.probabilities) if pred else {},
                estimated_particle_count=int(cv.estimated_particle_count) if cv else 0,
                mean_grain_area_px2=float(cv.mean_grain_area_px2) if cv else 0.0,
                texture_score=float(cv.texture_score) if cv else 0.0,
                fine_particle_indicator_pct=float(cv.fine_particle_indicator_pct) if cv else 0.0,
                size_unit=cv.size_unit if cv else "px",
                cv_metrics_json=cv.to_metrics_dict() if cv else {},
                recommendations_json=list(result.recommendations),
                analyzed_at=_parse_iso_datetime(result.analyzed_at),
            )
            session.add(analysis)
            session.flush()

            if result.lab_input is not None or result.compliance_checks:
                lab = result.lab_input
                lab_record = LabTestRecord(
                    analysis_id=analysis.id,
                    standard_edition=lab.standard_edition if lab else "IS 383:2016",
                    aggregate_type=lab.aggregate_type if lab else "Crushed Stone Sand (M-Sand)",
                    grading_zone=lab.grading_zone if lab else "Zone II",
                    sieve_data_json=dict(lab.sieve_percent_passing) if lab else {},
                    fineness_modulus=lab.fineness_modulus if lab else None,
                    silt_fines_pct=lab.silt_fines_pct if lab else None,
                    water_absorption_pct=lab.water_absorption_pct if lab else None,
                    specific_gravity=lab.specific_gravity if lab else None,
                    moisture_content_pct=lab.moisture_content_pct if lab else None,
                    bulk_density_kg_m3=lab.bulk_density_kg_m3 if lab else None,
                    methylene_blue_value=lab.methylene_blue_value if lab else None,
                )
                session.add(lab_record)
                session.flush()

                for chk in result.compliance_checks:
                    session.add(
                        ComplianceCheckRecord(
                            lab_test_id=lab_record.id,
                            parameter_name=chk.parameter_name,
                            measured_value=chk.measured_value,
                            requirement_text=chk.requirement_text,
                            status=chk.status,
                            is_mandatory_standard_limit=bool(chk.is_mandatory_standard_limit),
                            clause_ref=chk.clause_ref,
                            explanation=chk.explanation,
                        )
                    )

            return analysis.id

    def get_analysis_detail(self, analysis_id: int) -> dict[str, Any] | None:
        """Fetch one full analysis bundle with sample, model, lab, and compliance rows."""
        with session_scope(self._session_factory) as session:
            stmt = (
                select(AnalysisRecord)
                .options(
                    joinedload(AnalysisRecord.sample),
                    joinedload(AnalysisRecord.model_version),
                    joinedload(AnalysisRecord.lab_test).joinedload(LabTestRecord.compliance_checks),
                )
                .where(AnalysisRecord.id == analysis_id)
            )
            record = session.scalars(stmt).unique().first()
            return _analysis_to_dict(record) if record is not None else None

    def get_analysis_by_sample_id(self, sample_id: str) -> dict[str, Any] | None:
        """Fetch the most recent analysis record for a given Sample ID."""
        with session_scope(self._session_factory) as session:
            stmt = (
                select(AnalysisRecord)
                .options(
                    joinedload(AnalysisRecord.sample),
                    joinedload(AnalysisRecord.model_version),
                    joinedload(AnalysisRecord.lab_test).joinedload(LabTestRecord.compliance_checks),
                )
                .where(AnalysisRecord.sample_id == sample_id)
                .order_by(desc(AnalysisRecord.analyzed_at))
            )
            record = session.scalars(stmt).unique().first()
            return _analysis_to_dict(record) if record is not None else None

    def list_analyses(
        self,
        search_query: str = "",
        quality_filter: str = "All",
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Search and filter historical analysis records ordered newest first."""
        with session_scope(self._session_factory) as session:
            stmt = (
                select(AnalysisRecord)
                .join(SampleRecord, AnalysisRecord.sample_id == SampleRecord.id)
                .options(
                    joinedload(AnalysisRecord.sample),
                    joinedload(AnalysisRecord.model_version),
                    joinedload(AnalysisRecord.lab_test).joinedload(LabTestRecord.compliance_checks),
                )
            )

            cleaned_query = search_query.strip()
            if cleaned_query:
                pattern = f"%{cleaned_query}%"
                stmt = stmt.where(
                    or_(
                        SampleRecord.id.ilike(pattern),
                        SampleRecord.source_location.ilike(pattern),
                        SampleRecord.notes.ilike(pattern),
                    )
                )

            if quality_filter and quality_filter != "All":
                stmt = stmt.where(AnalysisRecord.predicted_class == quality_filter)

            stmt = stmt.order_by(desc(AnalysisRecord.analyzed_at)).limit(limit)
            records = session.scalars(stmt).unique().all()
            return [_analysis_to_dict(r) for r in records]

    def delete_sample(self, sample_id: str) -> bool:
        """Delete a sample and cascade-remove its analyses, lab tests, and checks."""
        with session_scope(self._session_factory) as session:
            sample = session.get(SampleRecord, sample_id)
            if sample is None:
                return False
            session.delete(sample)
            return True

    def get_dashboard_stats(self) -> dict[str, Any]:
        """Compute summary KPIs, class distributions, and daily analysis trends."""
        records = self.list_analyses(limit=500)
        class_counts: Counter[str] = Counter({"Good": 0, "Medium": 0, "Poor": 0, "Not Assessed": 0})
        daily_counts: dict[str, int] = defaultdict(int)
        lab_count = 0
        conf_values: list[float] = []

        for row in records:
            cls = row["predicted_class"]
            class_counts[cls] += 1
            if row["confidence"] > 0:
                conf_values.append(float(row["confidence"]))
            if row["lab_test"] is not None:
                lab_count += 1
            if row["analyzed_at"]:
                date_key = row["analyzed_at"][:10]
                daily_counts[date_key] += 1

        trend_series = [
            {"date": day, "count": count}
            for day, count in sorted(daily_counts.items())
        ]

        return {
            "total_analyses": len(records),
            "lab_assessed_count": lab_count,
            "avg_confidence": round(sum(conf_values) / len(conf_values), 4) if conf_values else 0.0,
            "class_distribution": dict(class_counts),
            "daily_trend": trend_series,
            "recent_analyses": records[:10],
        }

    def export_rows_for_csv(self) -> list[dict[str, Any]]:
        """Return flattened analysis records suitable for CSV / Pandas export."""
        records = self.list_analyses(limit=1000)
        flat_rows: list[dict[str, Any]] = []
        for row in records:
            lab = row["lab_test"] or {}
            checks = row["compliance_checks"]
            mandatory_fail = sum(
                1 for c in checks if c["is_mandatory_standard_limit"] and c["status"] == "Fail"
            )
            mandatory_pass = sum(
                1 for c in checks if c["is_mandatory_standard_limit"] and c["status"] == "Pass"
            )
            flat_rows.append(
                {
                    "sample_id": row["sample_id"],
                    "analyzed_at": row["analyzed_at"],
                    "source_location": row["source_location"],
                    "predicted_class": row["predicted_class"],
                    "confidence_pct": round(row["confidence"] * 100.0, 2),
                    "model_version": row["model_version"],
                    "estimated_particle_count": row["estimated_particle_count"],
                    "mean_grain_area_px2": row["mean_grain_area_px2"],
                    "texture_score": row["texture_score"],
                    "fine_particle_indicator_pct": row["fine_particle_indicator_pct"],
                    "size_unit": row["size_unit"],
                    "aggregate_type": lab.get("aggregate_type", ""),
                    "grading_zone": lab.get("grading_zone", ""),
                    "fineness_modulus": lab.get("fineness_modulus", ""),
                    "silt_fines_pct": lab.get("silt_fines_pct", ""),
                    "water_absorption_pct": lab.get("water_absorption_pct", ""),
                    "specific_gravity": lab.get("specific_gravity", ""),
                    "moisture_content_pct": lab.get("moisture_content_pct", ""),
                    "mandatory_checks_pass": mandatory_pass,
                    "mandatory_checks_fail": mandatory_fail,
                    "recommendations": " | ".join(row["recommendations"]),
                }
            )
        return flat_rows
