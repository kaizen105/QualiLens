import json
import uuid
from unittest.mock import MagicMock

import pytest

from app.api import routes
from app.db.session import get_db
from app.main import app
from tests.conftest import (
    make_blank_pdf_bytes,
    make_encrypted_pdf_bytes,
    make_text_pdf_bytes,
)


def test_message_does_not_open_db_session_MOCKED(client, monkeypatch):
    def fail_if_db_called():
        raise AssertionError("get_db must never be invoked by /api/complaints/message")

    app.dependency_overrides[get_db] = fail_if_db_called
    monkeypatch.setattr(
        routes.complaint_graph,
        "invoke",
        MagicMock(return_value={"product_name": "Amoxicillin", "chat_reply": "Extracted."}),
    )

    resp = client.post(
        "/api/complaints/message",
        data={"session_id": "sess-1", "text": "Amoxicillin complaint"},
    )
    assert resp.status_code == 200
    assert resp.json()["state"]["product_name"] == "Amoxicillin"


def test_message_empty_payload_returns_400_MOCKED(client):
    resp = client.post("/api/complaints/message", data={"session_id": "sess-1", "text": "   "})
    assert resp.status_code == 400
    assert resp.json()["detail"]["code"] == "INVALID_REQUEST"


def test_message_invalid_state_json_returns_400_MOCKED(client):
    resp = client.post(
        "/api/complaints/message",
        data={
            "session_id": "sess-1",
            "text": "Update batch",
            "current_state_json": "{not-valid-json",
        },
    )
    assert resp.status_code == 400
    assert resp.json()["detail"]["code"] == "INVALID_STATE_JSON"


def test_upload_oversized_file_returns_413_MOCKED(client, monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    oversized = b"%PDF-" + (b"A" * (1024 * 1024 + 100))

    resp = client.post(
        "/api/complaints/message",
        data={"session_id": "sess-1"},
        files={"file": ("big.pdf", oversized, "application/pdf")},
    )
    assert resp.status_code == 413
    assert resp.json()["detail"]["code"] == "FILE_TOO_LARGE"


def test_upload_wrong_type_returns_415_MOCKED(client):
    resp = client.post(
        "/api/complaints/message",
        data={"session_id": "sess-1"},
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert resp.status_code == 415
    assert resp.json()["detail"]["code"] == "UNSUPPORTED_MEDIA_TYPE"


def test_upload_fake_pdf_magic_bytes_returns_415_MOCKED(client):
    resp = client.post(
        "/api/complaints/message",
        data={"session_id": "sess-1"},
        files={"file": ("fake.pdf", b"NOT_A_PDF_HEADER_DATA", "application/pdf")},
    )
    assert resp.status_code == 415
    assert resp.json()["detail"]["code"] == "UNSUPPORTED_MEDIA_TYPE"


def test_upload_invalid_utf8_text_returns_400_MOCKED(client):
    resp = client.post(
        "/api/complaints/message",
        data={"session_id": "sess-1"},
        files={"file": ("bad.txt", b"\xff\xfe\xfd", "text/plain")},
    )
    assert resp.status_code == 400
    assert resp.json()["detail"]["code"] == "INVALID_FILE_CONTENT"


def test_upload_scanned_pdf_returns_422_MOCKED(client):
    blank_pdf = make_blank_pdf_bytes()
    resp = client.post(
        "/api/complaints/message",
        data={"session_id": "sess-1"},
        files={"file": ("scanned.pdf", blank_pdf, "application/pdf")},
    )
    assert resp.status_code == 422
    assert resp.json()["detail"]["code"] == "SCANNED_PDF_UNSUPPORTED"


def test_upload_encrypted_pdf_returns_422_MOCKED(client):
    encrypted_pdf = make_encrypted_pdf_bytes()
    resp = client.post(
        "/api/complaints/message",
        data={"session_id": "sess-1"},
        files={"file": ("locked.pdf", encrypted_pdf, "application/pdf")},
    )
    assert resp.status_code == 422
    assert resp.json()["detail"]["code"] == "PDF_ENCRYPTED"


def test_upload_corrupt_pdf_returns_422_MOCKED(client):
    corrupt_pdf = b"%PDF-1.4\n1 0 obj\n<< /corrupt >>\n%%EOF"
    resp = client.post(
        "/api/complaints/message",
        data={"session_id": "sess-1"},
        files={"file": ("corrupt.pdf", corrupt_pdf, "application/pdf")},
    )
    assert resp.status_code == 422
    assert resp.json()["detail"]["code"] == "PDF_CORRUPT"


def test_upload_valid_pdf_succeeds_MOCKED(client, monkeypatch):
    valid_pdf = make_text_pdf_bytes(
        "Complaint Report - Apollo Pharmacy. Product: Amoxicillin Capsules 500mg. "
        "Batch: AMX240602. Issue: Discoloured capsules found in 4 bottles."
    )
    monkeypatch.setattr(
        routes.complaint_graph,
        "invoke",
        MagicMock(
            return_value={
                "product_name": "Amoxicillin Capsules",
                "batch_lot_number": "AMX240602",
                "chat_reply": "Extracted complaint from PDF.",
                "telemetry": [{"node": "extract_document_node", "latency_ms": 10.0}],
            }
        ),
    )

    resp = client.post(
        "/api/complaints/message",
        data={"session_id": "sess-1"},
        files={"file": ("complaint.pdf", valid_pdf, "application/pdf")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["state"]["product_name"] == "Amoxicillin Capsules"
    assert body["chat_reply"] == "Extracted complaint from PDF."
    assert body["warnings"] == []
    assert "telemetry" not in body["state"]


@pytest.mark.parametrize(
    "error_code,expected_status",
    [
        ("LLM_UNAVAILABLE", 503),
        ("LLM_NOT_CONFIGURED", 503),
        ("LLM_RATE_LIMITED", 429),
        ("LLM_INVALID_RESPONSE", 502),
    ],
)
def test_message_maps_llm_errors_to_http_status_MOCKED(client, monkeypatch, error_code, expected_status):
    monkeypatch.setattr(
        routes.complaint_graph,
        "invoke",
        MagicMock(
            return_value={
                "error": {
                    "code": error_code,
                    "message": "AI service failed.",
                    "node": "extract_new_complaint_node",
                    "retryable": error_code != "LLM_NOT_CONFIGURED",
                },
                "chat_reply": "Unable to extract complaint details.",
            }
        ),
    )

    resp = client.post(
        "/api/complaints/message",
        data={"session_id": "sess-1", "text": "Apollo Pharmacy complaint"},
    )
    assert resp.status_code == expected_status
    detail = resp.json()["detail"]
    assert detail["code"] == error_code
    assert "processed your request" not in json.dumps(detail).lower()


def test_message_partial_failure_returns_200_with_warnings_MOCKED(client, monkeypatch):
    monkeypatch.setattr(
        routes.complaint_graph,
        "invoke",
        MagicMock(
            return_value={
                "product_name": "Amoxicillin Capsules",
                "risk_severity": "Unavailable",
                "warnings": ["Risk assessment unavailable due to an AI service error."],
                "chat_reply": "Complaint details were extracted, but the assistant summary could not be generated.",
            }
        ),
    )

    resp = client.post(
        "/api/complaints/message",
        data={"session_id": "sess-1", "text": "Apollo Pharmacy complaint"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["state"]["product_name"] == "Amoxicillin Capsules"
    assert body["state"]["risk_severity"] == "Unavailable"
    assert len(body["warnings"]) == 1


def test_save_complaint_db_error_hides_traceback_MOCKED(client):
    mock_db = MagicMock()
    mock_db.get.return_value = None
    mock_db.query.return_value.filter.return_value.first.return_value = None
    mock_db.commit.side_effect = RuntimeError("FATAL: password authentication failed for user postgres")

    def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db

    complaint_id = str(uuid.uuid4())
    resp = client.post(
        f"/api/complaints/{complaint_id}/save",
        json={
            "product_name": "Amoxicillin",
            "complaint_description": "Discoloured capsules reported.",
        },
    )
    assert resp.status_code == 500
    detail = resp.json()["detail"]
    assert detail["code"] == "INTERNAL_ERROR"
    assert "password" not in json.dumps(detail).lower()
    assert "traceback" not in json.dumps(detail).lower()


def test_health_and_root_support_get_and_head_MOCKED(client):
    assert client.get("/health").status_code == 200
    assert client.head("/health").status_code == 200
    assert client.get("/").status_code == 200
    assert client.head("/").status_code == 200
