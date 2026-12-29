"""Configurable IS 383:2016 compliance evaluation engine.

Every limit is loaded from `config/is383_rules.json` with documented clause citations.
Non-mandatory engineering advisories are clearly separated from standard limits.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config.settings import IS383_RULES_PATH
from src.lab.calculations import STANDARD_SIEVES, normalize_sieve_label, validate_lab_input
from src.schemas.contracts import ComplianceCheckResult, LabTestInput


def load_is383_rules(rules_path: Path | None = None) -> dict[str, Any]:
    """Load configurable IS 383 rules JSON from disk."""
    path = Path(rules_path) if rules_path is not None else IS383_RULES_PATH
    if not path.exists():
        raise FileNotFoundError(f"IS 383 rules config not found at {path}")
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _evaluate_sieve_checks(
    lab: LabTestInput,
    rules: dict[str, Any],
) -> list[ComplianceCheckResult]:
    checks: list[ComplianceCheckResult] = []
    zones = rules.get("grading_zones", {}).get("zones", {})
    base_clause = rules.get("grading_zones", {}).get("clause_ref", "IS 383:2016 Table 9")
    zone_cfg = zones.get(lab.grading_zone)
    if zone_cfg is None:
        return [
            ComplianceCheckResult(
                parameter_name="Sieve Grading Zone",
                measured_value=lab.grading_zone,
                requirement_text="Configured grading zone (Zone I - Zone IV)",
                status="Not Assessed",
                is_mandatory_standard_limit=True,
                clause_ref=base_clause,
                explanation=f"Grading zone '{lab.grading_zone}' not found in rules config.",
            )
        ]

    limits = zone_cfg["limits_pct_passing"]
    agg_cfg = rules.get("aggregate_types", {}).get(lab.aggregate_type, {})
    override_150 = agg_cfg.get("sieve_150um_max_override_pct")
    override_ref = agg_cfg.get("sieve_150um_override_ref")

    normalized = {normalize_sieve_label(k): float(v) for k, v in lab.sieve_percent_passing.items()}

    for sieve_name, _ in STANDARD_SIEVES:
        if sieve_name not in limits:
            continue
        low, high = float(limits[sieve_name][0]), float(limits[sieve_name][1])
        clause_ref = base_clause
        note_suffix = ""
        if sieve_name == "150 um" and override_150 is not None:
            high = max(high, float(override_150))
            clause_ref = f"{base_clause}; {override_ref}" if override_ref else base_clause
            note_suffix = " (includes crushed stone sand relaxation)"

        req_text = f"{low:.0f}% - {high:.0f}% passing ({lab.grading_zone}){note_suffix}"
        if sieve_name not in normalized:
            checks.append(
                ComplianceCheckResult(
                    parameter_name=f"Sieve {sieve_name}",
                    measured_value="Not provided",
                    requirement_text=req_text,
                    status="Not Assessed",
                    is_mandatory_standard_limit=True,
                    clause_ref=clause_ref,
                    explanation="Laboratory sieve result not entered.",
                )
            )
            continue

        val = normalized[sieve_name]
        passed = (val >= low - 1e-6) and (val <= high + 1e-6)
        if passed:
            explanation = f"Measured {val:.2f}% passing lies within {lab.grading_zone} limits."
        elif val < low:
            explanation = (
                f"Measured {val:.2f}% passing is below minimum {low:.0f}% "
                f"(sample is coarser than {lab.grading_zone} on this sieve)."
            )
        else:
            explanation = (
                f"Measured {val:.2f}% passing exceeds maximum {high:.0f}% "
                f"(sample is finer than {lab.grading_zone} on this sieve)."
            )

        checks.append(
            ComplianceCheckResult(
                parameter_name=f"Sieve {sieve_name}",
                measured_value=f"{val:.2f}%",
                requirement_text=req_text,
                status="Pass" if passed else "Fail",
                is_mandatory_standard_limit=True,
                clause_ref=clause_ref,
                explanation=explanation,
            )
        )
    return checks


def evaluate_compliance(
    lab_input: LabTestInput | None,
    rules: dict[str, Any] | None = None,
) -> tuple[list[ComplianceCheckResult], list[str]]:
    """Evaluate laboratory measurements against configurable IS 383:2016 rules.

    Returns:
        (list_of_compliance_checks, validation_warnings)
    """
    cfg = rules if rules is not None else load_is383_rules()
    if lab_input is None:
        return [
            ComplianceCheckResult(
                parameter_name="Laboratory Tests",
                measured_value="Not provided",
                requirement_text="IS 383:2016 laboratory test results required",
                status="Not Assessed",
                is_mandatory_standard_limit=True,
                clause_ref=cfg.get("metadata", {}).get("standard_edition", "IS 383:2016"),
                explanation=(
                    "No laboratory test values were entered. Visual AI analysis alone "
                    "cannot assess or certify IS 383 compliance."
                ),
            )
        ], []

    cleaned, warnings = validate_lab_input(lab_input)
    checks: list[ComplianceCheckResult] = []

    # 1. Sieve analysis (Table 9 + Note 1 crushed-stone relaxation)
    checks.extend(_evaluate_sieve_checks(cleaned, cfg))

    # 2. Silt / Fines <75 um (Table 2)
    agg_cfg = cfg.get("aggregate_types", {}).get(cleaned.aggregate_type, {})
    fines_max = agg_cfg.get("fines_75um_max_pct")
    fines_ref = agg_cfg.get("fines_clause_ref", "IS 383:2016 Clause 5.2.1, Table 2")
    fines_note = agg_cfg.get("fines_note", "")

    if fines_max is None:
        checks.append(
            ComplianceCheckResult(
                parameter_name="Silt / Fines (<75 um)",
                measured_value=f"{cleaned.silt_fines_pct:.2f}%" if cleaned.silt_fines_pct is not None else "Not provided",
                requirement_text="Aggregate type limit not configured",
                status="Not Assessed",
                is_mandatory_standard_limit=True,
                clause_ref=fines_ref,
                explanation=f"No fines limit configured for '{cleaned.aggregate_type}'.",
            )
        )
    elif cleaned.silt_fines_pct is None:
        checks.append(
            ComplianceCheckResult(
                parameter_name="Silt / Fines (<75 um)",
                measured_value="Not provided",
                requirement_text=f"<= {float(fines_max):.1f}% by mass ({cleaned.aggregate_type})",
                status="Not Assessed",
                is_mandatory_standard_limit=True,
                clause_ref=fines_ref,
                explanation="Laboratory test for material finer than 75 um not entered.",
            )
        )
    else:
        passed = cleaned.silt_fines_pct <= float(fines_max) + 1e-6
        checks.append(
            ComplianceCheckResult(
                parameter_name="Silt / Fines (<75 um)",
                measured_value=f"{cleaned.silt_fines_pct:.2f}%",
                requirement_text=f"<= {float(fines_max):.1f}% by mass ({cleaned.aggregate_type})",
                status="Pass" if passed else "Fail",
                is_mandatory_standard_limit=True,
                clause_ref=fines_ref,
                explanation=(
                    f"Within limit. {fines_note}"
                    if passed
                    else f"Exceeds {float(fines_max):.1f}% limit. Excessive fines increase water demand or indicate clay/silt contamination."
                ),
            )
        )

    # 3. Water Absorption (Clause 5.4.1 — test & report, NOT a single universal pass/fail cap)
    wa_cfg = cfg.get("water_absorption", {})
    wa_ref = wa_cfg.get("clause_ref", "IS 383:2016 Clause 5.4.1")
    wa_req = wa_cfg.get("requirement_text", "Test and report")
    wa_advisory = float(wa_cfg.get("advisory_high_pct", 3.0))
    if cleaned.water_absorption_pct is None:
        checks.append(
            ComplianceCheckResult(
                parameter_name="Water Absorption",
                measured_value="Not provided",
                requirement_text=wa_req,
                status="Not Assessed",
                is_mandatory_standard_limit=False,
                clause_ref=wa_ref,
                explanation="Water absorption value not entered.",
            )
        )
    else:
        note = (
            f"Reported value is above typical advisory threshold ({wa_advisory:.1f}%); "
            "adjust mix-design water carefully."
            if cleaned.water_absorption_pct > wa_advisory
            else f"Reported value is within typical concrete sand expectations (<= {wa_advisory:.1f}% advisory)."
        )
        checks.append(
            ComplianceCheckResult(
                parameter_name="Water Absorption",
                measured_value=f"{cleaned.water_absorption_pct:.2f}%",
                requirement_text=wa_req,
                status="Not Assessed",
                is_mandatory_standard_limit=False,
                clause_ref=wa_ref,
                explanation=f"{wa_cfg.get('explanation', '')} {note}".strip(),
            )
        )

    # 4. Non-mandatory Engineering Reference Advisories (Fineness Modulus, Specific Gravity, Moisture)
    adv = cfg.get("engineering_advisories", {})

    fm_cfg = adv.get("fineness_modulus", {})
    fm_min = float(fm_cfg.get("recommended_min", 2.2))
    fm_max = float(fm_cfg.get("recommended_max", 3.2))
    if cleaned.fineness_modulus is None:
        fm_val_txt, fm_status, fm_exp = "Not provided", "Not Assessed", "Enter all 6 fine sieves (4.75 mm to 150 um) or FM directly."
    elif fm_min <= cleaned.fineness_modulus <= fm_max:
        fm_val_txt, fm_status, fm_exp = f"{cleaned.fineness_modulus:.2f}", "Pass", fm_cfg.get("explanation", "Within typical engineering range.")
    else:
        fm_val_txt, fm_status, fm_exp = (
            f"{cleaned.fineness_modulus:.2f}",
            "Fail",
            f"Outside typical advisory range {fm_min:.1f}-{fm_max:.1f}. Verify suitability in mix design.",
        )
    checks.append(
        ComplianceCheckResult(
            parameter_name="Fineness Modulus (Advisory)",
            measured_value=fm_val_txt,
            requirement_text=f"Typical {fm_min:.1f} - {fm_max:.1f} (advisory only)",
            status=fm_status,
            is_mandatory_standard_limit=False,
            clause_ref=fm_cfg.get("clause_ref", "Engineering Reference"),
            explanation=fm_exp,
        )
    )

    sg_cfg = adv.get("specific_gravity", {})
    sg_min = float(sg_cfg.get("recommended_min", 2.5))
    sg_max = float(sg_cfg.get("recommended_max", 2.9))
    if cleaned.specific_gravity is None:
        sg_val_txt, sg_status, sg_exp = "Not provided", "Not Assessed", "Specific gravity not entered."
    elif sg_min <= cleaned.specific_gravity <= sg_max:
        sg_val_txt, sg_status, sg_exp = f"{cleaned.specific_gravity:.2f}", "Pass", sg_cfg.get("explanation", "Within typical engineering range.")
    else:
        sg_val_txt, sg_status, sg_exp = (
            f"{cleaned.specific_gravity:.2f}",
            "Fail",
            f"Outside typical advisory range {sg_min:.1f}-{sg_max:.1f}. Verify aggregate soundness/source.",
        )
    checks.append(
        ComplianceCheckResult(
            parameter_name="Specific Gravity (Advisory)",
            measured_value=sg_val_txt,
            requirement_text=f"Typical {sg_min:.1f} - {sg_max:.1f} (advisory only)",
            status=sg_status,
            is_mandatory_standard_limit=False,
            clause_ref=sg_cfg.get("clause_ref", "Engineering Reference"),
            explanation=sg_exp,
        )
    )

    mc_cfg = adv.get("moisture_content", {})
    mc_max = float(mc_cfg.get("advisory_max_pct", 8.0))
    if cleaned.moisture_content_pct is None:
        mc_val_txt, mc_status, mc_exp = "Not provided", "Not Assessed", "Surface moisture not entered."
    elif cleaned.moisture_content_pct <= mc_max:
        mc_val_txt, mc_status, mc_exp = f"{cleaned.moisture_content_pct:.2f}%", "Pass", mc_cfg.get("explanation", "Record for batch water correction.")
    else:
        mc_val_txt, mc_status, mc_exp = (
            f"{cleaned.moisture_content_pct:.2f}%",
            "Fail",
            f"High surface moisture (> {mc_max:.1f}% advisory). Adjust mixing water and verify bulking.",
        )
    checks.append(
        ComplianceCheckResult(
            parameter_name="Moisture Content (Advisory)",
            measured_value=mc_val_txt,
            requirement_text=f"<= {mc_max:.1f}% advisory (adjust batch water)",
            status=mc_status,
            is_mandatory_standard_limit=False,
            clause_ref=mc_cfg.get("clause_ref", "Site Batching Guidance"),
            explanation=mc_exp,
        )
    )

    return checks, warnings


def summarize_compliance(checks: list[ComplianceCheckResult]) -> dict[str, Any]:
    """Summarize mandatory vs advisory compliance outcomes without claiming certification."""
    mandatory = [c for c in checks if c.is_mandatory_standard_limit]
    m_pass = sum(1 for c in mandatory if c.status == "Pass")
    m_fail = sum(1 for c in mandatory if c.status == "Fail")
    m_na = sum(1 for c in mandatory if c.status == "Not Assessed")

    if m_fail > 0:
        overall_label = "Non-Conformance Found (Lab Review Required)"
    elif m_pass > 0 and m_na == 0:
        overall_label = "All Entered Mandatory Rules Met (Verify Official BIS Report)"
    elif m_pass > 0:
        overall_label = "Partially Assessed (Remaining Tests Needed)"
    else:
        overall_label = "Not Assessed (Enter Lab Measurements)"

    return {
        "mandatory_total": len(mandatory),
        "mandatory_pass": m_pass,
        "mandatory_fail": m_fail,
        "mandatory_not_assessed": m_na,
        "overall_status": overall_label,
    }
