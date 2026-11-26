import json
import logging
import os
from typing import Optional
from uuid import UUID

import pymupdf
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.graph.graph import complaint_graph
from app.graph.state import ComplaintState
from app.models.complaint import Complaint
from app.models.schemas import ComplaintRecordSchema

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/complaints", tags=["complaints"])

_CHUNK_SIZE = 64 * 1024  # 64 KiB
_ALLOWED_EXTENSIONS = (".pdf", ".txt", ".eml")

_ERROR_STATUS_MAP = {
    "LLM_RATE_LIMITED": 429,
    "LLM_INVALID_RESPONSE": 502,
    "LLM_NOT_CONFIGURED": 503,
    "LLM_UNAVAILABLE": 503,
}


def _error_detail(code: str, message: str, retryable: bool = False) -> dict:
    return {"code": code, "message": message, "retryable": retryable}


def _get_max_upload_bytes() -> int:
    try:
        mb = int(os.getenv("MAX_UPLOAD_MB", "10"))
    except ValueError:
        mb = 10
    return max(mb, 1) * 1024 * 1024


def _get_min_pdf_text_chars() -> int:
    try:
        return int(os.getenv("MIN_PDF_TEXT_CHARS", "50"))
    except ValueError:
        return 50


async def _read_upload_bounded(file: UploadFile, max_bytes: int) -> bytes:
    """Reads an UploadFile in chunks and aborts with 413 as soon as max_bytes is exceeded."""
    chunks: list[bytes] = []
    total_bytes = 0
    while True:
        chunk = await file.read(_CHUNK_SIZE)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > max_bytes:
            max_mb = max_bytes // (1024 * 1024)
            raise HTTPException(
                status_code=413,
                detail=_error_detail(
                    "FILE_TOO_LARGE",
                    f"Uploaded file exceeds the {max_mb} MB size limit.",
                ),
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    """
    Validates PDF magic bytes, checks encryption/corruption, extracts text via PyMuPDF,
    and rejects scanned/image-only PDFs below MIN_PDF_TEXT_CHARS.
    """
    if not pdf_bytes.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=415,
            detail=_error_detail(
                "UNSUPPORTED_MEDIA_TYPE",
                "File has .pdf extension but does not contain a valid PDF header.",
            ),
        )

    try:
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
            if doc.is_encrypted or doc.needs_pass:
                raise HTTPException(
                    status_code=422,
                    detail=_error_detail(
                        "PDF_ENCRYPTED",
                        "Encrypted or password-protected PDFs are not supported.",
                    ),
                )
            extracted_pages = [page.get_text() for page in doc]
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Corrupt or unreadable PDF upload: %s", exc)
        raise HTTPException(
            status_code=422,
            detail=_error_detail(
                "PDF_CORRUPT",
                "Uploaded PDF is corrupt or unreadable.",
            ),
        ) from exc

    extracted_text = "\n".join(extracted_pages)
    non_whitespace_count = len("".join(extracted_text.split()))
    if non_whitespace_count < _get_min_pdf_text_chars():
        raise HTTPException(
            status_code=422,
            detail=_error_detail(
                "SCANNED_PDF_UNSUPPORTED",
                "PDF contains insufficient extractable text (likely a scanned document). OCR is not supported.",
            ),
        )
    return extracted_text


def _extract_text_upload(file_bytes: bytes) -> str:
    """
    Decodes .txt or .eml uploads as plain UTF-8 text.
    Note: .eml files are treated as plain text only; full RFC 822/MIME email parsing is not implemented.
    """
    if b"\x00" in file_bytes:
        raise HTTPException(
            status_code=415,
            detail=_error_detail(
                "UNSUPPORTED_MEDIA_TYPE",
                "Binary content is not allowed for text uploads.",
            ),
        )
    try:
        decoded = file_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=400,
            detail=_error_detail(
                "INVALID_FILE_CONTENT",
                "Uploaded text file is not valid UTF-8.",
            ),
        ) from exc

    if not decoded.strip():
        raise HTTPException(
            status_code=400,
            detail=_error_detail(
                "INVALID_FILE_CONTENT",
                "Uploaded text file is empty.",
            ),
        )
    return decoded


@router.post("/message")
async def process_message(
    session_id: str = Form(...),
    text: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    current_state_json: Optional[str] = Form(None),
):
    """
    Primary ingestion endpoint for LangGraph execution.
    Accepts raw text or validated file payloads (.pdf, .txt, .eml as plain text)
    alongside the current form state. Does not open a database session.
    """
    raw_input = ""

    if file is not None:
        filename = (file.filename or "").strip().lower()
        if not filename.endswith(_ALLOWED_EXTENSIONS):
            raise HTTPException(
                status_code=415,
                detail=_error_detail(
                    "UNSUPPORTED_MEDIA_TYPE",
                    "Unsupported file type. Allowed extensions: .pdf, .txt, .eml.",
                ),
            )

        file_bytes = await _read_upload_bounded(file, _get_max_upload_bytes())
        if len(file_bytes) == 0:
            raise HTTPException(
                status_code=400,
                detail=_error_detail("INVALID_FILE_CONTENT", "Uploaded file is empty."),
            )

        if filename.endswith(".pdf"):
            extracted_text = _extract_pdf_text(file_bytes)
        else:
            # .txt and .eml (plain-text only; not full MIME/RFC 822 parsing)
            extracted_text = _extract_text_upload(file_bytes)

        raw_input = f"[FILE_CONTENT] {extracted_text}"
    elif text is not None and text.strip():
        raw_input = text
    else:
        raise HTTPException(
            status_code=400,
            detail=_error_detail(
                "INVALID_REQUEST",
                "Must provide either non-empty 'text' or 'file'.",
            ),
        )

    initial_state: ComplaintState = {"raw_input": raw_input}

    if current_state_json:
        try:
            passed_state = json.loads(current_state_json)
        except json.JSONDecodeError as exc:
            raise HTTPException(
                status_code=400,
                detail=_error_detail(
                    "INVALID_STATE_JSON",
                    "Invalid JSON in 'current_state_json'.",
                ),
            ) from exc

        if not isinstance(passed_state, dict):
            raise HTTPException(
                status_code=400,
                detail=_error_detail(
                    "INVALID_STATE_JSON",
                    "'current_state_json' must be a JSON object.",
                ),
            )
        for k, v in passed_state.items():
            if v is not None:
                initial_state[k] = v

    try:
        final_state = complaint_graph.invoke(initial_state)
    except Exception:
        logger.exception("Unhandled error during LangGraph execution for session %s", session_id)
        raise HTTPException(
            status_code=500,
            detail=_error_detail("INTERNAL_ERROR", "Internal AI processing error."),
        )

    pipeline_error = final_state.pop("error", None)
    telemetry = final_state.pop("telemetry", None)
    if telemetry:
        logger.info("Pipeline telemetry for session %s: %s", session_id, telemetry)

    if pipeline_error:
        code = pipeline_error.get("code", "INTERNAL_ERROR")
        status_code = _ERROR_STATUS_MAP.get(code, 500)
        raise HTTPException(
            status_code=status_code,
            detail=_error_detail(
                code,
                pipeline_error.get("message", "AI processing failed."),
                bool(pipeline_error.get("retryable", False)),
            ),
        )

    for internal_key in ("_delta", "raw_input", "input_type"):
        final_state.pop(internal_key, None)

    chat_reply = final_state.pop("chat_reply", None)
    warnings = final_state.pop("warnings", None) or []

    return {
        "state": final_state,
        "chat_reply": chat_reply,
        "warnings": warnings,
    }


@router.post("/{complaint_id}/save", response_model=ComplaintRecordSchema)
async def save_complaint(complaint_id: UUID, complaint_data: dict, db: Session = Depends(get_db)):
    db_complaint = Complaint(
        id=complaint_id,
        **{k: v for k, v in complaint_data.items() if hasattr(Complaint, k) and k != "id"},
    )
    db_complaint.status = "saved"

    db.add(db_complaint)
    try:
        db.commit()
        db.refresh(db_complaint)
    except Exception:
        db.rollback()
        logger.exception("Failed to save complaint %s", complaint_id)
        raise HTTPException(
            status_code=500,
            detail=_error_detail("DATABASE_ERROR", "Failed to save complaint record."),
        )

    return db_complaint


@router.get("/{complaint_id}", response_model=ComplaintRecordSchema)
async def get_complaint(complaint_id: UUID, db: Session = Depends(get_db)):
    mock_response = ComplaintRecordSchema(id=complaint_id, status="saved")
    return mock_response
