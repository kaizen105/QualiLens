import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.session import get_db
from app.main import app
from app.models.complaint import Base, Complaint, ComplaintAuditLog
from app.services.dedup import compute_dedup_hash


@pytest.fixture
def sqlite_db(tmp_path):
    db_path = tmp_path / "phase2_test.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestingSessionLocal
    app.dependency_overrides.clear()
    engine.dispose()


def _sample_payload(**overrides):
    base = {
        "complaint_source": "Email",
        "customer_name": "Apollo Pharmacy",
        "product_name": "Amoxicillin Capsules",
        "product_strength_grade": "500mg",
        "batch_lot_number": "AMX240602",
        "manufacturing_date": "2026-03-01",
        "expiry_date": "2028-02-01",
        "quantity_affected": 4,
        "quantity_unit": "bottles",
        "complaint_type": "Product Defect - Discoloration",
        "complaint_date": "2026-08-11",
        "complaint_description": "Discoloured capsules found in 4 bottles.",
        "risk_severity": "Major",
        "recommended_action": "Quarantine batch and investigate",
        "risk_rationale": "Potential stability issue.",
        "completeness_check": {
            "is_complete": True,
            "missing_fields": [],
            "note": "Complete record.",
        },
    }
    base.update(overrides)
    return base


def test_save_complaint_valid_persists_and_returns_200_MOCKED_DB(client, sqlite_db):
    cid = str(uuid.uuid4())
    payload = _sample_payload(status="draft", id=str(uuid.uuid4()), extra_client_field="ignored")

    resp = client.post(f"/api/complaints/{cid}/save", json=payload)

    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == cid
    assert body["status"] == "saved"
    assert body["dedup_hash"] is not None
    assert body["product_name"] == "Amoxicillin Capsules"
    assert body["date_warnings"] is None


def test_save_complaint_missing_required_fields_returns_422_MOCKED_DB(client, sqlite_db):
    cid = str(uuid.uuid4())
    resp1 = client.post(f"/api/complaints/{cid}/save", json={"product_name": "   ", "complaint_description": "Issue"})
    assert resp1.status_code == 422

    resp2 = client.post(f"/api/complaints/{cid}/save", json={"product_name": "Amoxicillin"})
    assert resp2.status_code == 422

    resp3 = client.post(
        f"/api/complaints/{cid}/save",
        json=_sample_payload(quantity_affected=-5),
    )
    assert resp3.status_code == 422


def test_save_complaint_month_level_dates_preserved_without_inventing_day_MOCKED_DB(client, sqlite_db):
    cid = str(uuid.uuid4())
    payload = _sample_payload(
        manufacturing_date="March 2026",
        expiry_date="02/2028",
        complaint_date="2026-08-11",
    )

    resp = client.post(f"/api/complaints/{cid}/save", json=payload)

    assert resp.status_code == 200
    body = resp.json()
    assert body["manufacturing_date"] == "2026-03"
    assert body["expiry_date"] == "2028-02"
    assert body["complaint_date"] == "2026-08-11"
    assert body["date_warnings"] is None


def test_save_complaint_unparseable_date_text_preserved_and_flagged_MOCKED_DB(client, sqlite_db):
    cid = str(uuid.uuid4())
    payload = _sample_payload(
        manufacturing_date="Q1 2026 approx",
        expiry_date="2028-02-30",
        complaint_date="unknown date",
    )

    resp = client.post(f"/api/complaints/{cid}/save", json=payload)

    assert resp.status_code == 200
    body = resp.json()
    assert body["manufacturing_date"] == "Q1 2026 approx"
    assert body["expiry_date"] == "2028-02-30"
    assert body["complaint_date"] == "unknown date"
    assert set(body["date_warnings"].keys()) == {"manufacturing_date", "expiry_date", "complaint_date"}


def test_save_complaint_same_id_identical_payload_is_idempotent_200_MOCKED_DB(client, sqlite_db):
    cid = str(uuid.uuid4())
    payload1 = _sample_payload(manufacturing_date="March 2026")
    payload2 = _sample_payload(manufacturing_date="2026-03", product_name="  Amoxicillin   Capsules ")

    resp1 = client.post(f"/api/complaints/{cid}/save", json=payload1)
    assert resp1.status_code == 200

    resp2 = client.post(f"/api/complaints/{cid}/save", json=payload2)
    assert resp2.status_code == 200
    assert resp2.json()["id"] == cid

    with sqlite_db() as db:
        assert db.query(Complaint).count() == 1


def test_save_complaint_same_id_different_payload_returns_409_MOCKED_DB(client, sqlite_db):
    cid = str(uuid.uuid4())
    resp1 = client.post(f"/api/complaints/{cid}/save", json=_sample_payload())
    assert resp1.status_code == 200

    resp2 = client.post(
        f"/api/complaints/{cid}/save",
        json=_sample_payload(quantity_affected=99),
    )
    assert resp2.status_code == 409
    detail = resp2.json()["detail"]
    assert detail["code"] == "COMPLAINT_ID_CONFLICT"
    assert detail["existing_complaint_id"] == cid


def test_save_complaint_different_id_duplicate_hash_returns_409_MOCKED_DB(client, sqlite_db):
    cid1 = str(uuid.uuid4())
    cid2 = str(uuid.uuid4())

    resp1 = client.post(f"/api/complaints/{cid1}/save", json=_sample_payload())
    assert resp1.status_code == 200

    # Differing only in whitespace/case -> identical dedup_hash
    resp2 = client.post(
        f"/api/complaints/{cid2}/save",
        json=_sample_payload(
            product_name="amoxicillin capsules",
            batch_lot_number=" amx240602 ",
            customer_name="apollo pharmacy",
        ),
    )
    assert resp2.status_code == 409
    detail = resp2.json()["detail"]
    assert detail["code"] == "DUPLICATE_COMPLAINT"
    assert detail["existing_complaint_id"] == cid1


def test_dedup_distinguishes_customer_name_vs_complaint_source_and_missing_anchors_MOCKED_DB(client, sqlite_db):
    # 1. customer_name vs complaint_source in separate slots must NOT collide
    r1 = client.post(
        f"/api/complaints/{uuid.uuid4()}/save",
        json=_sample_payload(customer_name="Apollo", complaint_source=None),
    )
    r2 = client.post(
        f"/api/complaints/{uuid.uuid4()}/save",
        json=_sample_payload(customer_name=None, complaint_source="Apollo"),
    )
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["dedup_hash"] != r2.json()["dedup_hash"]

    # 2. Similar-but-distinct batch_lot_number must NOT collide
    r3 = client.post(
        f"/api/complaints/{uuid.uuid4()}/save",
        json=_sample_payload(batch_lot_number="AMX240603"),
    )
    assert r3.status_code == 200

    # 3. Missing BOTH batch_lot_number and complaint_date -> conservative None hash (both allowed)
    r4 = client.post(
        f"/api/complaints/{uuid.uuid4()}/save",
        json=_sample_payload(batch_lot_number=None, complaint_date=None),
    )
    r5 = client.post(
        f"/api/complaints/{uuid.uuid4()}/save",
        json=_sample_payload(batch_lot_number=None, complaint_date=None),
    )
    assert r4.status_code == 200
    assert r5.status_code == 200
    assert r4.json()["dedup_hash"] is None
    assert r5.json()["dedup_hash"] is None

    assert compute_dedup_hash(
        product_name="Amoxicillin",
        batch_lot_number=None,
        customer_name=None,
        complaint_source=None,
        complaint_date="2026-08-11",
        complaint_description="Broken seal",
    ) is None


def test_get_complaint_by_id_returns_record_and_404_when_missing_MOCKED_DB(client, sqlite_db):
    cid = str(uuid.uuid4())
    assert client.post(f"/api/complaints/{cid}/save", json=_sample_payload()).status_code == 200

    found = client.get(f"/api/complaints/{cid}")
    assert found.status_code == 200
    assert found.json()["id"] == cid
    assert found.json()["product_name"] == "Amoxicillin Capsules"

    missing = client.get(f"/api/complaints/{uuid.uuid4()}")
    assert missing.status_code == 404
    assert missing.json()["detail"]["code"] == "COMPLAINT_NOT_FOUND"


def test_list_complaints_pagination_limits_and_ordering_MOCKED_DB(client, sqlite_db):
    with sqlite_db() as db:
        base_time = datetime(2026, 8, 1, 12, 0, 0)
        for i in range(30):
            db.add(
                Complaint(
                    id=uuid.uuid4(),
                    created_at=base_time + timedelta(minutes=i),
                    updated_at=base_time + timedelta(minutes=i),
                    status="saved",
                    product_name=f"Product {i:02d}",
                    batch_lot_number=f"LOT-{i:02d}",
                    complaint_description=f"Issue {i}",
                )
            )
        db.commit()

    # Default limit=25
    res = client.get("/api/complaints")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 30
    assert body["limit"] == 25
    assert body["offset"] == 0
    assert len(body["items"]) == 25
    assert body["items"][0]["product_name"] == "Product 29"

    # Second page
    res_p2 = client.get("/api/complaints?limit=10&offset=25")
    assert res_p2.status_code == 200
    assert len(res_p2.json()["items"]) == 5

    # Max limit > 100 rejected
    res_over = client.get("/api/complaints?limit=101")
    assert res_over.status_code == 422


def test_list_complaints_search_and_status_filter_MOCKED_DB(client, sqlite_db):
    with sqlite_db() as db:
        db.add(
            Complaint(
                id=uuid.uuid4(),
                status="saved",
                product_name="Amoxicillin Capsules",
                batch_lot_number="AMX-100",
                complaint_description="Discoloured",
            )
        )
        db.add(
            Complaint(
                id=uuid.uuid4(),
                status="draft",
                product_name="Ibuprofen Tablets",
                batch_lot_number="IBU-200",
                complaint_description="Cracked blister",
            )
        )
        db.commit()

    res_q_prod = client.get("/api/complaints?q=amox")
    assert res_q_prod.status_code == 200
    assert res_q_prod.json()["total"] == 1
    assert res_q_prod.json()["items"][0]["batch_lot_number"] == "AMX-100"

    res_q_batch = client.get("/api/complaints?q=ibu-200")
    assert res_q_batch.status_code == 200
    assert res_q_batch.json()["total"] == 1

    res_status = client.get("/api/complaints?status=draft")
    assert res_status.status_code == 200
    assert res_status.json()["total"] == 1
    assert res_status.json()["items"][0]["product_name"] == "Ibuprofen Tablets"


def test_save_complaint_rolls_back_on_commit_failure_MOCKED_DB(client, sqlite_db, monkeypatch):
    cid = str(uuid.uuid4())

    with sqlite_db() as db:
        original_commit = db.commit

        def failing_commit():
            raise RuntimeError("Simulated DB commit failure")

        def override_failing_db():
            db_session = sqlite_db()
            monkeypatch.setattr(db_session, "commit", failing_commit)
            try:
                yield db_session
            finally:
                db_session.close()

        app.dependency_overrides[get_db] = override_failing_db
        resp = client.post(f"/api/complaints/{cid}/save", json=_sample_payload())
        assert resp.status_code == 500
        assert resp.json()["detail"]["code"] == "INTERNAL_ERROR"
        assert "Simulated DB commit failure" not in str(resp.json())

        # Verify rollback left 0 rows in both tables
        assert db.query(Complaint).count() == 0
        assert db.query(ComplaintAuditLog).count() == 0
        assert original_commit is not None


def test_save_complaint_creates_atomic_audit_logs_MOCKED_DB(client, sqlite_db):
    cid = str(uuid.uuid4())
    resp = client.post(f"/api/complaints/{cid}/save", json=_sample_payload())
    assert resp.status_code == 200

    audit_resp = client.get(f"/api/complaints/{cid}/audit")
    assert audit_resp.status_code == 200
    logs = audit_resp.json()
    field_map = {entry["field_name"]: entry for entry in logs}

    assert "status" in field_map
    assert field_map["status"]["old_value"] is None
    assert field_map["status"]["new_value"] == "saved"
    assert field_map["status"]["actor"] == "system"
    assert field_map["product_name"]["new_value"] == "Amoxicillin Capsules"
    assert field_map["batch_lot_number"]["new_value"] == "AMX240602"


def test_save_complaint_db_connection_error_returns_503_MOCKED_DB(client):
    from unittest.mock import MagicMock
    from sqlalchemy.exc import OperationalError

    mock_db = MagicMock()
    mock_db.get.side_effect = OperationalError("SELECT 1", {}, Exception("connection refused"))

    def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db
    resp = client.post(f"/api/complaints/{uuid.uuid4()}/save", json=_sample_payload())
    assert resp.status_code == 503
    assert resp.json()["detail"]["code"] == "DATABASE_UNAVAILABLE"
    assert resp.json()["detail"]["retryable"] is True


def test_cors_preflight_allows_patch_for_qa_review_MOCKED(client):
    resp = client.options(
        f"/api/complaints/{uuid.uuid4()}/qa-review",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "Content-Type",
        },
    )
    assert resp.status_code == 200
    allow_methods = resp.headers.get("access-control-allow-methods", "")
    assert "PATCH" in allow_methods


def test_list_complaints_filters_by_effective_severity_qa_status_and_synthetic_MOCKED_DB(client, sqlite_db):
    base_time = datetime(2026, 8, 2, 10, 0, 0)
    with sqlite_db() as db:
        rows = [
            # Real complaint: preliminary Major, overridden to Critical -> effective Critical
            Complaint(
                id=uuid.uuid4(),
                created_at=base_time + timedelta(minutes=1),
                updated_at=base_time + timedelta(minutes=1),
                status="saved",
                product_name="Sterile Vial A",
                batch_lot_number="LOT-REAL-1",
                complaint_description="Cracked glass vial neck.",
                risk_severity="Major",
                qa_review_status="qa_overridden",
                qa_reviewer_severity="Critical",
                qa_override_reason="Broken glass requires critical containment.",
                is_synthetic=False,
            ),
            # Real complaint: preliminary Critical, pending QA review
            Complaint(
                id=uuid.uuid4(),
                created_at=base_time + timedelta(minutes=2),
                updated_at=base_time + timedelta(minutes=2),
                status="saved",
                product_name="Vial B",
                batch_lot_number="LOT-REAL-2",
                complaint_description="Microbial contamination reported.",
                risk_severity="Critical",
                qa_review_status="pending_qa_review",
                is_synthetic=False,
            ),
            # Synthetic complaint: preliminary Minor, qa_reviewed
            Complaint(
                id=uuid.uuid4(),
                created_at=base_time + timedelta(minutes=3),
                updated_at=base_time + timedelta(minutes=3),
                status="saved",
                product_name="Demo Capsule",
                batch_lot_number="SYN-LOT-1",
                complaint_description="Minor carton scuff.",
                risk_severity="Minor",
                qa_review_status="qa_reviewed",
                is_synthetic=True,
                synthetic_record_id="SYN-42-000999",
            ),
            # Synthetic complaint: preliminary Critical, pending QA review
            Complaint(
                id=uuid.uuid4(),
                created_at=base_time + timedelta(minutes=4),
                updated_at=base_time + timedelta(minutes=4),
                status="saved",
                product_name="Demo Vial",
                batch_lot_number="SYN-LOT-2",
                complaint_description="Foreign particulate in demo record.",
                risk_severity="Critical",
                qa_review_status="pending_qa_review",
                is_synthetic=True,
                synthetic_record_id="SYN-42-001000",
            ),
        ]
        for r in rows:
            db.add(r)
        db.commit()

    # Filter effective severity=Critical -> hits overridden Major->Critical + both native Critical (3 total)
    res_crit = client.get("/api/complaints?severity=Critical&limit=2&offset=0")
    assert res_crit.status_code == 200
    body_crit = res_crit.json()
    assert body_crit["total"] == 3
    assert len(body_crit["items"]) == 2
    assert all(item["effective_severity"] == "Critical" for item in body_crit["items"])

    # Filter out original Minor overridden check: Major should return 0 because LOT-REAL-1 effective severity is Critical
    res_major = client.get("/api/complaints?severity=Major")
    assert res_major.status_code == 200
    assert res_major.json()["total"] == 0

    # Combine effective severity + is_synthetic=false + qa_review_status=qa_overridden
    res_real_overridden = client.get(
        "/api/complaints?severity=Critical&is_synthetic=false&qa_review_status=qa_overridden"
    )
    assert res_real_overridden.status_code == 200
    b_ro = res_real_overridden.json()
    assert b_ro["total"] == 1
    assert b_ro["items"][0]["batch_lot_number"] == "LOT-REAL-1"
    assert b_ro["items"][0]["is_synthetic"] is False

    # Search by synthetic_record_id via `q`
    res_syn_q = client.get("/api/complaints?q=SYN-42-000999&is_synthetic=true")
    assert res_syn_q.status_code == 200
    assert res_syn_q.json()["total"] == 1
    assert res_syn_q.json()["items"][0]["synthetic_record_id"] == "SYN-42-000999"
