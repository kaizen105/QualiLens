from app.qa.risk_rubric import evaluate_qa_risk
from app.qa.taxonomy import ComplaintCategory, classify_complaint


def test_taxonomy_classifies_critical_categories_and_flags():
    # Contamination
    c1 = classify_complaint("Visible mold and foreign particulate inside sealed tablet bottle.")
    assert c1.category == ComplaintCategory.CONTAMINATION_FOREIGN_MATTER
    assert c1.metadata.base_tier == "Critical"

    # Sterility / container-closure
    c2 = classify_complaint("The blister seal is broken, compromising the sterility of the product.")
    assert c2.category == ComplaintCategory.STERILITY_CONTAINER_CLOSURE
    assert c2.metadata.base_tier == "Critical"

    # Mix-up / mislabeling
    c3 = classify_complaint("Bottle labeled 500mg contained wrong tablets of 250mg strength.")
    assert c3.category == ComplaintCategory.PRODUCT_MIXUP_MISLABELING
    assert c3.metadata.base_tier == "Critical"

    # Counterfeit / tampering
    c4 = classify_complaint("Suspected counterfeit packaging with broken tamper-evident seal.")
    assert c4.category == ComplaintCategory.COUNTERFEIT_TAMPERING
    assert c4.metadata.base_tier == "Critical"

    # Adverse event / safety overlap -> MedDRA coding note + PV flag
    c5 = classify_complaint("Patient developed allergic rash and vomiting after taking capsule.")
    assert c5.category == ComplaintCategory.ADVERSE_EVENT_SAFETY
    assert c5.pv_safety_review_needed is True
    assert "MedDRA" in c5.meddra_coding_note
    assert "not bundled" in c5.meddra_coding_note


def test_taxonomy_prevents_llm_downgrade_when_verified_text_has_critical_signal():
    # Even if LLM proposes DOCUMENTATION_INQUIRY, verified text containing broken sterile seal wins
    res = classify_complaint(
        "Packaging seals on blister pack are broken; compromises sterility.",
        llm_signals={"documentation_inquiry": True},
        proposed_category="DOCUMENTATION_INQUIRY",
    )
    assert res.category == ComplaintCategory.STERILITY_CONTAINER_CLOSURE
    assert res.metadata.base_tier == "Critical"


def test_risk_rubric_boundaries_minor_major_critical():
    base_state = {
        "product_name": "Ibuprofen",
        "batch_lot_number": "IBU-100",
        "customer_name": "City Pharmacy",
        "complaint_description": "Missing Certificate of Analysis documentation inquiry.",
        "quantity_affected": 5,
    }
    minor_cls = classify_complaint(base_state["complaint_description"])
    minor_res = evaluate_qa_risk(state=base_state, classification=minor_cls)
    assert minor_res["risk_severity"] == "Minor"
    assert minor_res["qa_assessment"]["uncertainty_level"] == "low"
    assert minor_res["qa_assessment"]["review_status"] == "pending_qa_review"

    # Boundary: quantity_affected == 99 stays Minor, quantity_affected == 100 escalates Minor -> Major
    s99 = {**base_state, "complaint_description": "Crushed outer box during transit.", "quantity_affected": 99}
    cls_transit = classify_complaint(s99["complaint_description"])
    assert evaluate_qa_risk(state=s99, classification=cls_transit)["risk_severity"] == "Minor"

    s100 = {**s99, "quantity_affected": 100}
    maj_res = evaluate_qa_risk(state=s100, classification=cls_transit)
    assert maj_res["risk_severity"] == "Major"
    assert any("100" in f for f in maj_res["qa_assessment"]["contributing_factors"])

    # Cold-chain excursion escalates logistics complaint to Major
    s_cold = {**base_state, "complaint_description": "Temperature excursion occurred during shipping."}
    cls_cold = classify_complaint(s_cold["complaint_description"])
    assert evaluate_qa_risk(state=s_cold, classification=cls_cold)["risk_severity"] == "Major"


def test_missing_traceability_never_downgrades_risk_and_records_impact():
    state = {
        "product_name": "Amoxicillin",
        "batch_lot_number": None,
        "customer_name": None,
        "complaint_source": None,
        "complaint_description": "General inquiry about product documentation.",
    }
    cls = classify_complaint(state["complaint_description"])
    res = evaluate_qa_risk(state=state, classification=cls)

    assert res["risk_severity"] == "Minor"
    assert res["qa_assessment"]["uncertainty_level"] == "high"
    assert any("batch_lot_number" in m for m in res["qa_assessment"]["missing_data_impacts"])
    assert "Request verified batch/lot number" in res["recommended_action"]


def test_conflicting_or_unverified_evidence_escalates_minor_to_major():
    state = {
        "product_name": "Amoxicillin",
        "batch_lot_number": "AMX-1",
        "customer_name": "Apollo Pharmacy",
        "complaint_description": "General inquiry regarding CoA documentation.",
        "unverified_candidates": {"expiry_date": {"candidate_value": "2029-01", "reason": "unverified_quote"}},
        "warnings": ["Potential prompt-injection pattern detected in input; verify extracted fields manually."],
    }
    cls = classify_complaint(state["complaint_description"])
    res = evaluate_qa_risk(state=state, classification=cls)

    assert res["risk_severity"] == "Major"
    assert res["qa_assessment"]["flags"]["manual_verification_required"] is True
    assert any("unverified" in m.lower() for m in res["qa_assessment"]["missing_data_impacts"])


def test_rubric_explanation_cites_factors_and_human_review_disclaimer():
    state = {
        "product_name": "Amoxicillin",
        "batch_lot_number": "AMX-1",
        "customer_name": "Apollo Pharmacy",
        "complaint_description": "Discoloured capsules observed in bottle.",
    }
    cls = classify_complaint(state["complaint_description"])
    res = evaluate_qa_risk(state=state, classification=cls)

    assert res["risk_severity"] == "Major"
    assert res["qa_assessment"]["flags"]["potential_far_evaluation_needed"] is True
    assert "requires human QA review" in res["risk_rationale"]
    assert res["qa_assessment"]["review_status"] == "pending_qa_review"


def test_invalid_or_unsupported_qa_inputs_handled_safely():
    cls = classify_complaint("", llm_signals={"nonexistent_signal": True}, proposed_category="INVALID_CAT")
    assert cls.category == ComplaintCategory.UNCLASSIFIED_REVIEW_REQUIRED
    res = evaluate_qa_risk(state={}, classification=cls, signal_llm_degraded=True)
    assert res["risk_severity"] == "Major"
    assert res["qa_assessment"]["uncertainty_level"] == "high"
    assert res["qa_assessment"]["signal_source"] == "deterministic_only_degraded_llm"
