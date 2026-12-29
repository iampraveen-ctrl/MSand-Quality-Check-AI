"""Centralized, portable application configuration for MSand Quality Check AI.

Uses pathlib relative to the repository root so the application works identically
on any developer laptop or cloud deployment without hard-coded local paths.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Final

# Portable project root (works on Windows, Linux, macOS, and Streamlit Cloud)
BASE_DIR: Final[Path] = Path(__file__).resolve().parent.parent

# Core directories (aligned to repository layout)
CONFIG_DIR: Final[Path] = BASE_DIR / "config"
ASSETS_DIR: Final[Path] = BASE_DIR / "assets"
DATASET_DIR: Final[Path] = BASE_DIR / "dataset"
RAW_DATA_DIR: Final[Path] = DATASET_DIR / "raw"
PROCESSED_DATA_DIR: Final[Path] = DATASET_DIR / "processed"
METADATA_DIR: Final[Path] = DATASET_DIR / "metadata"
UPLOADS_DIR: Final[Path] = DATASET_DIR / "uploads"
MODELS_DIR: Final[Path] = BASE_DIR / "models"
REPORTS_DIR: Final[Path] = BASE_DIR / "reports"
GENERATED_REPORTS_DIR: Final[Path] = REPORTS_DIR / "generated"
NOTEBOOKS_DIR: Final[Path] = BASE_DIR / "notebooks"
LOGS_DIR: Final[Path] = BASE_DIR / "logs"

# Configuration & rule files
IS383_RULES_PATH: Final[Path] = CONFIG_DIR / "is383_rules.json"
CSS_PATH: Final[Path] = ASSETS_DIR / "styles.css"

# Database configuration (env override supported for future PostgreSQL migration)
DEFAULT_DB_PATH: Final[Path] = DATASET_DIR / "msand_quality.db"
DATABASE_URL: Final[str] = os.getenv(
    "MSAND_DATABASE_URL",
    f"sqlite:///{DEFAULT_DB_PATH.as_posix()}",
)

# Application metadata
APP_NAME: Final[str] = "MSand Quality Check AI"
APP_VERSION: Final[str] = "0.1.0"
APP_SUBTITLE: Final[str] = (
    "Hybrid Visual Quality Assessment & Laboratory-Assisted IS 383:2016 Review"
)

# File upload & security limits
ALLOWED_IMAGE_EXTENSIONS: Final[tuple[str, ...]] = (".jpg", ".jpeg", ".png")
MAX_UPLOAD_SIZE_MB: Final[int] = int(os.getenv("MSAND_MAX_UPLOAD_MB", "10"))
MAX_UPLOAD_SIZE_BYTES: Final[int] = MAX_UPLOAD_SIZE_MB * 1024 * 1024

# Image quality validation thresholds
MIN_IMAGE_WIDTH: Final[int] = 224
MIN_IMAGE_HEIGHT: Final[int] = 224
MAX_IMAGE_DIMENSION: Final[int] = 6000
BLUR_VARIANCE_THRESHOLD: Final[float] = 40.0  # Laplacian variance warning threshold
MIN_BRIGHTNESS: Final[float] = 35.0
MAX_BRIGHTNESS: Final[float] = 235.0

# AI & Computer Vision configuration
CNN_INPUT_SIZE: Final[tuple[int, int]] = (224, 224)
CLASS_LABELS: Final[tuple[str, ...]] = ("Good", "Medium", "Poor")

# Saved model artifact paths (populated after real training in Phase 4)
CNN_BACKBONE_PATH: Final[Path] = MODELS_DIR / "cnn_extractor.keras"
FEATURE_PIPELINE_PATH: Final[Path] = MODELS_DIR / "feature_pipeline.joblib"
RF_CLASSIFIER_PATH: Final[Path] = MODELS_DIR / "rf_classifier.joblib"
MODEL_METADATA_PATH: Final[Path] = MODELS_DIR / "model_metadata.json"

# Important honest engineering disclaimer displayed across UI and PDF reports
DISCLAIMER_TEXT: Final[str] = (
    "Disclaimer: Visual AI analysis provides an assistive estimate based solely on "
    "image characteristics (texture, color, edge/contour cues) and CANNOT certify "
    "manufactured sand (M-Sand) quality or replace standardized laboratory testing. "
    "Grain measurements from uncalibrated photographs are reported in pixels only. "
    "Official IS 383:2016 compliance requires accredited laboratory test reports "
    "verified against the current Bureau of Indian Standards (BIS) document."
)


def ensure_runtime_directories() -> None:
    """Create required runtime directories safely if they do not exist."""
    for directory in (
        DATASET_DIR,
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        METADATA_DIR,
        UPLOADS_DIR,
        MODELS_DIR,
        REPORTS_DIR,
        GENERATED_REPORTS_DIR,
        NOTEBOOKS_DIR,
        LOGS_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def to_relative_path(path: Path | str) -> str:
    """Convert an absolute path inside the repo into a portable POSIX relative path."""
    target = Path(path).resolve()
    try:
        return target.relative_to(BASE_DIR).as_posix()
    except ValueError:
        return target.as_posix()


def resolve_project_path(relative_or_abs: str | Path) -> Path:
    """Resolve a stored relative path back to an absolute Path on the current host."""
    candidate = Path(relative_or_abs)
    if candidate.is_absolute():
        return candidate
    return (BASE_DIR / candidate).resolve()
