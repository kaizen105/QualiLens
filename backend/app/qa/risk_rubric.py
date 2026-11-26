from typing import Any, Dict, List, Optional

from app.qa.taxonomy import ClassificationResult, ComplaintCategory

RUBRIC_VERSION = "1.0"
_TIER_TO_SCORE = {"Minor": 1, "Major": 2, "Critical": 3}
_SCORE_TO_TIER = {1: "Minor", 2: "Major", 3: "Critical"}

_FAR_ELIGIBLE_CATEGORIES = {
    ComplaintCategory.CONTAMINATION_FOREIGN_MATTER,
    ComplaintCategory.STERILITY_CONTAINER_CLOSURE,
    ComplaintCategory.PRODUCT_MIXUP_MISLABELING,
    ComplaintCategory.COUNTERFEIT_TAMPERING,
    ComplaintCategory.STABILITY_POTENCY_DEFECT,
}

_REGULATORY_REFERENCES = [
    {
        "source": "21 CFR 211.198 (eCFR)",
        "kind": "binding_us_cgmp_regulation",
        "topic": "Complaint files: written procedures, QC unit review for specification failures, ADE review, and record retention.",
    },
    {
        "source": "21 CFR 211.192 (eCFR)",
        "kind": "binding_us_cgmp_regulation",
        "topic": "Investigation of discrepancies and batch failures.",
    },
    {
        "source": "21 CFR 314.81(b)(1) / Form FDA 3331a (eCFR / FDA)",
        "kind": "binding_us_postmarketing_regulation",
        "topic": "3-working-day Field Alert Report criteria (mix-ups, contamination, significant deterioration, batch specification failure).",
    },
    {
        "source": "ICH Q9(R1) (2023)",
        "kind": "authoritative_guidance",
        "topic": "Quality Risk Management: reducing scoring subjectivity and matching formality to risk.",
    },
    {
        "source": "ICH Q10",
        "kind": "authoritative_guidance",
        "topic": "Pharmaceutical Quality System: CAPA, process/product monitoring, and management review.",
    },
]


def _determine_recommended_action(
    severity: str,
    category: ComplaintCategory,
    far_needed: bool,
    pv_needed: bool,
    missing_batch: bool,
) -> str:
    if severity == "Critical":
        if pv_needed:
            action = (
                "Escalate immediately to Pharmacovigilance & QC Unit for clinical safety "
                "and product-quality evaluation; assess lot quarantine."
            )
        elif far_needed:
            action = (
                "Escalate immediately to QC Unit; evaluate lot quarantine, 21 CFR 211.192 investigation, "
                "and 3-working-day Field Alert Report (21 CFR 314.81) applicability."
            )
        else:
            action = "Escalate immediately to QC Unit for containment, retain-sample review, and investigation assessment."
    elif severity == "Major":
        if category == ComplaintCategory.UNCLASSIFIED_REVIEW_REQUIRED:
            action = "Route to QA Specialist for manual classification, complaint verification, and triage."
        elif far_needed:
            action = (
                "Route to QC Unit review under 21 CFR 211.198; evaluate § 211.192 investigation, "
                "retain samples, and potential Field Alert Report applicability."
            )
        else:
            action = "Route to QC Unit review under 21 CFR 211.198 and assess need for § 211.192 investigation."
    else:
        action = "Log complaint in QMS file and monitor product/batch for recurring quality trends."

    if missing_batch:
        action += " Request verified batch/lot number from complainant to establish traceability."
    return action


def evaluate_qa_risk(
    *,
    state: Dict[str, Any],
    classification: ClassificationResult,
    signal_llm_degraded: bool = False,
) -> Dict[str, Any]:
    """
    Deterministic, explainable QualiLens preliminary QA risk rubric (internal design choice
    informed by ICH Q9(R1) principles; not a mandated regulatory formula).

    Never performs final batch disposition or closes investigations.
    """
    base_tier = classification.metadata.base_tier
    score = _TIER_TO_SCORE[base_tier]
    signals = classification.verified_signals

    contributing_factors: List[str] = [
        f"Canonical category '{classification.metadata.label}' ({classification.category.value}) sets base tier '{base_tier}'."
    ]
    contributing_factors.extend(classification.matched_evidence)

    # Check bulk/systemic scope escalation
    qty = state.get("quantity_affected")
    bulk_qty = isinstance(qty, (int, float)) and qty >= 100
    if score == 1 and (bulk_qty or signals.get("cold_chain_or_storage_excursion") or signals.get("multi_unit_or_systemic_scope")):
        score = 2
        if bulk_qty:
            contributing_factors.append(f"Affected quantity ({qty}) >= 100 escalated tier Minor -> Major.")
        if signals.get("cold_chain_or_storage_excursion"):
            contributing_factors.append("Cold-chain/storage excursion signal escalated tier Minor -> Major.")
        if signals.get("multi_unit_or_systemic_scope"):
            contributing_factors.append("Systemic/multi-unit scope signal escalated tier Minor -> Major.")

    # Missing traceability & uncertainty analysis (never silently lowers risk)
    missing_data_impacts: List[str] = []
    missing_batch = not (state.get("batch_lot_number") and str(state.get("batch_lot_number")).strip())
    missing_product = not (state.get("product_name") and str(state.get("product_name")).strip())
    missing_desc = not (state.get("complaint_description") and str(state.get("complaint_description")).strip())
    missing_complainant = not (
        (state.get("customer_name") and str(state.get("customer_name")).strip())
        or (state.get("complaint_source") and str(state.get("complaint_source")).strip())
    )

    if missing_product:
        missing_data_impacts.append("Missing verified product_name prevents product-specific specification lookup.")
    if missing_batch:
        missing_data_impacts.append("Missing verified batch_lot_number prevents lot-scope containment and batch record review.")
    if missing_desc:
        missing_data_impacts.append("Missing verified complaint_description prevents full defect evaluation.")
    if missing_complainant:
        missing_data_impacts.append("Missing customer_name/complaint_source limits complainant follow-up under 21 CFR 211.198.")

    # Conflicting / unverified evidence guard
    unverified = state.get("unverified_candidates") or {}
    warnings = state.get("warnings") or []
    has_injection_warning = any("prompt-injection" in str(w).lower() for w in warnings)
    has_conflict_or_unverified = bool(unverified) or has_injection_warning

    if unverified:
        missing_data_impacts.append(
            f"Quarantined unverified field candidates ({', '.join(sorted(unverified.keys()))}) require manual QA confirmation."
        )
    if has_injection_warning:
        missing_data_impacts.append("Potential prompt-injection pattern flagged; manual document verification required.")
    if signal_llm_degraded:
        missing_data_impacts.append("LLM signal-enrichment step failed; rubric ran deterministically from verified text only.")

    if has_conflict_or_unverified and score == 1:
        score = 2
        contributing_factors.append(
            "Unverified or conflicting evidence prevented Minor auto-triage; escalated to Major for manual QA verification."
        )

    final_severity = _SCORE_TO_TIER[score]

    if missing_product or missing_batch or missing_desc or has_conflict_or_unverified:
        uncertainty_level = "high"
    elif missing_complainant or signal_llm_degraded:
        uncertainty_level = "elevated"
    else:
        uncertainty_level = "low"

    far_needed = classification.category in _FAR_ELIGIBLE_CATEGORIES and final_severity in ("Critical", "Major")
    pv_needed = classification.pv_safety_review_needed
    qc_review_required = final_severity in ("Critical", "Major") or bool(missing_data_impacts)
    manual_verification_required = has_conflict_or_unverified or signal_llm_degraded or uncertainty_level == "high"

    recommended_action = _determine_recommended_action(
        final_severity,
        classification.category,
        far_needed,
        pv_needed,
        missing_batch,
    )

    rationale_parts = [
        f"Category: {classification.metadata.label} ({classification.category.value}).",
        f"Preliminary deterministic tier: {final_severity} (uncertainty: {uncertainty_level}).",
    ]
    if classification.matched_evidence:
        rationale_parts.append(f"Signals: {'; '.join(classification.matched_evidence)}.")
    if missing_data_impacts:
        rationale_parts.append(f"Caveats: {' '.join(missing_data_impacts)}")
    rationale_parts.append("Preliminary decision support only; requires human QA review and disposition.")
    risk_rationale = " ".join(rationale_parts)

    qa_assessment = {
        "rubric_version": RUBRIC_VERSION,
        "design_basis": "QualiLens deterministic preliminary triage rubric informed by ICH Q9(R1) principles (not an agency-mandated formula).",
        "category_code": classification.category.value,
        "category_label": classification.metadata.label,
        "base_tier": base_tier,
        "risk_severity": final_severity,
        "uncertainty_level": uncertainty_level,
        "contributing_factors": contributing_factors,
        "missing_data_impacts": missing_data_impacts,
        "flags": {
            "qc_review_required": qc_review_required,
            "potential_far_evaluation_needed": far_needed,
            "pv_safety_review_needed": pv_needed,
            "manual_verification_required": manual_verification_required,
        },
        "meddra_coding_note": classification.meddra_coding_note,
        "signal_source": "deterministic_only_degraded_llm" if signal_llm_degraded else "deterministic_plus_validated_llm_signals",
        "review_status": "pending_qa_review",
        "regulatory_references": _REGULATORY_REFERENCES,
    }

    return {
        "complaint_category": classification.category.value,
        "complaint_type": classification.metadata.label,
        "risk_severity": final_severity,
        "recommended_action": recommended_action,
        "risk_rationale": risk_rationale,
        "qa_assessment": qa_assessment,
    }
