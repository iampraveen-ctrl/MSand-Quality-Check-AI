"""Actionable quality recommendation engine combining Visual AI, CV, and Lab/IS 383 checks."""

from __future__ import annotations

from src.schemas.contracts import (
    CVAnalysisResult,
    ComplianceCheckResult,
    LabTestInput,
    PredictionResult,
)


def generate_recommendations(
    prediction: PredictionResult | None = None,
    cv_result: CVAnalysisResult | None = None,
    lab_input: LabTestInput | None = None,
    compliance_checks: list[ComplianceCheckResult] | None = None,
) -> list[str]:
    """Generate clear, honest, engineering-grounded recommendations."""
    advice: list[str] = []
    checks = compliance_checks or []

    # 1. Image capture quality cautions
    if cv_result and cv_result.image_quality:
        for warn in cv_result.image_quality.warnings:
            advice.append(f"Image capture note: {warn}")

        if cv_result.size_unit == "px":
            advice.append(
                "Grain dimensions are uncalibrated pixel estimates (px / px^2). "
                "Add a known scale bar (pixels/mm) before comparing physical particle sizes."
            )

    # 2. Visual AI estimate guidance
    if prediction and prediction.is_model_available:
        if prediction.predicted_class == "Good":
            advice.append(
                "Visual AI classifies the appearance as 'Good'. Proceed with standard "
                "laboratory sieve and silt/fines verification before structural concrete use."
            )
        elif prediction.predicted_class == "Medium":
            advice.append(
                "Visual AI classifies the appearance as 'Medium'. Inspect for fine dust "
                "coating or uneven grading and confirm with full IS 383:2016 lab testing."
            )
        elif prediction.predicted_class == "Poor":
            advice.append(
                "Visual AI classifies the appearance as 'Poor'. Hold batch approval until "
                "clay/silt washing, re-grading, or accredited lab verification is completed."
            )

        if prediction.confidence < 0.60:
            advice.append(
                f"Prediction confidence is moderate/low ({prediction.confidence * 100:.1f}%). "
                "Retake sample images under uniform lighting on a matte dark tray."
            )
    else:
        advice.append(
            "No trained hybrid AI model is currently loaded. Train Phase 4 model artifacts "
            "before relying on visual quality classification."
        )

    # 3. Visual fine-particle indicator cue
    if cv_result and cv_result.fine_particle_indicator_pct >= 35.0:
        advice.append(
            f"Elevated visual fine-particle indicator ({cv_result.fine_particle_indicator_pct:.1f}%). "
            "Perform a laboratory 75 um wet-sieve wash / methylene blue test to confirm non-plastic stone dust vs clay."
        )

    # 4. Mandatory IS 383 failures & lab-driven remediation
    mandatory_fails = [c for c in checks if c.is_mandatory_standard_limit and c.status == "Fail"]
    for item in mandatory_fails:
        if "Fines" in item.parameter_name:
            advice.append(
                "Lab silt/fines exceeded the configured IS 383:2016 limit. Consider "
                "hydro-cyclone washing or air classification, and check for clay contamination."
            )
        elif "Sieve" in item.parameter_name:
            advice.append(
                f"{item.parameter_name} failed the target grading zone ({item.measured_value} vs "
                f"{item.requirement_text}). Consider blending or adjusting crusher screening."
            )

    if not mandatory_fails and lab_input is not None:
        any_mandatory_pass = any(
            c.is_mandatory_standard_limit and c.status == "Pass" for c in checks
        )
        if any_mandatory_pass:
            advice.append(
                "No mandatory lab limit failures were detected among entered parameters. "
                "Cross-check all test reports against an official BIS IS 383:2016 copy and mix design."
            )

    # 5. Water absorption / moisture batching advice
    if lab_input and lab_input.water_absorption_pct is not None and lab_input.water_absorption_pct > 3.0:
        advice.append(
            f"Water absorption is {lab_input.water_absorption_pct:.2f}%. Account for aggregate "
            "absorption during concrete batching to maintain the target water-cement ratio."
        )
    if lab_input and lab_input.moisture_content_pct is not None and lab_input.moisture_content_pct > 0.0:
        advice.append(
            f"Surface moisture is {lab_input.moisture_content_pct:.2f}%. Deduct free surface "
            "moisture from mixing water at the batching plant."
        )

    # 6. Always remind core engineering boundary
    advice.append(
        "Final compliance decision must always rely on accredited laboratory testing "
        "and the current official BIS IS 383:2016 specification."
    )
    return advice
