"""Laboratory parameter validation, Fineness Modulus, and Particle Size Distribution helpers."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.schemas.contracts import LabTestInput
from src.utils.validators import ValidationError, validate_lab_float

# Ordered from coarsest to finest IS sieve for fine aggregates
STANDARD_SIEVES: tuple[tuple[str, float], ...] = (
    ("10 mm", 10.0),
    ("4.75 mm", 4.75),
    ("2.36 mm", 2.36),
    ("1.18 mm", 1.18),
    ("600 um", 0.6),
    ("300 um", 0.3),
    ("150 um", 0.15),
)

# Sieves used in standard Fine Aggregate Fineness Modulus calculation (IS 2386 / IS 383 practice)
FM_SIEVES: tuple[str, ...] = ("4.75 mm", "2.36 mm", "1.18 mm", "600 um", "300 um", "150 um")


def normalize_sieve_label(label: str) -> str:
    """Normalize micro symbol variants (e.g., '600 µm' -> '600 um') for consistent lookup."""
    return label.replace("µm", "um").replace("μm", "um").strip()


def validate_lab_input(lab_input: LabTestInput) -> tuple[LabTestInput, list[str]]:
    """Validate lab measurement ranges and return cleaned copy plus non-fatal warnings."""
    warnings: list[str] = []
    cleaned_sieves: dict[str, float] = {}

    for raw_key, raw_val in lab_input.sieve_percent_passing.items():
        if raw_val is None:
            continue
        key = normalize_sieve_label(raw_key)
        val = validate_lab_float(f"Sieve {key} (% passing)", raw_val, 0.0, 100.0, allow_none=False)
        assert val is not None
        cleaned_sieves[key] = round(val, 2)

    # Check monotonic non-increasing % passing from coarse to fine sieves
    prev_sieve: str | None = None
    prev_val: float | None = None
    for sieve_name, _ in STANDARD_SIEVES:
        if sieve_name in cleaned_sieves:
            cur_val = cleaned_sieves[sieve_name]
            if prev_val is not None and cur_val > prev_val + 0.01:
                warnings.append(
                    f"Sieve curve warning: '{sieve_name}' ({cur_val}%) is higher than coarser "
                    f"sieve '{prev_sieve}' ({prev_val}%). Please verify sieve weights."
                )
            prev_sieve, prev_val = sieve_name, cur_val

    silt_fines = validate_lab_float("Silt/Fines (<75 um)", lab_input.silt_fines_pct, 0.0, 100.0)
    water_abs = validate_lab_float("Water Absorption (%)", lab_input.water_absorption_pct, 0.0, 30.0)
    specific_gravity = validate_lab_float("Specific Gravity", lab_input.specific_gravity, 1.0, 4.5)
    moisture = validate_lab_float("Moisture Content (%)", lab_input.moisture_content_pct, 0.0, 50.0)
    bulk_density = validate_lab_float("Bulk Density (kg/m^3)", lab_input.bulk_density_kg_m3, 500.0, 3000.0)
    mbv = validate_lab_float("Methylene Blue Value (g/kg)", lab_input.methylene_blue_value, 0.0, 30.0)

    fm = lab_input.fineness_modulus
    if fm is not None:
        fm = validate_lab_float("Fineness Modulus", fm, 0.0, 6.0)
    else:
        fm = calculate_fineness_modulus(cleaned_sieves)

    cleaned = LabTestInput(
        aggregate_type=lab_input.aggregate_type,
        grading_zone=lab_input.grading_zone,
        standard_edition=lab_input.standard_edition,
        sieve_percent_passing=cleaned_sieves,
        silt_fines_pct=silt_fines,
        water_absorption_pct=water_abs,
        specific_gravity=specific_gravity,
        moisture_content_pct=moisture,
        bulk_density_kg_m3=bulk_density,
        methylene_blue_value=mbv,
        fineness_modulus=fm,
    )
    return cleaned, warnings


def calculate_fineness_modulus(sieve_percent_passing: dict[str, float]) -> float | None:
    """Compute Fineness Modulus from cumulative % passing across the 6 standard fine sieves.

    Formula:
        FM = sum(100 - % passing_i for i in [4.75mm, 2.36mm, 1.18mm, 600um, 300um, 150um]) / 100
    Returns None if any of the 6 required sieves is missing.
    """
    normalized = {normalize_sieve_label(k): float(v) for k, v in sieve_percent_passing.items()}
    if not all(sieve in normalized for sieve in FM_SIEVES):
        return None

    cumulative_retained_sum = sum(100.0 - normalized[sieve] for sieve in FM_SIEVES)
    return round(cumulative_retained_sum / 100.0, 2)


def build_psd_dataframe(sieve_percent_passing: dict[str, float]) -> pd.DataFrame:
    """Build a structured Particle Size Distribution (PSD) DataFrame for plots and PDFs."""
    normalized = {normalize_sieve_label(k): float(v) for k, v in sieve_percent_passing.items()}
    rows: list[dict[str, Any]] = []
    for label, opening_mm in STANDARD_SIEVES:
        if label not in normalized:
            continue
        pct_passing = round(normalized[label], 2)
        rows.append(
            {
                "sieve": label,
                "opening_mm": opening_mm,
                "percent_passing": pct_passing,
                "cumulative_retained_pct": round(100.0 - pct_passing, 2),
            }
        )
    return pd.DataFrame(rows)


def detect_matching_zones(
    sieve_percent_passing: dict[str, float],
    rules: dict[str, Any],
    aggregate_type: str = "Crushed Stone Sand (M-Sand)",
) -> list[str]:
    """Return grading zones for which every provided sieve falls within configured limits."""
    normalized = {normalize_sieve_label(k): float(v) for k, v in sieve_percent_passing.items()}
    if not normalized:
        return []

    agg_cfg = rules.get("aggregate_types", {}).get(aggregate_type, {})
    override_150 = agg_cfg.get("sieve_150um_max_override_pct")

    matched: list[str] = []
    for zone_name, zone_cfg in rules.get("grading_zones", {}).get("zones", {}).items():
        limits = zone_cfg.get("limits_pct_passing", {})
        zone_ok = True
        for sieve, pct in normalized.items():
            if sieve not in limits:
                continue
            low, high = float(limits[sieve][0]), float(limits[sieve][1])
            if sieve == "150 um" and override_150 is not None:
                high = max(high, float(override_150))
            if pct < low - 1e-6 or pct > high + 1e-6:
                zone_ok = False
                break
        if zone_ok:
            matched.append(zone_name)
    return matched


__all__ = [
    "FM_SIEVES",
    "STANDARD_SIEVES",
    "ValidationError",
    "build_psd_dataframe",
    "calculate_fineness_modulus",
    "detect_matching_zones",
    "normalize_sieve_label",
    "validate_lab_input",
]
