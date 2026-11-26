# Phase 2 Plan: Data Contract, Persistence, Retrieval, Deduplication & Audit History

**Status:** PLAN ONLY — Awaiting approval before any code, config, or migration changes.  
**Goal:** Replace the unvalidated `save_complaint` dict handler and mocked `GET` endpoint with a strict Pydantic data contract, Alembic-managed migrations, deterministic deduplication, paginated retrieval/search, and an append-only audit log table—without breaking the existing frontend.

---

## 1. Current State (Code Inspection)

### A. SQLAlchemy Models and Database Configuration
- **Model (`backend/app/models/complaint.py:8-69`):** `Complaint(Base)` maps to `__tablename__ = "complaints"` (`line 21`):
  - Meta: `id` (`UUID(as_uuid=True)`, PK, `default=uuid.uuid4`, `line 25`), `created_at` (`DateTime`, `default=datetime.utcnow`, `line 27`), `updated_at` (`DateTime`, `default=datetime.utcnow`, `onupdate=datetime.utcnow`, `line 28`), `status` (`String`, `default="draft"`, `nullable=False`, `line 30`).
  - Origin/Customer (`lines 34-35`): `complaint_source`, `customer_name` (`String`, `nullable=True`).
  - Product/Batch (`lines 38-47`): `product_name`, `product_strength_grade`, `batch_lot_number` (`String`, `nullable=True`), `manufacturing_date`, `expiry_date` (`String`, `nullable=True`), `quantity_affected` (`Float`, `nullable=True`), `quantity_unit` (`String`, `nullable=True`).
  - Complaint Details (`lines 50-53`): `complaint_type`, `complaint_date` (`String`, `nullable=True`), `complaint_description` (`String`, `nullable=True`).
  - Assessment & Risk (`lines 57-64`): `initial_severity`, `priority`, `risk_severity`, `recommended_action`, `risk_rationale` (`String`, `nullable=True`).
  - Completeness (`line 69`): `completeness_check = Column(JSON, nullable=True)` (comment on `line 67` says `JSONB`, but generic `JSON` is used).
- **Engine & Session (`backend/app/db/session.py:9, 19-31`):** `DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./test.db")`. `engine = create_engine(DATABASE_URL)` has no `pool_pre_ping` or pool tuning. `SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)`. `get_db()` yields a session and closes it in `finally`.
- **Table Creation (`backend/app/db/init_db.py:4-13`):** Uses `Base.metadata.create_all(bind=engine)`.
- **Alembic:** Not installed (`alembic` absent from `backend/requirements.txt` and Python environment) and not configured.
- **Constraints & Indexes:** Only the primary key index on `complaints.id`. No secondary indexes, unique constraints, check constraints, or foreign keys exist.

### B. Complaint Save Endpoint (`backend/app/api/routes.py:273-293`)
- **Request Validation (`line 274`):** `save_complaint(complaint_id: UUID, complaint_data: dict, db: Session = Depends(get_db))` accepts an unvalidated `dict`. It filters attributes via `hasattr(Complaint, k) and k != "id"` (`line 277`), allowing client payloads to set `created_at`, `updated_at`, or arbitrary field types.
- **Commit Lifecycle (`lines 279-293`):** Forces `db_complaint.status = "saved"`, calls `db.add(db_complaint)`, `db.commit()`, `db.refresh(db_complaint)`, and returns `db_complaint`.
- **Rollback (`lines 285-291`):** Catches `Exception`, calls `db.rollback()`, logs via `logger.exception`, and raises HTTP `500 DATABASE_ERROR` without leaking `str(e)`.
- **Post-Commit Response Failure Risk:** `Complaint` stores `manufacturing_date`, `expiry_date`, and `complaint_date` as `String` (`complaint.py:43-44, 51`), whereas `ComplaintRecordSchema` types them as `Optional[date]` (`schemas.py:43-44, 50`). If a non-ISO string (e.g., `"March 2026"`) is committed, `response_model=ComplaintRecordSchema` serialization fails *after* `db.commit()`, returning HTTP `500` for an already-committed row.
- **Duplicates:** Nothing prevents duplicate complaints. Each UI save generates a new UUID (`ComplaintForm.jsx:29`), inserting a new row every time. Re-submitting the same `complaint_id` raises a PK `IntegrityError` -> HTTP `500 DATABASE_ERROR`.

### C. Complaint Retrieval (`backend/app/api/routes.py:296-299`)
- **`GET /api/complaints/{complaint_id}` (`lines 296-299`):** Hardcoded mock returning `ComplaintRecordSchema(id=complaint_id, status="saved")`; never queries `db`.
- **Listing / Pagination / Search:** None exist (`GET /api/complaints` is missing).
- **Response Schema (`backend/app/models/schemas.py:15-70`):** `ComplaintRecordSchema` uses deprecated class-based `Config` (`lines 68-70`), causing Pydantic v2 deprecation warnings, and includes transient `chat_reply`.

### D. Frontend Integration (`frontend/src/components/ComplaintForm/ComplaintForm.jsx:25-51`, `frontend/src/store/complaintSlice.js:3-27`)
- `handleSave()` generates `const saveId = complaint.id || crypto.randomUUID()` (`ComplaintForm.jsx:29`) and sends `POST /api/complaints/${saveId}/save` with `JSON.stringify(complaint)` (`lines 32-36`).
- `complaint` (`complaintSlice.js:6-25`) contains all 18 form/risk/completeness fields initialized to `null`.
- `ComplaintForm.jsx:38-44` checks `if (!response.ok) throw new Error("Failed to save")`, ignores the response body, sets status `'saved'`, and resets after 1.5s.
- **Compatibility Risks:**
  1. Rejecting `null` values on optional fields or rejecting unknown/extra keys would break `ComplaintForm.jsx` when saving partial records.
  2. Rejecting `"March 2026"`-style dates without normalization would break saves after LLM extraction.
  3. Returning `409 Conflict` on duplicate submission will trigger the frontend's generic `"Failed to save complaint"` alert (acceptable and honest, as the frontend is not modified in Phase 2).

### E. Phase 1 Integration
- Phase 1 protections remain intact: `POST /api/complaints/message` does not depend on `get_db` (`routes.py:158-164`); upload validation enforces streaming 10 MB limit (`413`, `routes.py:36-70`), extension + `%PDF-` magic bytes (`415`), encrypted (`422 PDF_ENCRYPTED`), corrupt (`422 PDF_CORRUPT`), and scanned PDFs (`422 SCANNED_PDF_UNSUPPORTED` `< 50` non-whitespace chars); CORS uses `CORS_ALLOWED_ORIGINS` (`main.py:22-33`).
- **Phase 1 items Phase 2 must account for:**
  1. `risk_severity` can be `"Unavailable"` on partial LLM failure (`nodes.py:255`) — `ComplaintCreate` / `ComplaintResponse` must allow `"Unavailable"`.
  2. `completeness_check` can be `None` or a dict (`nodes.py:277-288`).
  3. `ComplaintRecordSchema` (`schemas.py:68-70`) emits `PydanticDeprecatedSince20`; Phase 2 schemas will use `ConfigDict(from_attributes=True)`.
- **Upload limit:** `MAX_UPLOAD_MB` defaults to `10` MB (`routes.py:38`), matching `phase1_plan.md`.

---

## 2. Proposed Database Contract

### Request Model: `ComplaintCreate`
Uses `model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)` so Redux-originating extra/transient keys do not cause unexpected `422` breaks, while server-owned fields (`id`, `created_at`, `updated_at`, `status`, `dedup_hash`) are never read from the body.

- **Required fields:**
  - `product_name: str` (`min_length=1`, `max_length=255`)
  - `complaint_description: str` (`min_length=1`, `max_length=10000`)
  *(Prevents committing completely empty forms while allowing progressive records where batch/dates are still missing.)*
- **Optional fields:**
  - `complaint_source: Optional[str] = Field(None, max_length=255)`
  - `customer_name: Optional[str] = Field(None, max_length=255)`
  - `product_strength_grade: Optional[str] = Field(None, max_length=100)`
  - `batch_lot_number: Optional[str] = Field(None, max_length=100)`
  - `manufacturing_date: Optional[str] = None` (validated/normalized — see below)
  - `expiry_date: Optional[str] = None` (validated/normalized — see below)
  - `complaint_date: Optional[str] = None` (validated/normalized — see below)
  - `quantity_affected: Optional[float] = Field(None, ge=0)`
  - `quantity_unit: Optional[str] = Field(None, max_length=50)`
  - `complaint_type: Optional[str] = Field(None, max_length=255)`
  - `initial_severity: Optional[str] = Field(None, max_length=50)`
  - `priority: Optional[str] = Field(None, max_length=50)`
  - `risk_severity: Optional[Literal["Minor", "Major", "Critical", "Unavailable"]] = None` (case-normalized, allowing Phase 1 `"Unavailable"`)
  - `recommended_action: Optional[str] = Field(None, max_length=500)`
  - `risk_rationale: Optional[str] = Field(None, max_length=5000)`
  - `completeness_check: Optional[CompletenessCheckSchema] = None`

### Date Parsing & Non-Standard Date Strategy
- **Accepted formats:**
  1. Full ISO date `YYYY-MM-DD` (e.g., `"2026-03-01"`) -> validated via `datetime.strptime` and stored as `"YYYY-MM-DD"`.
  2. Year-Month `YYYY-MM` (e.g., `"2026-03"`) -> validated and stored as `"YYYY-MM"`.
  3. Month-Year prose (e.g., `"March 2026"`, `"Mar 2026"`, `"03/2026"`) -> deterministically normalized to `"YYYY-MM"` (e.g., `"2026-03"`) **without** fabricating a `-01` day.
  4. Blank `""` or `None` -> normalized to `None`.
- **Rejected formats:** Invalid dates (e.g., `"2026-02-30"`, `"not-a-date"`, `"99/99/9999"`) raise a Pydantic `ValueError`, returning HTTP `422 Unprocessable Entity` with field-level error details (`detail` list from FastAPI/Pydantic).
- **Why keep `String` columns in DB:** Existing SQLite/PostgreSQL `complaints` rows already contain string dates (`"2026-03-01"`). Keeping `String(32)` validated at the API boundary avoids destructive `ALTER COLUMN TYPE` migrations and preserves Year-Month precision.

### Response Models
- `ComplaintResponse(BaseModel)`: `model_config = ConfigDict(from_attributes=True)`. Exposes `id`, `created_at`, `updated_at`, `status`, `dedup_hash`, and all 18 complaint/risk/completeness fields (dates typed as `Optional[str]` to match DB safely—eliminating post-commit `500` serialization crashes).
- `ComplaintListResponse(BaseModel)`: `items: List[ComplaintResponse]`, `total: int`, `limit: int`, `offset: int`.
- `ComplaintAuditLogResponse(BaseModel)`: `id`, `complaint_id`, `field_name`, `old_value`, `new_value`, `changed_at`, `actor`.

---

## 3. Migration Plan

- **Dependency:** Add `alembic` to `backend/requirements.txt` (Justification: schema versioning and safe incremental migrations for existing/production databases).
- **Files to create:**
  - `backend/alembic.ini`
  - `backend/migrations/env.py` (reads `DATABASE_URL` from `app.db.session` / env, imports `Base.metadata` from `app.models.complaint`)
  - `backend/migrations/script.py.mako`
  - `backend/migrations/versions/0001_baseline_and_phase2.py`
- **Safe Handling of Existing Databases (`complaints.db`, `test.db`, or existing Postgres):**
  - The baseline migration `0001` will inspect `sa.inspect(bind).has_table("complaints")`.
  - If `complaints` does **not** exist (fresh DB): create `complaints` with all Phase 2 columns and indexes.
  - If `complaints` **already exists** (created via `init_db.py`): safely add `dedup_hash` (`String(64)`, nullable) if missing, backfill `dedup_hash` for existing rows using the Python dedup helper (skipping collisions or suffixing if legacy duplicates exist—never failing mid-migration), create `complaint_audit_logs` if missing, and create indexes with `if_not_exists=True` (or inspector checks).
- **Indexes & Constraints (with Justification):**
  - `ix_complaints_product_name` on `complaints(product_name)` — accelerates `GET /api/complaints?q=...` product searches.
  - `ix_complaints_batch_lot_number` on `complaints(batch_lot_number)` — accelerates batch/lot traceability lookups.
  - `ix_complaints_status` on `complaints(status)` — accelerates status filtering.
  - `ix_complaints_created_at` on `complaints(created_at)` — accelerates `ORDER BY created_at DESC` pagination.
  - `uq_complaints_dedup_hash` (unique index on `complaints(dedup_hash)`) — enforces database-level deduplication (SQLite and PostgreSQL both allow multiple `NULL`s in a unique index).
  - `ix_complaint_audit_logs_complaint_id` on `complaint_audit_logs(complaint_id)` — accelerates per-complaint audit log queries.

---

## 4. Duplicate and Idempotency Design

- **Normalized Fields in `dedup_hash` (SHA-256 hex digest):**
  1. `product_name` (lowercased, whitespace-collapsed)
  2. `batch_lot_number` (uppercased, stripped)
  3. `customer_name` (lowercased, whitespace-collapsed; falls back to normalized `complaint_source` if `customer_name` is `None`)
  4. `complaint_date` (normalized ISO date/month string)
  5. `complaint_description` (lowercased, whitespace-collapsed)
- **Why these 5 fields:** Two different customers reporting different issues on the same `product_name` + `batch_lot_number` are separate complaints and must **not** be merged. Including normalized `customer_name` + `complaint_date` + `complaint_description` prevents false merges while catching true re-submissions.
- **Missing values:** Represented as `""` in the canonical `"|".join([...])` payload before SHA-256 hashing.
- **Database enforcement:** Unique index `uq_complaints_dedup_hash` on `complaints.dedup_hash`.
- **Submission behavior:**
  1. **Same `complaint_id` retry (Idempotency):** If `db.get(Complaint, complaint_id)` already exists, return `200 OK` with the existing `ComplaintResponse` (idempotent retry).
  2. **New `complaint_id` with matching `dedup_hash` (Duplicate):** Pre-check `SELECT id FROM complaints WHERE dedup_hash = :h` (and catch `IntegrityError` on `uq_complaints_dedup_hash` for concurrent requests -> `db.rollback()`). Return `409 Conflict` with:
     ```json
     {
       "detail": {
         "code": "DUPLICATE_COMPLAINT",
         "message": "A matching complaint record already exists.",
         "existing_complaint_id": "<uuid>",
         "retryable": false
       }
     }
     ```

---

## 5. Retrieval Endpoints

- **`GET /api/complaints/{complaint_id}` (`ComplaintResponse`):**
  - Queries `db.get(Complaint, complaint_id)`.
  - Returns `404 Not Found` (`COMPLAINT_NOT_FOUND`) if not found.
- **`GET /api/complaints` (`ComplaintListResponse`):**
  - Query params:
    - `limit: int = Query(25, ge=1, le=100)`
    - `offset: int = Query(0, ge=0)`
    - `q: Optional[str] = Query(None, max_length=200)` — case-insensitive `ILIKE` match on `Complaint.product_name` or `Complaint.batch_lot_number` (using SQLAlchemy `.ilike(f"%{escaped}%")` with `%`/`_` escaped).
    - `status: Optional[Literal["draft", "saved"]] = Query(None)` — exact filter on `Complaint.status`.
  - Ordering: `ORDER BY created_at DESC, id DESC`.
  - Executes `total = query.count()` and `items = query.offset(offset).limit(limit).all()`.

---

## 6. Audit History

- **Inspection:** No audit table or change-log mechanism exists today (`backend/app/models/complaint.py` only has `created_at` and `updated_at`).
- **Proposed `ComplaintAuditLog` Model (`complaint_audit_logs` table):**
  - `id`: `UUID(as_uuid=True)`, PK, `default=uuid.uuid4`
  - `complaint_id`: `UUID(as_uuid=True)`, `ForeignKey("complaints.id", ondelete="CASCADE")`, `nullable=False`, indexed
  - `field_name`: `String(100)`, `nullable=False`
  - `old_value`: `String`, `nullable=True`
  - `new_value`: `String`, `nullable=True`
  - `changed_at`: `DateTime`, `default=datetime.utcnow`, `nullable=False`
  - `actor`: `String(100)`, `default="system"`, `nullable=False` *(placeholder until authentication is added in Phase 8)*
- **Which operations create entries:** `save_complaint` inserts one audit row per non-null field on initial creation (`old_value=None`, `new_value=str(val)` or JSON-serialized string for `completeness_check`, `actor="system"`), plus a `"status"` entry (`old_value=None`, `new_value="saved"`).
- **Out of scope:** Update/PATCH endpoints, user authentication, electronic signatures, and any 21 CFR Part 11 compliance claims.

---

## 7. Error Handling and Transaction Safety

| Condition | HTTP Status | `detail.code` / Shape | Transaction & Rollback Behaviour |
| :--- | :---: | :--- | :--- |
| Invalid request fields / bad dates | `422` | Standard FastAPI Pydantic validation error | Rejected before DB session write. |
| Invalid `status` / `limit` / `offset` query params | `422` | Standard FastAPI validation error | Rejected before DB query. |
| Complaint not found (`GET /{id}`) | `404` | `{"code": "COMPLAINT_NOT_FOUND", ...}` | Read-only query; no commit. |
| Duplicate complaint (`dedup_hash` conflict) | `409` | `{"code": "DUPLICATE_COMPLAINT", "existing_complaint_id": "...", ...}` | `db.rollback()` on `IntegrityError`; no partial row persisted. |
| Database connection failure (`OperationalError`) | `503` | `{"code": "DATABASE_UNAVAILABLE", "retryable": true, ...}` | Session closed cleanly; no fake success. |
| Commit failure (`SQLAlchemyError`) | `500` | `{"code": "DATABASE_ERROR", "retryable": false, ...}` | Explicit `db.rollback()` in `except`; no raw `str(e)` leaked. |
| Unexpected server error | `500` | `{"code": "INTERNAL_ERROR", "retryable": false, ...}` | Explicit `db.rollback()` if in transaction. |

**Transaction Boundaries:** `Complaint` and all `ComplaintAuditLog` rows are added to the same SQLAlchemy `Session` and committed together via a single `db.commit()`, followed by `db.refresh(db_complaint)`. The HTTP response is constructed and returned **only after** `db.commit()` succeeds.

---

## 8. Test Plan (Isolated SQLite Test DB, External Services Mocked)

1. `test_save_complaint_valid_persists_and_returns_200` — proves `ComplaintCreate` validation, server-owned `status="saved"`, `dedup_hash` generation, and DB persistence.
2. `test_save_complaint_missing_required_fields_returns_422` — proves empty/missing `product_name` or `complaint_description` is rejected with `422`.
3. `test_save_complaint_invalid_date_returns_422` — proves garbage date strings (e.g., `"not-a-date"`, `"2026-02-30"`) return `422`.
4. `test_save_complaint_non_standard_dates_normalized` — proves `"March 2026"` -> `"2026-03"` and `"2026-03-01"` -> `"2026-03-01"` without post-commit 500 errors.
5. `test_save_complaint_duplicate_returns_409_with_existing_id` — proves matching normalized fields with a new UUID returns `409 DUPLICATE_COMPLAINT` and `existing_complaint_id`.
6. `test_save_complaint_same_id_is_idempotent_200` — proves retrying the same `complaint_id` returns `200` without inserting a duplicate or crashing.
7. `test_get_complaint_by_id_returns_record_and_404_when_missing` — proves real DB lookup on `GET /api/complaints/{id}` and `404 COMPLAINT_NOT_FOUND` for unknown UUIDs.
8. `test_list_complaints_pagination_limits_and_ordering` — proves default `limit=25`, `max=100` (`>100` returns `422`), `offset`, `total`, and `created_at DESC` ordering.
9. `test_list_complaints_search_and_status_filter` — proves `q` searches `product_name` and `batch_lot_number` (case-insensitive) and `status` filters accurately.
10. `test_save_complaint_rolls_back_on_commit_failure` — proves forced `db.commit()` failure triggers `db.rollback()`, creates zero `Complaint` or `ComplaintAuditLog` rows, and hides raw exception text.
11. `test_save_complaint_creates_audit_log_entries` — proves `complaint_audit_logs` rows are created atomically with `field_name`, `old_value=None`, `new_value`, `changed_at`, and `actor="system"`.
12. `test_alembic_migration_upgrade_and_existing_table_safety` — proves `alembic upgrade head` works on a fresh temp SQLite DB and safely upgrades a pre-existing legacy `complaints` table without data loss.

### Commands to Run After Approval (Step B)
- `cd backend; python -m py_compile app/main.py app/api/routes.py app/db/session.py app/models/complaint.py app/models/schemas.py app/services/dedup.py`
- `cd backend; pytest -v`
- `cd frontend; npm run lint; npm run build`

---

## 9. Files, Dependencies, Risks & Confirmations

### Files to Create or Modify
- **Create:** `backend/app/services/dedup.py`, `backend/alembic.ini`, `backend/migrations/env.py`, `backend/migrations/script.py.mako`, `backend/migrations/versions/0001_baseline_and_phase2.py`, `backend/tests/test_persistence_and_retrieval.py`, `backend/tests/test_migrations.py`.
- **Modify:** `backend/requirements.txt` (add `alembic`), `backend/app/models/complaint.py` (add `dedup_hash`, indexes, `ComplaintAuditLog`), `backend/app/models/schemas.py` (`ComplaintCreate`, `ComplaintResponse`, `ComplaintListResponse`, `ComplaintAuditLogResponse`, `ConfigDict`), `backend/app/db/session.py` (`pool_pre_ping=True`), `backend/app/api/routes.py` (`save_complaint`, `get_complaint`, `list_complaints`, `OperationalError` handling), `docs/CHECKLIST.md`.
- **Delete:** None.

### Risks
- **Compatibility risk:** `ComplaintForm.jsx` sends all 18 Redux fields (many `null`) and does not validate `product_name`/`complaint_description` client-side before clicking "Commit to QMS Ledger". Mitigated by `extra="ignore"` on `ComplaintCreate` and keeping optional fields nullable, while returning clear `422` if required fields are empty.
- **Migration risk:** Existing `complaints.db` / Postgres tables may already contain duplicate `(product_name, batch_lot_number, ...)` rows. Mitigated by handling legacy backfill gracefully in `0001` migration before creating `uq_complaints_dedup_hash`.

### Questions / Assumptions for Confirmation
1. **Required fields on save:** Confirm `product_name` and `complaint_description` as the two required non-empty fields on `ComplaintCreate` (all other fields optional).
2. **Duplicate HTTP status:** Confirm `409 Conflict` with `existing_complaint_id` when a *new* UUID matches an existing `dedup_hash` (and `200 OK` idempotent return when the *same* `complaint_id` is retried).
3. **Audit log scope:** Confirm recording initial field creation entries on `save_complaint` with `actor="system"` is sufficient for Phase 2 (no `PATCH` endpoint yet).
