import json
import uuid
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.db.session import get_db
from app.graph import nodes
from app.graph.graph import complaint_graph
from app.main import app
from app.models.complaint import Base, ComplaintAuditLog
from app.services.llm_client import LLMResult, LLMUnavailableError

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _llm_result(content: str) -> LLMResult:
    return LLMResult(
        content=content,
        model="llama-3.1-8b-instant",
        fallback_used=False,
        latency_ms=10.0,
        prompt_tokens=10,
        completion_tokens=10,
        total_tokens=20,
    )


@pytest.fixture
def isolated_db(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'phase4_test.db'}",
        connect_args={"check_same_thread": False},
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestingSession
    app.dependency_overrides.clear()
    engine.dispose()


def test_graph_deterministic_qa_scoring_separates_facts_and_triage_MOCKED(monkeypatch):
    source = (
        "Global Distributors Inc. reported broken blister seals on Ibuprofen Tablets 200mg, "
        "Lot IBU99201, quantity 1500 boxes. This compromises the sterility of the product."
    )
    envelope = {
        "facts": {
            "complaint_source": "Global Distributors Inc.",
            "customer_name": "Global Distributors Inc.",
            "product_name": "Ibuprofen Tablets",
            "product_strength_grade": "200mg",
            "batch_lot_number": "IBU99201",
            "quantity_affected": 1500,
            "quantity_unit": "boxes",
            "complaint_description": "broken blister seals on Ibuprofen Tablets 200mg; compromises the sterility",
        },
        "suggested_complaint_type": "Packaging",
        "evidence": {
            "complaint_source": {"evidence_quote": "Global Distributors Inc.", "page_number": None},
            "customer_name": {"evidence_quote": "Global Distributors Inc.", "page_number": None},
            "product_name": {"evidence_quote": "Ibuprofen Tablets", "page_number": None},
            "product_strength_grade": {"evidence_quote": "200mg", "page_number": None},
            "batch_lot_number": {"evidence_quote": "IBU99201", "page_number": None},
            "quantity_affected": {"evidence_quote": "1500 boxes", "page_number": None},
            "quantity_unit": {"evidence_quote": "1500 boxes", "page_number": None},
            "complaint_description": {
                "evidence_quote": "broken blister seals on Ibuprofen Tablets 200mg",
                "page_number": None,
            },
        },
    }
    # Even if LLM proposes LOGISTICS_TRANSIT_STORAGE, deterministic rules enforce STERILITY_CONTAINER_CLOSURE -> Critical
    signal_proposal = {
        "proposed_category": "LOGISTICS_TRANSIT_STORAGE",
        "logistics_transit_damage": False,
        "sterility_or_closure_compromised": True,
        "signal_evidence_quotes": {"sterility_or_closure_compromised": "broken blister seals"},
    }
    mock_call = MagicMock(
        side_effect=[
            _llm_result('{"input_type": "new"}'),
            _llm_result(json.dumps(envelope)),
            _llm_result(json.dumps(signal_proposal)),
            _llm_result("Extracted sterility-impacting blister seal complaint."),
        ]
    )
    monkeypatch.setattr(nodes, "call_llm_with_telemetry", mock_call)

    result = complaint_graph.invoke({"raw_input": source})

    assert result.get("error") is None
    assert result["complaint_category"] == "STERILITY_CONTAINER_CLOSURE"
    assert result["risk_severity"] == "Critical"
    assert result["qa_assessment"]["flags"]["potential_far_evaluation_needed"] is True
    assert result["qa_assessment"]["review_status"] == "pending_qa_review"
    assert result["model_interpretations"]["deterministic_qa_triage"]["source"] == "deterministic_qa_rubric"


def test_graph_signal_llm_failure_uses_deterministic_fallback_with_warning_MOCKED(monkeypatch):
    source = "Apollo Pharmacy reported mold contamination in Amoxicillin batch AMX-99."
    envelope = {
        "facts": {
            "customer_name": "Apollo Pharmacy",
            "product_name": "Amoxicillin",
            "batch_lot_number": "AMX-99",
            "complaint_description": "Apollo Pharmacy reported mold contamination in Amoxicillin batch AMX-99.",
        },
        "suggested_complaint_type": "Contamination",
        "evidence": {
            "customer_name": {"evidence_quote": "Apollo Pharmacy", "page_number": None},
            "product_name": {"evidence_quote": "Amoxicillin", "page_number": None},
            "batch_lot_number": {"evidence_quote": "AMX-99", "page_number": None},
            "complaint_description": {
                "evidence_quote": "Apollo Pharmacy reported mold contamination in Amoxicillin batch AMX-99.",
                "page_number": None,
            },
        },
    }
    mock_call = MagicMock(
        side_effect=[
            _llm_result('{"input_type": "new"}'),
            _llm_result(json.dumps(envelope)),
            LLMUnavailableError("Signal LLM down"),
            _llm_result("Extracted contamination complaint."),
        ]
    )
    monkeypatch.setattr(nodes, "call_llm_with_telemetry", mock_call)

    result = complaint_graph.invoke({"raw_input": source})

    assert result.get("error") is None
    assert result["complaint_category"] == "CONTAMINATION_FOREIGN_MATTER"
    assert result["risk_severity"] == "Critical"
    assert result["qa_assessment"]["signal_source"] == "deterministic_only_degraded_llm"
    assert any("signal enrichment unavailable" in w.lower() for w in result["warnings"])


def test_save_requires_override_reason_and_dedicated_qa_review_preserves_ai_severity_MOCKED_DB(client, isolated_db):
    cid = str(uuid.uuid4())
    base_payload = {
        "product_name": "Amoxicillin Capsules",
        "batch_lot_number": "AMX240602",
        "complaint_description": "Discoloured capsules found in 4 bottles.",
        "risk_severity": "Major",
        "recommended_action": "Route to QC Unit review.",
        "risk_rationale": "Preliminary deterministic tier: Major.",
        "qa_assessment": {"rubric_version": "1.0", "risk_severity": "Major"},
    }

    # 1. Saving with qa_reviewer_severity but blank/missing reason -> 422
    bad_save = client.post(
        f"/api/complaints/{cid}/save",
        json={**base_payload, "qa_reviewer_severity": "Critical", "qa_override_reason": "   "},
    )
    assert bad_save.status_code == 422

    # 2. Valid initial save -> pending_qa_review, effective_severity == Major
    ok_save = client.post(f"/api/complaints/{cid}/save", json=base_payload)
    assert ok_save.status_code == 200
    saved = ok_save.json()
    assert saved["risk_severity"] == "Major"
    assert saved["qa_review_status"] == "pending_qa_review"
    assert saved["qa_reviewer_severity"] is None
    assert saved["effective_severity"] == "Major"

    # 3. Dedicated PATCH /qa-review without reason when overriding -> 422
    bad_patch = client.patch(
        f"/api/complaints/{cid}/qa-review",
        json={"qa_review_status": "qa_overridden", "qa_reviewer_severity": "Critical"},
    )
    assert bad_patch.status_code == 422

    # 4. Valid PATCH /qa-review override -> preserves original risk_severity='Major', sets effective_severity='Critical'
    ok_patch = client.patch(
        f"/api/complaints/{cid}/qa-review",
        json={
            "qa_review_status": "qa_overridden",
            "qa_reviewer_severity": "Critical",
            "qa_override_reason": "Retain sample showed widespread discoloration across 3 batches.",
        },
    )
    assert ok_patch.status_code == 200
    reviewed = ok_patch.json()
    assert reviewed["risk_severity"] == "Major"  # Original preliminary assessment preserved!
    assert reviewed["qa_reviewer_severity"] == "Critical"
    assert reviewed["effective_severity"] == "Critical"
    assert reviewed["qa_review_status"] == "qa_overridden"

    # Verify atomic audit logs recorded the override
    with isolated_db() as db:
        logs = (
            db.query(ComplaintAuditLog)
            .filter(
                ComplaintAuditLog.complaint_id == uuid.UUID(cid),
                ComplaintAuditLog.actor == "qa_reviewer_unauthenticated",
            )
            .all()
        )
        changed_fields = {log.field_name for log in logs}
        assert changed_fields == {"qa_review_status", "qa_reviewer_severity", "qa_override_reason"}

    # 5. Unknown ID on PATCH /qa-review -> 404
    missing_patch = client.patch(
        f"/api/complaints/{uuid.uuid4()}/qa-review",
        json={"qa_review_status": "qa_reviewed"},
    )
    assert missing_patch.status_code == 404


def test_alembic_0002_upgrade_and_downgrade_fresh_and_existing_MOCKED_DB(tmp_path, monkeypatch):
    db_url = f"sqlite:///{tmp_path / 'p4_mig.db'}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)

    # Upgrade to 0001 first, insert an existing Phase 2 row, then upgrade to 0002 (head)
    command.upgrade(cfg, "0001_baseline_phase2")
    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO complaints (id, status, product_name, complaint_description) "
                "VALUES (:id, 'saved', 'Ibuprofen', 'Broken blister')"
            ),
            {"id": uuid.uuid4().hex},
        )
    engine.dispose()

    command.upgrade(cfg, "head")

    engine2 = create_engine(db_url)
    inspector = inspect(engine2)
    cols = {c["name"] for c in inspector.get_columns("complaints")}
    assert {"qa_assessment", "qa_review_status", "qa_reviewer_severity", "qa_override_reason"}.issubset(cols)
    with engine2.connect() as conn:
        row = conn.execute(text("SELECT product_name, qa_review_status FROM complaints")).fetchone()
        assert row[0] == "Ibuprofen"
        assert row[1] == "pending_qa_review"
    engine2.dispose()

    # Verify clean downgrade back to 0001 preserves existing row
    command.downgrade(cfg, "0001_baseline_phase2")
    engine3 = create_engine(db_url)
    cols_after_down = {c["name"] for c in inspect(engine3).get_columns("complaints")}
    assert "qa_assessment" not in cols_after_down
    with engine3.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM complaints")).scalar_one() == 1
    engine3.dispose()
