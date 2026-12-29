"""Shared data contracts between Developer 1 (CV/ML) and Developer 2 (UI/Lab/DB/Reports).

Defining these dataclasses first prevents merge conflicts and allows both developers
to build and test their modules independently against a stable interface.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ImageQualityReport:
    """Image suitability assessment before CV/AI processing."""

    is_valid: bool
    width: int
    height: int
    file_size_bytes: int
    format_name: str
    blur_score: float
    brightness_mean: float
    contrast_std: float
    quality_score: float  # 0.0 to 100.0 visual capture quality indicator
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CVAnalysisResult:
    """OpenCV computer vision analysis output (all sizes in pixels unless calibrated)."""

    estimated_particle_count: int
    mean_grain_area_px2: float
    median_grain_area_px2: float
    std_grain_area_px2: float
    mean_equivalent_diameter_px: float
    grain_areas_px2: list[float] = field(default_factory=list)
    grain_diameters_px: list[float] = field(default_factory=list)
    size_unit: str = "px"  # Explicitly pixels unless user supplies calibration scale
    pixels_per_mm: float | None = None

    # Texture & surface cues
    texture_score: float = 0.0
    laplacian_variance: float = 0.0
    edge_density: float = 0.0
    glcm_contrast: float = 0.0
    glcm_homogeneity: float = 0.0
    glcm_energy: float = 0.0

    # Fine-particle / stone-dust visual indicator (NOT lab silt %)
    fine_particle_indicator_pct: float = 0.0

    # Shape summary across detected contours
    mean_circularity: float = 0.0
    mean_solidity: float = 0.0
    mean_aspect_ratio: float = 0.0

    # Color stats & compact feature vector for Random Forest fusion
    color_summary: dict[str, float] = field(default_factory=dict)
    feature_vector: list[float] = field(default_factory=list)
    feature_names: list[str] = field(default_factory=list)

    # Color histograms (for Plotly charts; JSON-serializable lists)
    rgb_histograms: dict[str, list[float]] = field(default_factory=dict)

    # Optional image quality metadata attached to CV output
    image_quality: ImageQualityReport | None = None

    def to_metrics_dict(self) -> dict[str, Any]:
        """Serialize metrics cleanly for SQLite JSON storage."""
        return asdict(self)


@dataclass
class PredictionResult:
    """Hybrid AI (CNN embeddings + CV features -> Random Forest) prediction output."""

    predicted_class: str  # "Good" | "Medium" | "Poor"
    confidence: float  # 0.0 to 1.0
    probabilities: dict[str, float]
    model_version: str
    is_model_available: bool = True
    notes: str = ""
    limitations: list[str] = field(default_factory=lambda: [
        "Visual classification cannot detect internal mineralogy or exact chemical composition.",
        "Image-only results cannot certify IS 383:2016 compliance.",
        "Lighting, camera height, and moisture sheen can influence visual confidence.",
    ])

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LabTestInput:
    """Optional laboratory test measurements entered by the user."""

    aggregate_type: str = "Crushed Stone Sand (M-Sand)"
    grading_zone: str = "Zone II"
    standard_edition: str = "IS 383:2016"
    sieve_percent_passing: dict[str, float] = field(default_factory=dict)
    silt_fines_pct: float | None = None  # Material finer than 75 um
    water_absorption_pct: float | None = None
    specific_gravity: float | None = None
    moisture_content_pct: float | None = None
    bulk_density_kg_m3: float | None = None
    methylene_blue_value: float | None = None
    fineness_modulus: float | None = None  # Auto-calculated if sieve data provided

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ComplianceCheckResult:
    """Single parameter evaluation against a documented standard rule or guideline."""

    parameter_name: str
    measured_value: str
    requirement_text: str
    status: str  # "Pass" | "Fail" | "Not Assessed"
    is_mandatory_standard_limit: bool
    clause_ref: str
    explanation: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FullAnalysisResult:
    """Complete end-to-end analysis bundle persisted to DB and rendered in UI/PDF."""

    sample_id: str
    image_path: str  # Portable relative path inside repo
    analyzed_at: str = field(default_factory=utc_now_iso)
    source_location: str = ""
    notes: str = ""
    cv_result: CVAnalysisResult | None = None
    prediction: PredictionResult | None = None
    lab_input: LabTestInput | None = None
    compliance_checks: list[ComplianceCheckResult] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
