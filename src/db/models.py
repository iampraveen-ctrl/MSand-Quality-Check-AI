"""SQLAlchemy 2.0 ORM database models for MSand Quality Check AI."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Base declarative class for all ORM entities."""


class SampleRecord(Base):
    """Represents one physical M-Sand sample image submitted for inspection."""

    __tablename__ = "samples"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    image_path: Mapped[str] = mapped_column(String(512), nullable=False)
    source_location: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)

    analyses: Mapped[list[AnalysisRecord]] = relationship(
        back_populates="sample",
        cascade="all, delete-orphan",
    )


class ModelVersionRecord(Base):
    """Tracks trained hybrid AI model versions and their actual evaluation metrics."""

    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version_tag: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    cnn_backbone: Mapped[str] = mapped_column(String(100), default="MobileNetV2", nullable=False)
    classifier_type: Mapped[str] = mapped_column(String(100), default="RandomForestClassifier", nullable=False)
    metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)

    analyses: Mapped[list[AnalysisRecord]] = relationship(back_populates="model_version")


class AnalysisRecord(Base):
    """Stores visual AI prediction, CV metrics, and recommendations for a sample run."""

    __tablename__ = "analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sample_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("samples.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    model_version_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("model_versions.id", ondelete="SET NULL"),
        nullable=True,
    )

    predicted_class: Mapped[str] = mapped_column(String(32), default="Not Assessed", nullable=False, index=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    probabilities_json: Mapped[dict[str, float]] = mapped_column(JSON, default=dict, nullable=False)

    # Indexed summary CV columns for fast dashboard queries
    estimated_particle_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    mean_grain_area_px2: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    texture_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    fine_particle_indicator_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    size_unit: Mapped[str] = mapped_column(String(16), default="px", nullable=False)

    cv_metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    recommendations_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    analyzed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        nullable=False,
        index=True,
    )

    sample: Mapped[SampleRecord] = relationship(back_populates="analyses")
    model_version: Mapped[ModelVersionRecord | None] = relationship(back_populates="analyses")
    lab_test: Mapped[LabTestRecord | None] = relationship(
        back_populates="analysis",
        uselist=False,
        cascade="all, delete-orphan",
    )


class LabTestRecord(Base):
    """Optional laboratory test measurements linked to an analysis run."""

    __tablename__ = "lab_tests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("analyses.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    standard_edition: Mapped[str] = mapped_column(String(64), default="IS 383:2016", nullable=False)
    aggregate_type: Mapped[str] = mapped_column(String(100), default="Crushed Stone Sand (M-Sand)", nullable=False)
    grading_zone: Mapped[str] = mapped_column(String(32), default="Zone II", nullable=False)
    sieve_data_json: Mapped[dict[str, float]] = mapped_column(JSON, default=dict, nullable=False)

    fineness_modulus: Mapped[float | None] = mapped_column(Float, nullable=True)
    silt_fines_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    water_absorption_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    specific_gravity: Mapped[float | None] = mapped_column(Float, nullable=True)
    moisture_content_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    bulk_density_kg_m3: Mapped[float | None] = mapped_column(Float, nullable=True)
    methylene_blue_value: Mapped[float | None] = mapped_column(Float, nullable=True)

    analysis: Mapped[AnalysisRecord] = relationship(back_populates="lab_test")
    compliance_checks: Mapped[list[ComplianceCheckRecord]] = relationship(
        back_populates="lab_test",
        cascade="all, delete-orphan",
    )


class ComplianceCheckRecord(Base):
    """Stores individual IS 383:2016 parameter assessment rows."""

    __tablename__ = "compliance_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lab_test_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("lab_tests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parameter_name: Mapped[str] = mapped_column(String(128), nullable=False)
    measured_value: Mapped[str] = mapped_column(String(64), nullable=False)
    requirement_text: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    is_mandatory_standard_limit: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    clause_ref: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)

    lab_test: Mapped[LabTestRecord] = relationship(back_populates="compliance_checks")
