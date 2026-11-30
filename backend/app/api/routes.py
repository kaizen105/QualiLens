import json
import logging
import os
from typing import List, Literal, Optional
from uuid import UUID

import pymupdf
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.graph.graph import complaint_graph
from app.graph.state import ComplaintState
from app.models.complaint import Complaint, ComplaintAuditLog
from app.models.schemas import (
    ComplaintAuditLogResponse,
    ComplaintCreate,
    ComplaintListResponse,
    ComplaintResponse,
    QAReviewUpdate,
    SemanticSearchRequest,
    SemanticSearchResponse,
)
from app.services.dedup import build_normalized_payload_snapshot, compute_dedup_hash
from app.services.retrieval import search_similar_complaints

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


def _error_detail(code: str, message: str, retryable: bool = False, **extra) -> dict:
    payload = {"code": code, "message": message, "retryable": retryable}
    payload.update(extra)
    return payload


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

    extracted_text_raw = "\n".join(extracted_pages)
    non_whitespace_count = len("".join(extracted_text_raw.split()))
    if non_whitespace_count < _get_min_pdf_text_chars():
        raise HTTPException(
            status_code=422,
            detail=_error_detail(
                "SCANNED_PDF_UNSUPPORTED",
                "PDF contains insufficient extractable text (likely a scanned document). OCR is not supported.",
            ),
        )
    return "\n".join(
        f"[PAGE {page_num}]\n{page_text}"
        for page_num, page_text in enumerate(extracted_pages, start=1)
    )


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


def _orm_to_snapshot_dict(record: Complaint) -> dict:
    return {
        "complaint_source": record.complaint_source,
        "customer_name": record.customer_name,
        "product_name": record.product_name,
        "product_strength_grade": record.product_strength_grade,
        "batch_lot_number": record.batch_lot_number,
        "manufacturing_date": record.manufacturing_date,
        "expiry_date": record.expiry_date,
        "quantity_affected": record.quantity_affected,
        "quantity_unit": record.quantity_unit,
        "complaint_type": record.complaint_type,
        "complaint_date": record.complaint_date,
        "complaint_description": record.complaint_description,
        "initial_severity": record.initial_severity,
        "priority": record.priority,
        "risk_severity": record.risk_severity,
        "recommended_action": record.recommended_action,
        "risk_rationale": record.risk_rationale,
        "completeness_check": record.completeness_check,
        "qa_assessment": record.qa_assessment,
        "qa_review_status": record.qa_review_status,
        "qa_reviewer_severity": record.qa_reviewer_severity,
        "qa_override_reason": record.qa_override_reason,
    }


def _serialize_audit_value(value) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True)
    return str(value)


@router.post("/{complaint_id}/save", response_model=ComplaintResponse)
def save_complaint(
    complaint_id: UUID,
    complaint_data: ComplaintCreate,
    db: Session = Depends(get_db),
):
    """
    Validates and persists a complaint record atomically with initial audit log entries.
    Supports idempotent retries (same ID + identical normalized payload -> 200) and
    rejects same-ID payload conflicts or cross-ID duplicates with 409.
    """
    payload_dict = complaint_data.model_dump()

    try:
        existing_by_id = db.get(Complaint, complaint_id)
    except OperationalError:
        logger.exception("Database unavailable while checking complaint %s", complaint_id)
        raise HTTPException(
            status_code=503,
            detail=_error_detail(
                "DATABASE_UNAVAILABLE",
                "Database is temporarily unavailable.",
                retryable=True,
            ),
        )

    if existing_by_id is not None:
        incoming_snapshot = build_normalized_payload_snapshot(payload_dict)
        existing_snapshot = build_normalized_payload_snapshot(_orm_to_snapshot_dict(existing_by_id))
        if incoming_snapshot == existing_snapshot:
            return existing_by_id
        raise HTTPException(
            status_code=409,
            detail=_error_detail(
                "COMPLAINT_ID_CONFLICT",
                "A complaint with this ID already exists with a different payload.",
                existing_complaint_id=str(existing_by_id.id),
            ),
        )

    dedup_hash = compute_dedup_hash(
        product_name=complaint_data.product_name,
        batch_lot_number=complaint_data.batch_lot_number,
        customer_name=complaint_data.customer_name,
        complaint_source=complaint_data.complaint_source,
        complaint_date=complaint_data.complaint_date,
        complaint_description=complaint_data.complaint_description,
    )

    if dedup_hash is not None:
        try:
            duplicate = db.query(Complaint).filter(Complaint.dedup_hash == dedup_hash).first()
        except OperationalError:
            logger.exception("Database unavailable during duplicate check for %s", complaint_id)
            raise HTTPException(
                status_code=503,
                detail=_error_detail(
                    "DATABASE_UNAVAILABLE",
                    "Database is temporarily unavailable.",
                    retryable=True,
                ),
            )
        if duplicate is not None:
            raise HTTPException(
                status_code=409,
                detail=_error_detail(
                    "DUPLICATE_COMPLAINT",
                    "A matching complaint record already exists.",
                    existing_complaint_id=str(duplicate.id),
                ),
            )

    db_complaint = Complaint(
        id=complaint_id,
        status="saved",
        dedup_hash=dedup_hash,
        date_warnings=complaint_data.date_warnings,
        **payload_dict,
    )
    db.add(db_complaint)

    # Atomic system-level record-creation audit events (actor='system')
    db.add(
        ComplaintAuditLog(
            complaint_id=complaint_id,
            field_name="status",
            old_value=None,
            new_value="saved",
            actor="system",
        )
    )
    for field_name, field_val in payload_dict.items():
        if field_val is not None:
            db.add(
                ComplaintAuditLog(
                    complaint_id=complaint_id,
                    field_name=field_name,
                    old_value=None,
                    new_value=_serialize_audit_value(field_val),
                    actor="system",
                )
            )
    if complaint_data.date_warnings:
        db.add(
            ComplaintAuditLog(
                complaint_id=complaint_id,
                field_name="date_warnings",
                old_value=None,
                new_value=_serialize_audit_value(complaint_data.date_warnings),
                actor="system",
            )
        )

    try:
        db.commit()
        db.refresh(db_complaint)
    except IntegrityError:
        db.rollback()
        if dedup_hash is not None:
            existing_dup = db.query(Complaint).filter(Complaint.dedup_hash == dedup_hash).first()
            if existing_dup is not None:
                raise HTTPException(
                    status_code=409,
                    detail=_error_detail(
                        "DUPLICATE_COMPLAINT",
                        "A matching complaint record already exists.",
                        existing_complaint_id=str(existing_dup.id),
                    ),
                )
        logger.exception("Integrity error saving complaint %s", complaint_id)
        raise HTTPException(
            status_code=409,
            detail=_error_detail(
                "COMPLAINT_ID_CONFLICT",
                "Complaint could not be saved due to a uniqueness conflict.",
            ),
        )
    except OperationalError:
        db.rollback()
        logger.exception("Database connection lost while committing complaint %s", complaint_id)
        raise HTTPException(
            status_code=503,
            detail=_error_detail(
                "DATABASE_UNAVAILABLE",
                "Database is temporarily unavailable.",
                retryable=True,
            ),
        )
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to save complaint %s", complaint_id)
        raise HTTPException(
            status_code=500,
            detail=_error_detail("DATABASE_ERROR", "Failed to save complaint record."),
        )
    except Exception:
        db.rollback()
        logger.exception("Unexpected error saving complaint %s", complaint_id)
        raise HTTPException(
            status_code=500,
            detail=_error_detail("INTERNAL_ERROR", "An unexpected error occurred while saving."),
        )

    return db_complaint


@router.patch("/{complaint_id}/qa-review", response_model=ComplaintResponse)
def update_qa_review(
    complaint_id: UUID,
    review_data: QAReviewUpdate,
    db: Session = Depends(get_db),
):
    """
    Dedicated human QA review / severity override endpoint.
    Preserves the original preliminary AI/deterministic risk_severity and qa_assessment,
    updates reviewer fields, and records atomic audit log entries (unauthenticated placeholder actor).
    """
    try:
        complaint = db.get(Complaint, complaint_id)
    except OperationalError:
        logger.exception("Database unavailable fetching complaint %s for QA review", complaint_id)
        raise HTTPException(
            status_code=503,
            detail=_error_detail(
                "DATABASE_UNAVAILABLE",
                "Database is temporarily unavailable.",
                retryable=True,
            ),
        )

    if complaint is None:
        raise HTTPException(
            status_code=404,
            detail=_error_detail("COMPLAINT_NOT_FOUND", "Complaint record not found."),
        )

    updates = {
        "qa_review_status": review_data.qa_review_status,
        "qa_reviewer_severity": review_data.qa_reviewer_severity,
        "qa_override_reason": review_data.qa_override_reason,
    }

    for field_name, new_val in updates.items():
        old_val = getattr(complaint, field_name)
        if old_val != new_val:
            setattr(complaint, field_name, new_val)
            db.add(
                ComplaintAuditLog(
                    complaint_id=complaint_id,
                    field_name=field_name,
                    old_value=_serialize_audit_value(old_val) if old_val is not None else None,
                    new_value=_serialize_audit_value(new_val) if new_val is not None else None,
                    actor="qa_reviewer_unauthenticated",
                )
            )

    try:
        db.commit()
        db.refresh(complaint)
    except OperationalError:
        db.rollback()
        logger.exception("Database connection lost updating QA review for %s", complaint_id)
        raise HTTPException(
            status_code=503,
            detail=_error_detail(
                "DATABASE_UNAVAILABLE",
                "Database is temporarily unavailable.",
                retryable=True,
            ),
        )
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Database error updating QA review for %s", complaint_id)
        raise HTTPException(
            status_code=500,
            detail=_error_detail("DATABASE_ERROR", "Failed to update QA review."),
        )

    return complaint


@router.get("", response_model=ComplaintListResponse)
def list_complaints(
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    q: Optional[str] = Query(None, max_length=200),
    status: Optional[Literal["draft", "saved"]] = Query(None),
    severity: Optional[Literal["Minor", "Major", "Critical", "Unavailable"]] = Query(None),
    qa_review_status: Optional[Literal["pending_qa_review", "qa_reviewed", "qa_overridden"]] = Query(None),
    is_synthetic: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
):
    """
    Lists persisted complaints with server-side pagination and filtering by product/batch/synthetic ID,
    lifecycle status, effective severity, QA review status, and synthetic flag.
    """
    try:
        query = db.query(Complaint)
        if status is not None:
            query = query.filter(Complaint.status == status)
        if severity is not None:
            effective_expr = func.coalesce(Complaint.qa_reviewer_severity, Complaint.risk_severity)
            query = query.filter(effective_expr == severity)
        if qa_review_status is not None:
            query = query.filter(Complaint.qa_review_status == qa_review_status)
        if is_synthetic is not None:
            query = query.filter(Complaint.is_synthetic.is_(is_synthetic))
        if q and q.strip():
            escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            query = query.filter(
                or_(
                    Complaint.product_name.ilike(pattern, escape="\\"),
                    Complaint.batch_lot_number.ilike(pattern, escape="\\"),
                    Complaint.synthetic_record_id.ilike(pattern, escape="\\"),
                )
            )
        total = query.count()
        items = (
            query.order_by(Complaint.created_at.desc(), Complaint.id.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return ComplaintListResponse(items=items, total=total, limit=limit, offset=offset)
    except OperationalError:
        logger.exception("Database unavailable during complaint listing")
        raise HTTPException(
            status_code=503,
            detail=_error_detail(
                "DATABASE_UNAVAILABLE",
                "Database is temporarily unavailable.",
                retryable=True,
            ),
        )


@router.post("/search/semantic", response_model=SemanticSearchResponse)
def semantic_search_complaints(
    request: SemanticSearchRequest,
    db: Session = Depends(get_db),
):
    """
    Semantic similarity retrieval across complaint_embeddings, explicitly filtered
    by (model_name, model_version) so incompatible embeddings are never mixed.
    """
    try:
        results, model_name, model_version, dim, latency_ms = search_similar_complaints(
            db=db,
            query=request.query,
            top_k=request.top_k,
            model_name=request.model_name,
            model_version=request.model_version,
            product_name=request.product_name,
            batch_lot_number=request.batch_lot_number,
            status=request.status,
            include_synthetic=request.include_synthetic,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=_error_detail("INVALID_SEARCH_QUERY", str(exc)),
        ) from exc
    except OperationalError:
        logger.exception("Database unavailable during semantic search")
        raise HTTPException(
            status_code=503,
            detail=_error_detail(
                "DATABASE_UNAVAILABLE",
                "Database is temporarily unavailable.",
                retryable=True,
            ),
        )
    except Exception as exc:
        logger.exception("Semantic search failed unexpectedly")
        raise HTTPException(
            status_code=503,
            detail=_error_detail(
                "SEMANTIC_SEARCH_UNAVAILABLE",
                "Semantic search embedding service is temporarily unavailable.",
                retryable=True,
            ),
        ) from exc

    return SemanticSearchResponse(
        results=results,
        total_returned=len(results),
        model_name=model_name,
        model_version=model_version,
        vector_dimension=dim,
        latency_ms=latency_ms,
    )


@router.get("/{complaint_id}", response_model=ComplaintResponse)
def get_complaint(complaint_id: UUID, db: Session = Depends(get_db)):
    """Retrieves a persisted complaint by ID, or returns 404 if not found."""
    try:
        complaint = db.get(Complaint, complaint_id)
    except OperationalError:
        logger.exception("Database unavailable fetching complaint %s", complaint_id)
        raise HTTPException(
            status_code=503,
            detail=_error_detail(
                "DATABASE_UNAVAILABLE",
                "Database is temporarily unavailable.",
                retryable=True,
            ),
        )

    if complaint is None:
        raise HTTPException(
            status_code=404,
            detail=_error_detail("COMPLAINT_NOT_FOUND", "Complaint record not found."),
        )
    return complaint


@router.get("/{complaint_id}/audit", response_model=List[ComplaintAuditLogResponse])
def get_complaint_audit_logs(complaint_id: UUID, db: Session = Depends(get_db)):
    """Returns append-only system record-creation/change audit entries for a complaint."""
    try:
        complaint = db.get(Complaint, complaint_id)
        if complaint is None:
            raise HTTPException(
                status_code=404,
                detail=_error_detail("COMPLAINT_NOT_FOUND", "Complaint record not found."),
            )
        return (
            db.query(ComplaintAuditLog)
            .filter(ComplaintAuditLog.complaint_id == complaint_id)
            .order_by(ComplaintAuditLog.changed_at.asc(), ComplaintAuditLog.id.asc())
            .all()
        )
    except OperationalError:
        logger.exception("Database unavailable fetching audit logs for %s", complaint_id)
        raise HTTPException(
            status_code=503,
            detail=_error_detail(
                "DATABASE_UNAVAILABLE",
                "Database is temporarily unavailable.",
                retryable=True,
            ),
        )
