# Phase 1 Plan: Fail Loudly & Fix Core Reliability Defects

**Status:** PLAN ONLY — Awaiting approval before any code changes.  
**Goal:** Make the QualiLens ingestion and LangGraph pipeline fail loudly and honestly, fix the critical reliability defects identified in [QUALILENS_EXISTING_CODEBASE_AUDIT.md](../QUALILENS_EXISTING_CODEBASE_AUDIT.md), harden file upload validation, and eliminate error/CORS leaks.

---

## 1. Current State (Code Inspection)

### a. `backend/app/graph/nodes.py` — Error Swallowing & `generate_reply_node`
Every node currently catches exceptions, prints to `stdout`, and allows the graph to continue:

- **`route_input_node` (`nodes.py:42-44`):** Catches `Exception`, prints `Routing failed, defaulting to new: {e}`, and returns `{"input_type": "new"}`. An LLM outage silently falls through to extraction.
- **`_perform_extraction` (`nodes.py:55-64`):** Catches `(LLMParseError, LLMCallError)`, retries once (`nodes.py:60`), and on retry `Exception` (`nodes.py:62-64`) prints `Extraction retry failed` and returns `{"chat_reply": "Error: Failed to parse complaint details securely."}`. It does **not** set any error flag in state, so `extract_new_complaint_node` (`nodes.py:67-72`) and `extract_document_node` (`nodes.py:92-105`) pass that dict forward and the graph continues to `merge_state_node -> risk_assessment_node -> completeness_check_node -> generate_reply_node`.
- **`extract_edit_delta_node` (`nodes.py:87-89`):** Catches `Exception`, prints `Edit delta extraction failed`, and returns `{"chat_reply": "Error: Failed to process the edit correctly."}`. Graph execution still continues through all downstream nodes.
- **`risk_assessment_node` (`nodes.py:151-153`):** Catches `Exception`, prints `Risk assessment failed`, and returns `{}` (leaving risk fields `None` or stale from prior state).
- **`completeness_check_node` (`nodes.py:174-176`):** Catches `Exception`, prints `Completeness check failed`, and returns `{}`.
- **`generate_reply_node` (`nodes.py:192-197`):** Runs unconditionally at the end of the graph (`graph.py:71`).
  - If Groq is unreachable, `call_llm` fails and `nodes.py:195-197` returns `{"chat_reply": "I have processed your request."}` — **overwriting** the `"Error: Failed to parse..."` string set by `_perform_extraction` or `extract_edit_delta_node`.
  - **Audit nuance / clarification:** If Groq *is* reachable (e.g., extraction failed due to `LLMParseError`, not network outage), `generate_reply_node` actually succeeds in calling Groq with `GENERATE_REPLY_PROMPT` and generates a cheerful confirmation message about whatever empty/stale state exists, also overwriting the error string. Either way, the error message from extraction is always clobbered.

### b. `backend/app/services/llm_client.py` — `fallback_model` & Telemetry
- **`fallback_model` is dead code (`llm_client.py:29-60`):** `call_llm(prompt, model="llama-3.1-8b-instant", fallback_model="llama-3.3-70b-versatile")` accepts `fallback_model`, but line 52 hardcodes `model=model` inside `client.chat.completions.create(...)`. The `except Exception as e` block (`llm_client.py:58-60`) immediately raises `LLMCallError` without ever retrying with `fallback_model`.
- **Caller bug (`nodes.py:60`):** `_perform_extraction` calls `call_llm(retry_prompt, fallback_model="llama-3.3-70b-versatile")` without passing `model=...`, so the retry still hits `llama-3.1-8b-instant`.
- **No env-configurable model names:** Both model names are hardcoded string defaults (`llm_client.py:29` and `nodes.py:60`).
- **No latency or token telemetry:** `llm_client.py:56` returns only `response.choices[0].message.content`. `response.usage` (prompt/completion/total tokens) and request duration are discarded.

### c. `backend/app/api/routes.py` — `get_db` Dependency & Upload Handling
- **Unused `get_db` on `/message` (`routes.py:23`):** `process_message` still declares `db: Session = Depends(get_db)`, checking out a SQLAlchemy DB session and holding it open for the entire duration of the PyMuPDF + multi-step LangGraph LLM calls, even though `db` is never referenced in `process_message` (`routes.py:24-81`).
- **Upload reading (`routes.py:32-46`):**
  - No file size limit: `await file.read()` (`routes.py:36, 45`) loads the entire upload into memory unconditionally.
  - Unsafe filename check: `if file.filename.endswith(".pdf"):` (`routes.py:33`) will raise `AttributeError` if `file.filename` is `None`, and fails on uppercase `.PDF`.
  - No MIME type or magic-byte check.
  - Non-PDF files (`routes.py:44-46`): blindly runs `content.decode('utf-8')` with no `try/except UnicodeDecodeError`, causing an unhandled 500 on binary files (e.g., `.png`, `.docx`, `.exe`).
- **`current_state_json` (`routes.py:54-61`):** Invalid JSON logs a `print("Warning: ...")` and is silently ignored instead of returning `400`.

### d. Scanned PDFs (No Extractable Text)
- **`routes.py:37-41`:** Opens the PDF via `fitz.open(stream=pdf_bytes, filetype="pdf")` (without a context manager) and concatenates `page.get_text() + "\n"` for each page.
- If a PDF is a scanned image (0 extractable characters), `extracted_text` is `""` or whitespace (`"\n"`). `routes.py:41` sets `raw_input = "[FILE_CONTENT] \n"` and sends it to LangGraph/Groq, which either fails or hallucinates/returns empty fields.

### e. CORS Config & Error Leaks
- **CORS (`backend/app/main.py:28-34`):** Configured with `allow_origins=["*"]`, `allow_credentials=True`, `allow_methods=["*"]`, `allow_headers=["*"]`.
- **Error-detail leaks:**
  - `routes.py:43`: `raise HTTPException(status_code=400, detail=f"Failed to process PDF via PyMuPDF: {e}")` exposes internal PyMuPDF exception details.
  - `routes.py:98-101` (`save_complaint`): Calls `traceback.print_exc()` and `raise HTTPException(status_code=500, detail=str(e))`, leaking raw SQLAlchemy/PostgreSQL error strings (table/column/constraint names) to the client.

### f. Requirements Files
- **`backend/requirements.txt` (`lines 1-11`):** Declares `fastapi`, `uvicorn`, `sqlalchemy`, `psycopg2-binary`, `pydantic`, `langgraph`, `langchain-core`, `groq`, `pymupdf`, `python-multipart`, `python-dotenv`.
- `reportlab` (imported in `backend/generate_pdfs.py:1`) is **not** declared anywhere.
- `pytest` and `httpx` (needed for FastAPI `TestClient`) are **not** declared anywhere.

> **Audit Report Accuracy Check:** `QUALILENS_EXISTING_CODEBASE_AUDIT.md` is accurate on all 6 items above, with the minor clarification in 1(a) that `generate_reply_node` can overwrite extraction errors *either* via its `except` fallback string (if Groq is down) *or* via a successful LLM reply call (if only JSON parsing failed).

---

## 2. Proposed Design

### 2.1 Typed Error & Telemetry in Graph State (`backend/app/graph/state.py`, `graph.py`, `nodes.py`)
Add typed structures to `state.py`:
```python
class PipelineError(TypedDict):
    code: str       # "LLM_NOT_CONFIGURED" | "LLM_RATE_LIMITED" | "LLM_UNAVAILABLE" | "LLM_INVALID_RESPONSE" | "INTERNAL_ERROR"
    message: str    # Safe user-facing summary
    node: str       # Node where failure occurred
    retryable: bool

class LLMTelemetryEntry(TypedDict):
    node: str
    model: str
    fallback_used: bool
    latency_ms: float
    prompt_tokens: Optional[int]
    completion_tokens: Optional[int]
    total_tokens: Optional[int]
```
Add `error: Optional[PipelineError]` and `telemetry: Optional[List[LLMTelemetryEntry]]` to `ComplaintState`.

**How nodes skip after an error:**
1. In `graph.py`, add a shared conditional router `route_or_halt(next_node: str)` (or `has_error_condition`) after `route_input_node`, each extraction node (`extract_new_complaint_node`, `extract_edit_delta_node`, `extract_document_node`), `risk_assessment_node`, and `completeness_check_node`. If `state.get("error")` is truthy, route directly to `END`.
2. As defense-in-depth, each downstream node (`merge_state_node`, `risk_assessment_node`, `completeness_check_node`, `generate_reply_node`) will also check `if state.get("error"): return {}` at entry.
3. On error in `route_input_node`, `_perform_extraction`, `extract_edit_delta_node`, `risk_assessment_node`, or `completeness_check_node`:
   - **No silent fallback to `"new"` or `{}`** when the LLM fails. Populate `error` with the mapped `PipelineError` and return `{"error": ...}` (plus any telemetry captured).
   - **Clarification for `generate_reply_node`:** If `generate_reply_node` itself fails after extraction/risk succeeded, it should set `error` rather than returning `"I have processed your request."`.

### 2.2 LLM Client (`backend/app/services/llm_client.py`)
- **Env-configurable settings:**
  - `GROQ_PRIMARY_MODEL` (default `"llama-3.1-8b-instant"`)
  - `GROQ_FALLBACK_MODEL` (default `"llama-3.3-70b-versatile"`)
  - `GROQ_TIMEOUT_SECONDS` (default `30.0`)
- **Typed exceptions** (all inheriting from `LLMCallError`):
  - `LLMConfigurationError` — missing/empty `GROQ_API_KEY` or uninitialized client (non-retryable)
  - `LLMRateLimitError` — Groq `RateLimitError` / HTTP 429 (retryable)
  - `LLMUnavailableError` — Groq `APIConnectionError`, `APITimeoutError`, or HTTP 5xx (retryable)
  - `LLMResponseError` — empty `choices` or `None` content (retryable)
- **Primary/Fallback execution logic:**
  1. Validate client is initialized (else raise `LLMConfigurationError`).
  2. Call `client.chat.completions.create(messages=[{"role": "user", "content": prompt}], model=primary_model, temperature=0.0, timeout=timeout)`.
  3. On `RateLimitError`, `APIConnectionError`, `APITimeoutError`, or `APIStatusError` with `status_code >= 500`: if `fallback_model` is configured and `fallback_model != primary_model`, log warning and retry once with `model=fallback_model` (`fallback_used=True`).
  4. On `AuthenticationError` or 4xx (other than 429): do not retry fallback; raise typed `LLMCallError`.
  5. If fallback also fails, raise the typed `LLMCallError` (`LLMRateLimitError` or `LLMUnavailableError`).
- **Telemetry return shape:**
  - Introduce `LLMResult` dataclass/TypedDict returned by `call_llm_with_telemetry(...)`:
    ```python
    @dataclass
    class LLMResult:
        content: str
        model: str
        fallback_used: bool
        latency_ms: float
        prompt_tokens: Optional[int]
        completion_tokens: Optional[int]
        total_tokens: Optional[int]
    ```
  - Keep `call_llm(prompt, model=..., fallback_model=...) -> str` as a thin wrapper calling `call_llm_with_telemetry` and returning `.content` so existing imports/callers remain compatible.
  - `nodes.py` will use `call_llm_with_telemetry` and append entries to `state["telemetry"]` (logged server-side and stripped or returned cleanly; see Section 6).

### 2.3 HTTP Error Mapping Table (`backend/app/api/routes.py`)
All errors return a consistent JSON body:
```json
{
  "detail": {
    "code": "ERROR_CODE",
    "message": "Human-readable safe message",
    "retryable": false
  }
}
```

| Condition | HTTP Status | `detail.code` | `detail.retryable` | `detail.message` (example) |
| :--- | :---: | :--- | :---: | :--- |
| Neither `text` nor `file` provided (or empty `text`) | `400` | `INVALID_REQUEST` | `false` | `"Must provide either non-empty 'text' or 'file'."` |
| Invalid `current_state_json` | `400` | `INVALID_STATE_JSON` | `false` | `"Invalid JSON in 'current_state_json'."` |
| Corrupt/unreadable PDF or non-UTF8 text file | `400` | `INVALID_FILE_CONTENT` | `false` | `"Uploaded file could not be read or decoded."` |
| Upload exceeds `MAX_UPLOAD_MB` (10 MB) | `413` | `FILE_TOO_LARGE` | `false` | `"Uploaded file exceeds the 10 MB size limit."` |
| Disallowed extension or magic-byte mismatch | `415` | `UNSUPPORTED_MEDIA_TYPE` | `false` | `"Unsupported file type. Allowed types: .pdf, .txt, .eml."` |
| Scanned / image-only PDF (no extractable text) | `422` | `SCANNED_PDF_UNSUPPORTED` | `false` | `"PDF contains no extractable text (likely scanned). OCR is not supported."` |
| `LLMRateLimitError` from graph | `429` | `LLM_RATE_LIMITED` | `true` | `"AI service rate limit reached. Please retry shortly."` |
| `LLMParseError` / `LLMResponseError` from graph | `502` | `LLM_INVALID_RESPONSE` | `true` | `"AI service returned an invalid response. Please try again."` |
| `LLMConfigurationError` from graph | `503` | `LLM_NOT_CONFIGURED` | `false` | `"AI service is not configured."` |
| `LLMUnavailableError` from graph | `503` | `LLM_UNAVAILABLE` | `true` | `"AI service is temporarily unavailable. Please try again."` |
| Unhandled graph or `save_complaint` DB error | `500` | `INTERNAL_ERROR` / `DATABASE_ERROR` | `false` | `"An internal error occurred."` (no stack trace or raw `str(e)`) |

### 2.4 Upload Validation Rules (`backend/app/api/routes.py`)
- **Size limit:** `MAX_UPLOAD_MB` env var (default `10`, i.e., `10 * 1024 * 1024` bytes). Read upload in chunks (or check `len(file_bytes) > max_bytes` while reading up to `max_bytes + 1`) and raise `413` immediately if exceeded. Reject empty `0`-byte files with `400 INVALID_FILE_CONTENT`.
- **Allowed types & extensions:** Normalize filename `(file.filename or "").strip().lower()`. Allow only `.pdf`, `.txt`, `.eml`. Reject others with `415`.
- **Magic bytes & decoding:**
  - For `.pdf`: verify `file_bytes.startswith(b"%PDF-")`; if not, raise `415 UNSUPPORTED_MEDIA_TYPE`. Open with `with fitz.open(stream=file_bytes, filetype="pdf") as doc:`.
  - For `.txt` / `.eml`: reject if null bytes `b"\x00"` are present (`415`), and decode with `file_bytes.decode("utf-8")` inside `try/except UnicodeDecodeError` -> `400 INVALID_FILE_CONTENT`.
- **Scanned-PDF detection:** Concatenate `page.get_text()` across pages. If `len(extracted_text.strip()) < 10` (configurable or `not extracted_text.strip()`), raise `422 SCANNED_PDF_UNSUPPORTED`.

### 2.5 CORS and Error-Leak Changes (`backend/app/main.py`, `routes.py`)
- **`main.py`:** Replace `allow_origins=["*"]` with `CORS_ALLOWED_ORIGINS` env var (comma-separated list, defaulting to `"http://localhost:5173,http://127.0.0.1:5173"`). Set `allow_methods=["GET", "POST", "OPTIONS"]` and `allow_headers=["Content-Type", "Authorization"]` (or `["*"]` if custom headers are needed, keeping `allow_credentials=True` safe because origins are explicit, never `*`).
- **`routes.py`:**
  - Remove `db: Session = Depends(get_db)` from `process_message`.
  - Replace all `print(...)` and `traceback.print_exc()` with Python `logging.getLogger(__name__)` (`logger.warning`, `logger.exception`).
  - Strip `error` and `telemetry` internal keys from `final_state` before returning success JSON (or log `telemetry` server-side).
  - Never expose `str(e)` or PyMuPDF/SQLAlchemy internals in `HTTPException.detail`.

---

## 3. Files to Create, Modify, or Delete

### Create
- `backend/requirements-dev.txt` — `pytest`, `httpx` (test runner & FastAPI `TestClient`), and `reportlab` (for `generate_pdfs.py`).
- `backend/tests/__init__.py`
- `backend/tests/conftest.py` — shared fixtures (FastAPI `TestClient`, valid minimal PDF bytes generator, scanned/blank PDF bytes generator).
- `backend/tests/test_llm_client.py` — unit tests for `llm_client.py` (mocked Groq client).
- `backend/tests/test_graph_reliability.py` — unit tests for LangGraph error propagation and skipping (mocked LLM).
- `backend/tests/test_routes_upload_and_errors.py` — API tests for `/api/complaints/message`, upload validation, HTTP error mapping, and `get_db` decoupling (mocked LLM).

### Modify
- `backend/app/graph/state.py` — add `PipelineError`, `LLMTelemetryEntry`, `error`, and `telemetry` fields to `ComplaintState`.
- `backend/app/services/llm_client.py` — implement real `fallback_model` retry, typed exceptions, env-configurable model names/timeout, and latency/token telemetry.
- `backend/app/graph/nodes.py` — stop swallowing exceptions, set typed `error` in state, skip on existing `error`, fix retry call to use fallback properly, record telemetry.
- `backend/app/graph/graph.py` — add conditional error short-circuiting so downstream nodes are skipped when `state["error"]` is set.
- `backend/app/api/routes.py` — remove `get_db` from `/message`, add upload size/type/magic-byte/scanned-PDF validation, map graph `error` to HTTP status codes, remove error-detail leaks and `traceback.print_exc()`.
- `backend/app/main.py` — replace `allow_origins=["*"]` with env-configurable `CORS_ALLOWED_ORIGINS` and add structured logging config.
- `backend/.env.example` — document `GROQ_PRIMARY_MODEL`, `GROQ_FALLBACK_MODEL`, `CORS_ALLOWED_ORIGINS`, `MAX_UPLOAD_MB`.
- `docs/CHECKLIST.md` — create/update after Phase 1 implementation (per session rule 7).

### Delete
- None.

---

## 4. Test Plan (All Tests Use MOCKED LLM)

All tests will run **without** live Groq API calls or live PostgreSQL. Groq SDK calls / `call_llm_with_telemetry` will be mocked via `unittest.mock.patch`.

### `backend/tests/test_llm_client.py` (MOCKED)
1. `test_call_llm_primary_success_captures_telemetry` — proves primary model returns content, `fallback_used=False`, positive `latency_ms`, and token counts from `response.usage`.
2. `test_call_llm_falls_back_on_rate_limit` — proves `RateLimitError` on primary triggers retry on `fallback_model` and returns `fallback_used=True`.
3. `test_call_llm_falls_back_on_connection_error` — proves `APIConnectionError` on primary triggers retry on `fallback_model`.
4. `test_call_llm_raises_typed_error_when_both_fail` — proves `LLMUnavailableError` / `LLMRateLimitError` is raised when both primary and fallback fail.
5. `test_call_llm_no_fallback_on_auth_error` — proves `AuthenticationError` does not waste a fallback call and raises `LLMCallError`.
6. `test_call_llm_missing_client_raises_configuration_error` — proves uninitialized client raises `LLMConfigurationError`.
7. `test_call_llm_env_configurable_models` — proves `GROQ_PRIMARY_MODEL` and `GROQ_FALLBACK_MODEL` env vars override defaults.

### `backend/tests/test_graph_reliability.py` (MOCKED)
8. `test_graph_halts_on_router_llm_failure` — proves `route_input_node` sets `error`, skips extraction/risk/completeness/reply, and does **not** return `"I have processed your request."`.
9. `test_graph_halts_on_extraction_failure` — proves `_perform_extraction` failure sets `error` and `generate_reply_node` does not overwrite it.
10. `test_graph_halts_on_edit_delta_failure` — proves `extract_edit_delta_node` failure sets `error` and skips merge/risk/completeness/reply.
11. `test_graph_halts_on_risk_assessment_failure` — proves `risk_assessment_node` failure sets `error` and skips completeness/reply.
12. `test_graph_halts_on_completeness_failure` — proves `completeness_check_node` failure sets `error` and skips reply.
13. `test_graph_happy_path_new_complaint_and_telemetry` — proves happy path populates fields, risk, completeness, `chat_reply`, `error=None`, and records telemetry entries.

### `backend/tests/test_routes_upload_and_errors.py` (MOCKED)
14. `test_message_does_not_open_db_session` — proves `/api/complaints/message` never calls `get_db` / `SessionLocal`.
15. `test_message_empty_payload_returns_400` — proves missing `text` and `file` returns `400 INVALID_REQUEST`.
16. `test_message_invalid_state_json_returns_400` — proves malformed `current_state_json` returns `400 INVALID_STATE_JSON`.
17. `test_upload_oversized_file_returns_413` — proves file > `MAX_UPLOAD_MB` returns `413 FILE_TOO_LARGE`.
18. `test_upload_disallowed_extension_returns_415` — proves `.exe` / `.png` returns `415 UNSUPPORTED_MEDIA_TYPE`.
19. `test_upload_fake_pdf_magic_bytes_returns_415` — proves `.pdf` file without `%PDF-` header returns `415 UNSUPPORTED_MEDIA_TYPE`.
20. `test_upload_invalid_utf8_text_returns_400` — proves `.txt` with invalid UTF-8 bytes returns `400 INVALID_FILE_CONTENT`.
21. `test_upload_scanned_pdf_returns_422` — proves valid PDF with no extractable text returns `422 SCANNED_PDF_UNSUPPORTED`.
22. `test_upload_valid_pdf_succeeds` — proves valid text PDF passes validation, invokes mocked graph, and returns `200` with `state` and `chat_reply`.
23. `test_message_maps_llm_errors_to_http_status` — parametrized test proving `LLM_RATE_LIMITED -> 429`, `LLM_UNAVAILABLE -> 503`, `LLM_NOT_CONFIGURED -> 503`, `LLM_INVALID_RESPONSE -> 502`.
24. `test_save_complaint_db_error_hides_traceback` — proves DB commit failure returns `500 DATABASE_ERROR` without leaking raw SQL/exception details.

### Commands to Run After Implementation
- `cd backend; pytest -v`
- `cd frontend; npm run lint; npm run build`

---

## 5. Risks & Mitigations

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| **Frontend breaks on non-200 HTTP responses** | High | Inspected `CopilotChat.jsx:36, 68`: it already checks `if (!response.ok) throw new Error(...)` and renders a chat error message without overwriting Redux form state. Returning 4xx/5xx works cleanly with existing frontend code. |
| **Breaking `test_pipeline.py` or callers of `call_llm()`** | Medium | Keep `call_llm(...) -> str` as a wrapper around `call_llm_with_telemetry(...)` so existing imports remain valid. |
| **Strict CORS breaks local dev on alternate ports** | Medium | Default `CORS_ALLOWED_ORIGINS` to `http://localhost:5173,http://127.0.0.1:5173` (matching Vite's default) and make it configurable via `.env`. |
| **Scanned PDF threshold false-positives on very short PDFs** | Low | Use `len(extracted_text.strip()) == 0` (or `< 5` chars) so legitimate short notes aren't rejected while blank/image-only PDFs are caught. |
| **Telemetry / error keys leaking into frontend Redux `activeComplaint`** | Low | Strip `error` and `telemetry` from `final_state` in `routes.py` before returning `{"state": final_state, "chat_reply": chat_reply}`. |

---

## 6. Questions & Assumptions for Confirmation

1. **Dependency files:** Is adding `backend/requirements-dev.txt` (for `pytest`, `httpx`, `reportlab`) acceptable, or would you prefer `pytest` and `httpx` directly in `backend/requirements.txt`?
2. **Error behavior for `risk_assessment_node` / `completeness_check_node`:** Should a failure in risk assessment or completeness check fail the whole `/message` request loudly (proposed above: halt graph and return HTTP 429/502/503), or should it return partial extracted fields with a warning? *(Defaulting to fail-loudly per Rule 4 unless you prefer partial return.)*
3. **Scanned PDF detection threshold:** Confirm `not extracted_text.strip()` (0 non-whitespace characters) is the right rule for `422 SCANNED_PDF_UNSUPPORTED`.
4. **`save_complaint` date/schema validation:** `routes.py:87` currently takes `complaint_data: dict` and `schemas.py` has `Optional[date]` mismatches. Is that deferred to Phase 2 (Backend Engineering), while Phase 1 only removes the `str(e)` / `traceback` leak on `save_complaint`?
