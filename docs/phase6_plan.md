# QualiLens Phase 6 Implementation Plan — QA Workbench, Evidence/Risk Review, Override Controls & Semantic Retrieval UI

> **Step A Status:** Plan only. No application code, tests, configuration, database schemas, or existing documentation have been modified. All endpoints, file paths, and line numbers below were verified directly against the current repository.

---

## 1. Current Frontend & Backend Findings

### 1.1 Existing Frontend Architecture & Components

- **Stack & Tooling (`frontend/package.json:1-32`, `frontend/vite.config.js:1-11`, `frontend/.oxlintrc.json:1-8`):**
  - React `19.2.8`, Vite `8.2.0`, Redux Toolkit `2.12.0` (`react-redux` `9.3.0`), Tailwind CSS `4.3.3` via `@tailwindcss/vite`, `lucide-react` `1.31.0`, `nanoid` `6.0.1`, and `oxlint` `1.75.0`.
  - **No client-side router** (`react-router-dom`) and **no frontend unit/component test runner** (`vitest` / Testing Library) are installed yet.
  - Running `npm run lint` (`oxlint`) currently exits `0` with 1 warning: unused import `Loader2` in `frontend/src/components/CopilotChat/CopilotChat.jsx:3`.
  - Unused Vite template CSS remains in `frontend/src/App.css:1-184` (unimported by `frontend/src/main.jsx:1-14` or `frontend/src/App.jsx:1-36`).
- **Layout & Navigation (`frontend/src/App.jsx:5-36`):**
  - Single-page 2-column grid (`lg:grid-cols-12`, left 7 cols `ComplaintForm`, right 5 cols `CopilotChat`) with fixed viewport height `h-[calc(100vh-4rem)]` (`App.jsx:9`) that clips or compresses content on smaller viewports and lacks navigation to a Complaint Ledger, Saved Record Detail, QA Review controls, or Semantic Search view.
- **Redux Store (`frontend/src/store/store.js:1-15`, `complaintSlice.js:1-64`, `chatSlice.js:1-54`):**
  - Only `complaint` and `chat` slices exist.
  - `complaintSlice.js:6-25` tracks only the original 18 basic fields inside `activeComplaint`; it does **not** store Phase 3/4 fields (`field_evidence`, `unverified_candidates`, `model_interpretations`, `warnings`, `qa_assessment`, `qa_signals`, `complaint_category`, `date_warnings`, `qa_review_status`, `qa_reviewer_severity`, `qa_override_reason`, `effective_severity`, `is_synthetic`, `synthetic_record_id`) or any persisted ledger/search/review state.
  - **Save ID Bug (`ComplaintForm.jsx:29` vs `complaintSlice.js:5`):** `ComplaintForm.jsx:29` computes `const saveId = complaint.id || crypto.randomUUID()`, reading `.id` from `activeComplaint` instead of `state.complaint.id` (`null`). Every retry generates a brand-new UUID instead of reusing a draft UUID, defeating Phase 2's same-ID idempotency (`200`) and conflict detection (`409 COMPLAINT_ID_CONFLICT`).
  - **Silent Reset & Error Swallowing (`ComplaintForm.jsx:38-50`, `CopilotChat.jsx:36-78`):**
    - `ComplaintForm.jsx:38-49` throws away structured HTTP error bodies (`409` with `existing_complaint_id`, `422` validation errors, `503` retryable DB errors), uses browser `alert()`, and auto-resets the form 1.5s after save (`ComplaintForm.jsx:41-44`), hiding returned `date_warnings`, `dedup_hash`, and QA review readiness.
    - `CopilotChat.jsx:36-78` discards structured `{ detail: { code, message, retryable } }` errors from `POST /api/complaints/message`, never renders `data.warnings` returned at `routes.py:286`, and never mounts `FileUploadZone.jsx` (`frontend/src/components/CopilotChat/FileUploadZone.jsx:1-58`).
    - `ChatInputBar.jsx:30-36` omits `accept=".pdf,.txt,.eml"`, and `ChatMessage.jsx:26` labels all uploads `"PDF Document"` even for `.txt` or `.eml` files.
- **Form, Completeness & Risk Panels (`ComplaintForm.jsx:71-167`, `CompletenessBanner.jsx:9-35`, `RiskAssessmentPanel.jsx:9-71`):**
  - Form inputs are read-only AI-extracted display boxes without per-field evidence status, source quotes, page citations, quarantined candidate inspection, or manual editing/correction controls for missing required fields (`product_name`, `complaint_description`).
  - `RiskAssessmentPanel.jsx:9-71` shows only `risk_severity`, `recommended_action`, and `risk_rationale`. It does not display `qa_assessment` (`category_code`, `category_label`, `uncertainty_level`, `contributing_factors`, `missing_data_impacts`, `flags`, `signal_source`, `meddra_coding_note`, `regulatory_references`), `qa_review_status`, `qa_reviewer_severity`, `qa_override_reason`, or `effective_severity`.

### 1.2 Existing Backend Contracts

- **CORS (`backend/app/main.py:23-35`):**
  - `CORS_ALLOWED_ORIGINS` defaults to `http://localhost:5173,http://127.0.0.1:5173`.
  - **Contract Gap #1:** `allow_methods` is `["GET", "POST", "OPTIONS"]` (`main.py:33`). **`PATCH` is omitted**, which will block browser CORS preflight for `PATCH /api/complaints/{id}/qa-review`.
- **AI Extraction & Upload (`backend/app/api/routes.py:175-287`, `graph/state.py:23-80`, `graph/nodes.py:229-568`, `graph/grounding.py:104-211`):**
  - `POST /api/complaints/message` returns `{ state, chat_reply, warnings }`.
  - `state` includes:
    - Verified extracted fields (`SOURCE_FACT_FIELDS`), `completeness_check`, and `qa_signals`.
    - `field_evidence`: per-field dict with `{ value, evidence_quote, page_number, evidence_status }` where `evidence_status ∈ {"verified", "missing_evidence", "unverified_quote", "not_mentioned"}` (plus `candidate_value` when quarantined).
    - `unverified_candidates`: `{ [field]: { candidate_value, evidence_quote, page_number, reason } }`.
    - `model_interpretations`: `{ complaint_type: { value, source: "llm_inferred", evidence_status: "inferred_model_classification" }, llm_proposed_category?: ..., deterministic_qa_triage: { category_code, risk_severity, source: "deterministic_qa_rubric", note } }`.
    - `qa_assessment`: generated by `evaluate_qa_risk` (`qa/risk_rubric.py:190-210`) with `rubric_version`, `design_basis`, `category_code`, `category_label`, `base_tier`, `risk_severity`, `uncertainty_level`, `contributing_factors`, `missing_data_impacts`, `flags` (`qc_review_required`, `potential_far_evaluation_needed`, `pv_safety_review_needed`, `manual_verification_required`), `meddra_coding_note`, `signal_source`, `review_status`, `regulatory_references`.
  - Structured failures return `{ detail: { code, message, retryable } }` with HTTP `400`, `413`, `415`, `422`, `429`, `502`, `503`, or `500`.
- **Save, List, Detail, Audit & QA Review (`routes.py:323-702`, `schemas.py:31-252`, `models/complaint.py:66-153`):**
  - `POST /api/complaints/{complaint_id}/save`:
    - Request `ComplaintCreate` (`schemas.py:31-140`, `extra="ignore"`): requires non-empty `product_name` and `complaint_description`; normalizes month-level dates and captures unparseable dates in `date_warnings`; enforces `qa_override_reason` whenever `qa_reviewer_severity` is sent.
    - Returns `ComplaintResponse` (`schemas.py:142-188`) including server-computed `effective_severity` (`qa_reviewer_severity ?? risk_severity`), `date_warnings`, `qa_assessment`, `qa_review_status`, `qa_reviewer_severity`, `qa_override_reason`, `is_synthetic`, and `synthetic_record_id`.
    - **Contract Gap #2 (Provenance Persistence):** `ComplaintCreate` (`schemas.py:36`, `extra="ignore"`) and `Complaint` ORM (`complaint.py:66-128`) do **not** store `field_evidence`, `unverified_candidates`, `model_interpretations`, or extraction `warnings`. Those provenance objects exist only in the active intake session (`POST /message` response) and are not returned by `GET /api/complaints` or `GET /api/complaints/{id}`.
  - `GET /api/complaints` (`routes.py:564-594`):
    - Accepts `limit` (`1..100`, default `25`), `offset` (`>= 0`), `q` (matches `product_name` OR `batch_lot_number` via `ILIKE`), and `status` (`"draft"` | `"saved"`). Returns `{ items, total, limit, offset }`.
    - **Contract Gap #3 (Server-Side Ledger Filters):** Does not support filtering by `severity` / effective severity, `qa_review_status`, or `is_synthetic`. Because PostgreSQL holds **47,070 synthetic records**, client-side filtering across one 25-row page cannot isolate real records (`is_synthetic=false`), `Critical` records, or `pending_qa_review` queues.
  - `GET /api/complaints/{complaint_id}` (`routes.py:653-674`): returns `ComplaintResponse` or `404 COMPLAINT_NOT_FOUND`.
  - `GET /api/complaints/{complaint_id}/audit` (`routes.py:677-702`): returns ordered `List[ComplaintAuditLogResponse]`.
  - `PATCH /api/complaints/{complaint_id}/qa-review` (`routes.py:489-561`, `schemas.py:190-228`):
    - Accepts `QAReviewUpdate` (`extra="forbid"`): `qa_review_status` (`"pending_qa_review"` | `"qa_reviewed"` | `"qa_overridden"`), optional `qa_reviewer_severity` (`"Minor"` | `"Major"` | `"Critical"`), optional `qa_override_reason`.
    - Requires non-empty `qa_override_reason` when `qa_reviewer_severity` is supplied (422 otherwise), preserves original `risk_severity` and `qa_assessment`, logs field changes with placeholder `actor="qa_reviewer_unauthenticated"`, and returns updated `ComplaintResponse`.
- **Semantic Search (`routes.py:606-650`, `schemas.py:254-288`, `services/retrieval.py:56-124`):**
  - `POST /api/complaints/search/semantic` accepts `{ query (2..1000 chars), top_k (1..50, default 10), model_name?, model_version?, product_name?, batch_lot_number?, status?, include_synthetic (default true) }`.
  - Returns `{ results: [{ complaint_id, similarity_score, product_name, batch_lot_number, complaint_type, risk_severity, effective_severity, complaint_description, is_synthetic, synthetic_record_id, model_name, model_version }], total_returned, model_name, model_version, vector_dimension, latency_ms }`.
  - Note: Phase 5 (`CHECKLIST.md:66-73`) originally listed Phase 6 as AI Evaluation & Analytics dashboards and Phase 7 as Frontend & UX; this plan follows the Phase 6 prompt scoping the QA Workbench Frontend.

---

## 2. User Workflow & Page / Component Structure

Without adding heavy routing libraries, `App.jsx` will provide a clean workspace shell with 3 top-level views synced to URL hash state (`#intake`, `#ledger`, `#search`, plus `#ledger/:id` for deep-linking a saved record) and a persistent environment/scope banner:

```text
App Shell (Header + Workspace Navigation Tabs + Global Synthetic/Advisory Notice)
├── View 1: Intake & Drafting Workbench (`#intake`)
│   ├── Left Column (7/12 desktop): IntakeComplaintWorkspace
│   │   ├── CompletenessBanner (critical traceability missing fields)
│   │   ├── Provenance & Extraction Warnings Alert Strip (injection, date, quarantine warnings)
│   │   ├── Intake Form Sections (Origin, Product/Batch, Complaint Details)
│   │   │   └── Per-field Provenance Badge + Expandable Evidence Quote / Page Citation
│   │   ├── UnverifiedCandidatesDrawer (quarantined Option A fields with explicit warning & manual review option)
│   │   ├── QARiskPanel (mode="draft": Preliminary AI/Deterministic Rubric vs Model Interpretations)
│   │   └── Action Bar (Retryable Save, Inline Error Alert with Duplicate ID Link, Reset)
│   └── Right Column (5/12 desktop): CopilotChat
│       ├── Integrated FileUploadZone (drag/drop + click `.pdf,.txt,.eml`)
│       ├── ChatMessage List (with file type badge fix & warning pills)
│       └── ChatInputBar (structured error banner + retry action)
├── View 2: QMS Complaint Ledger & Record Detail (`#ledger` / `#ledger/:id`)
│   ├── LedgerFiltersBar (search `q` product/batch, `status`, severity filter*, `qa_review_status`*, `Real vs Synthetic` scope*)
│   ├── ComplaintLedgerTable (columns: Effective Severity, Review Status, Product, Batch/Lot, Category, Source/Synthetic Tag, Created At, Open Action)
│   ├── PaginationControls (`limit` selector 25/50/100, Prev/Next, total range)
│   └── ComplaintDetailDrawer / Split View (when complaint selected)
│       ├── Header: Complaint UUID, Status, Prominent Synthetic Data Banner (if `is_synthetic`), Scope Metadata
│       ├── Core Record & Traceability Fields + `completeness_check` + `date_warnings`
│       ├── Provenance Scope Notice (explicit note that intake quote provenance is draft-session-only if not stored on record)
│       ├── QARiskPanel (mode="saved": AI Preliminary Tier vs Effective Severity vs Deterministic Breakdown & Regulatory Advisory Refs)
│       ├── QAReviewControlPanel (`pending_qa_review` / `qa_reviewed` / `qa_overridden` form calling `PATCH /qa-review`)
│       ├── SimilarComplaintsQuickLookup (1-click semantic search prefilled from current record -> navigates or displays top matches)
│       └── AuditHistoryTimeline (`GET /api/complaints/{id}/audit` showing `system` vs `qa_reviewer_unauthenticated` events)
└── View 3: Semantic Complaint Retrieval (`#search`)
    ├── SemanticSearchForm (`query`, `top_k` 1..50, `product_name`, `batch_lot_number`, `status`, `include_synthetic` toggle with prominent demo warning)
    ├── SearchMetadataBar (`model_name`, `model_version`, `vector_dimension`, `latency_ms`, `total_returned`)
    └── SemanticResultsList (similarity %, `effective_severity` vs `risk_severity`, `is_synthetic` badge + `synthetic_record_id`, description preview, "Inspect Record" button jumping into `#ledger/:id`)
```

*\*Filters marked with `*` depend on Contract Gap #3 approval (minimal `GET /api/complaints` query parameter addition) to execute accurately across 47k PostgreSQL records.*

---

## 3. API Integration Mapping

All HTTP calls will be centralized in a dedicated typed/documented API service module (`frontend/src/api/complaintsApi.js`) reading `import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'` and normalizing error payloads `{ status, code, message, retryable, existingComplaintId }`:

| UI Action | Method & Endpoint | Request Payload / Params | Success Response Handling | Error Handling |
| :--- | :--- | :--- | :--- | :--- |
| Extract / Edit via Copilot | `POST /api/complaints/message` | `FormData`: `session_id`, `text` or `file`, `current_state_json` (core fields + preserved provenance) | Merges `data.state` (`field_evidence`, `unverified_candidates`, `model_interpretations`, `qa_assessment`, `qa_signals`, `completeness_check`), appends `data.chat_reply`, surfaces `data.warnings` banner | Parses `detail.{code,message,retryable}` (`400/413/415/422/429/502/503/500`); displays actionable message + "Retry" button if `retryable` |
| Commit Draft to Ledger | `POST /api/complaints/{id}/save` | `ComplaintCreate` JSON using persistent draft UUID `state.complaint.id` | Sets saved record, displays `date_warnings`, enables "Open in QMS Ledger & QA Review" link instead of blind 1.5s auto-reset | Handles `409 DUPLICATE_COMPLAINT` / `COMPLAINT_ID_CONFLICT` with clickable link to `detail.existing_complaint_id`; `422` field validation summary; `503` retryable banner |
| List Ledger Records | `GET /api/complaints` | `limit`, `offset`, `q`, `status` (+ proposed optional `severity`, `qa_review_status`, `is_synthetic`) | Updates `ledger.items`, `ledger.total`, `ledger.limit`, `ledger.offset` | Inline error state with retry; preserves prior filter inputs |
| Fetch Complaint Detail | `GET /api/complaints/{id}` | Path UUID | Populates `selectedComplaint` (effective severity, `qa_assessment`, `date_warnings`, `is_synthetic`, `synthetic_record_id`) | `404 COMPLAINT_NOT_FOUND` empty/not-found card; `503` retry card |
| Fetch Audit History | `GET /api/complaints/{id}/audit` | Path UUID | Renders chronological `ComplaintAuditLogResponse[]` | Non-blocking error card in audit panel with retry |
| Submit QA Review / Override | `PATCH /api/complaints/{id}/qa-review` | `QAReviewUpdate`: `{ qa_review_status, qa_reviewer_severity, qa_override_reason }` | Updates `selectedComplaint` + matching item in `ledger.items` cleanly, refreshes audit log | Enforces client & server `422` validation (reason required for override); shows `409/422/503` errors inline; requires CORS `PATCH` fix |
| Semantic Complaint Search | `POST /api/complaints/search/semantic` | `SemanticSearchRequest`: `{ query, top_k, product_name?, batch_lot_number?, status?, include_synthetic }` | Updates `results`, `model_name`, `model_version`, `vector_dimension`, `latency_ms` | Validation for `query.length < 2` or `top_k` outside `1..50`; handles `422 INVALID_SEARCH_QUERY` & `503 DATABASE_UNAVAILABLE` |

---

## 4. State Management & Data-Flow Plan

Extend Redux Toolkit store (`frontend/src/store/store.js`) cleanly with four cohesive slices (plus async thunks via `createAsyncThunk`):

1. **`complaintSlice.js` (Active Draft / Intake Workbench):**
   - `id`: initialized with `crypto.randomUUID()` on draft creation and regenerated only on explicit `resetComplaint()` so retries reuse the same UUID.
   - `session_id`: `nanoid()` for Copilot session continuity.
   - `activeComplaint`: all `ComplaintCreate` fields (`product_name`, `complaint_description`, etc.).
   - `provenance`: `{ field_evidence, unverified_candidates, model_interpretations, warnings, qa_signals, complaint_category }`.
   - `savedRecord`: stores the `ComplaintResponse` immediately after a successful `save` (allowing inspection of `date_warnings`, `effective_severity`, or jumping directly to `#ledger/{id}`).
   - `status`: `'idle' | 'saving' | 'saved' | 'error'`, plus `saveError: { code, message, retryable, existingComplaintId } | null`.
   - Allows manual QA editing of `product_name` / `complaint_description` (explicitly marked `manual_entry` in local UI state rather than `"verified"` by LLM quote) before saving when intake text lacked non-empty required fields (`422` prevention).
2. **`chatSlice.js` (Copilot Conversation):**
   - Retains `messages`, `isProcessing`, adds `lastError` (for failed retryable turns) and preserves `warnings` attached per AI turn (`sender: 'ai', warnings: [...]`).
3. **`ledgerSlice.js` (Complaint Ledger, Detail View, QA Review & Audit History):**
   - `items`, `total`, `filters: { limit: 25, offset: 0, q: '', status: '', severity: '', qa_review_status: '', synthetic_scope: 'real_only' | 'all' | 'synthetic_only' }`.
   - `listStatus` (`idle | loading | succeeded | failed`), `listError`.
   - `selectedComplaint`, `detailStatus`, `detailError`.
   - `auditLogs`, `auditStatus`, `auditError`.
   - `reviewSubmitStatus` (`idle | submitting | succeeded | failed`), `reviewSubmitError`.
   - Thunks: `fetchComplaints`, `fetchComplaintDetail`, `fetchComplaintAuditLogs`, `submitQaReview`.
4. **`semanticSearchSlice.js` (Semantic Retrieval):**
   - `params`: `{ query: '', top_k: 10, product_name: '', batch_lot_number: '', status: '', include_synthetic: false }` (defaulting `include_synthetic` conservatively or displaying explicit synthetic-inclusion banner — see Section 5).
   - `response`: `{ results, total_returned, model_name, model_version, vector_dimension, latency_ms }`.
   - `status` (`idle | loading | succeeded | failed`), `error`.
   - Thunk: `runSemanticSearch`.

---

## 5. Evidence, Risk, Override & Synthetic-Data Presentation Rules

1. **Verified Facts vs. Unverified Candidates vs. Inferred Classifications:**
   - **Verified (`evidence_status === "verified"`):** Emerald/slate indicator + verbatim `evidence_quote` + optional `[PAGE N]` badge when `page_number != null`.
   - **Unverified / Quarantined (`missing_evidence`, `unverified_quote`) & `unverified_candidates`:** Input remains empty/nullified in the form (honoring backend Option A quarantine). Rendered separately in a prominent Amber `Unverified Candidates (Quarantined)` panel showing candidate value, unverified quote, and reason (`missing_evidence` vs `unverified_quote`), explicitly stating it was **not trusted or auto-filled**.
   - **Not Mentioned (`not_mentioned`):** Clear muted `"Not stated in source"` helper state; never fabricated.
   - **Model Interpretations (`model_interpretations`, `complaint_type`, `llm_proposed_category`):** Tagged with a distinct `"Model-Inferred"` chip (`source: llm_inferred` vs `deterministic_qa_rubric`) so QA never mistakes inferred categorization for a verbatim complainant statement.
   - **Warnings (`warnings`, `date_warnings`):** Displayed in a visible warning banner (e.g., potential prompt-injection warning, degraded-LLM deterministic fallback warning, unparseable date text preserved verbatim).
2. **Preliminary QA Risk Assessment vs. Human Override vs. Effective Severity:**
   - **Three Distinct Cards/Badges inside `QARiskPanel`:**
     1. **Effective Severity** (authoritative active tier: `qa_reviewer_severity ?? risk_severity`, clearly tagged `"Authoritative: Human QA Override"` or `"Authoritative: Preliminary Rubric Tier"`).
     2. **Preliminary AI/Deterministic Assessment** (`risk_severity`, `qa_assessment.category_label`, `uncertainty_level`, `signal_source`, `contributing_factors`, `missing_data_impacts`, and advisory flags `qc_review_required`, `potential_far_evaluation_needed`, `pv_safety_review_needed`, `manual_verification_required`). Must never be overwritten visually when an override occurs.
     3. **Human QA Review & Override Status** (`qa_review_status`, `qa_reviewer_severity`, `qa_override_reason`, and explicit advisory footer noting rubric is preliminary decision support, MedDRA note, and unauthenticated actor placeholder).
3. **Controlled QA Review Actions (`QAReviewControlPanel`):**
   - Action modes:
     - **Confirm Preliminary Severity (`qa_reviewed`):** sends `{ qa_review_status: "qa_reviewed", qa_reviewer_severity: null, qa_override_reason: <optional/null> }`. If a prior override existed, warns the reviewer that confirming preliminary severity clears the prior severity override (and logs both changes to audit history).
     - **Override Severity (`qa_overridden`):** requires selecting `"Minor"`, `"Major"`, or `"Critical"` AND entering a non-empty rationale (`qa_override_reason`), enforced client-side before submit and matching backend `422` validation.
     - **Return to Pending Review (`pending_qa_review`):** clears override (`qa_reviewer_severity: null`, `qa_override_reason: null`) if reopening triage.
   - Displays a visible non-compliance notice: *"Decision support record only (`actor=qa_reviewer_unauthenticated`). Not a 21 CFR Part 11 e-signature or final batch disposition."*
4. **Synthetic Data Isolation & Labeling:**
   - **Ledger View:** Default or clear toggle for `Real Complaints Only` vs `Include Synthetic (50k Demo Cohort)` vs `Synthetic Only` (backed by Contract Gap #3 parameter `is_synthetic`). Note: if `qualilens` database currently contains only synthetic rows (47,070 synthetic vs 0 real in fresh Phase 5 DB), empty real-only state shows an informative notice with a 1-click button `"Show Synthetic Demo Records"`.
   - **Semantic Search:** Explicitly show toggle `"Include synthetic demo cohort (47k records)"` (default `false` or explicitly badged when `true` with an amber header `"Searching synthetic benchmark records — not production patient/lot events"`).
   - **Record Badges:** Every row/card/detail view with `is_synthetic === true` renders a persistent amber/slate **`SYNTHETIC DEMO RECORD`** pill (`synthetic_record_id`, e.g., `SYN-42-048313`) that cannot be hidden.

---

## 6. UI States, Accessibility & Responsive Behavior

- **Explicit UI States (Zero Silent Failures):**
  - **Loading:** Skeleton rows for ledger/audit tables, spinner/disabled controls during QA review submit, `"Embedding query & searching pgvector index..."` indicator in Semantic Search, existing Copilot progress indicator enhanced with cancel/timeout resilience.
  - **Empty:** Contextual empty states with reset-filters CTA (Ledger, Search) and `"Show Synthetic Cohort"` CTA when filtering `is_synthetic=false` on a synthetic-only DB.
  - **Validation:** Pre-submit inline validation for required `product_name` & `complaint_description` on Save, `query.length >= 2` & `top_k ∈ [1, 50]` on Search, and non-empty `qa_override_reason` when `qa_reviewer_severity` / `qa_overridden` is chosen.
  - **Error & Retry:** Structured error alerts displaying backend `detail.code` + `detail.message`, direct clickable resolution link on `409 existing_complaint_id`, and one-click Retry button when `detail.retryable === true`.
- **Accessibility (`a11y`):**
  - Replace non-clickable `<div onClick>` in `FileUploadZone.jsx:42` and clickable labels with native `<button>` / keyboard-accessible `role="button"` (`Enter`/`Space` handling), proper `<label htmlFor>` + `id` bindings on all inputs, `aria-live="polite"` status regions for chat/save/review results, `aria-invalid` + `aria-describedby` on override reason/search errors, visible focus rings (`focus-visible:ring-2`), and color + text/icon severity badges (never color alone).
- **Responsive Layout:**
  - Replace rigid `h-[calc(100vh-4rem)]` (`App.jsx:9`) on small screens with stacked responsive flow (`min-h-screen` on mobile/tablet, fixed dual-pane height `lg:h-[calc(100vh-8.5rem)]` only at `lg+` breakpoints).
  - Ledger uses responsive table on `md+` and stacked summary cards below `md`; detail & QA review panel stack cleanly on mobile and use sticky side/split detail on `xl`.

---

## 7. Exact File-by-File Implementation Sequence (For Step B Approval)

### Step 7.1 Minimal Approved Backend Contract Fixes (If Approved)
1. `backend/app/main.py:33`: Add `"PATCH"` to `CORSMiddleware(allow_methods=["GET", "POST", "PATCH", "OPTIONS"])`.
2. `backend/app/api/routes.py:564-594` (if approved): Add optional query filters `severity`, `qa_review_status`, and `is_synthetic` to `GET /api/complaints` (and expand `q` search optionally to `synthetic_record_id`), plus backend unit tests in `backend/tests/test_persistence_and_retrieval.py` covering those query filters and `PATCH` CORS preflight.

### Step 7.2 Frontend API & Store Layer
3. `frontend/src/api/complaintsApi.js` *(new)*: Typed/JSDoc API client + structured error normalizer (`ApiError`) for `/message`, `/{id}/save`, `/complaints`, `/{id}`, `/{id}/audit`, `/{id}/qa-review`, `/search/semantic`.
4. `frontend/src/store/complaintSlice.js`: Persistent UUID `id` lifecycle, Phase 3/4 `provenance` fields, `savedRecord`, `saveError`, and manual required-field edit reducer.
5. `frontend/src/store/chatSlice.js`: Support per-message `warnings`, `fileTypeLabel`, and retryable error metadata.
6. `frontend/src/store/ledgerSlice.js` *(new)*: Ledger list, filters, pagination, detail, audit log, and `PATCH /qa-review` async thunks.
7. `frontend/src/store/semanticSearchSlice.js` *(new)*: Semantic search query params, filter state, model metadata, results, and async thunk.
8. `frontend/src/store/store.js`: Register `ledger` and `semanticSearch` reducers.

### Step 7.3 Shared Badges & Domain Presentation Components
9. `frontend/src/components/shared/SeverityBadge.jsx` *(new)*: Color + icon + accessible text badges for `Minor`, `Major`, `Critical`, `Unavailable`, plus `QA Review Status` & `SYNTHETIC DEMO RECORD` badges.
10. `frontend/src/components/shared/AlertBanner.jsx` *(new)*: Reusable error/warning/info banner supporting structured `code`, `message`, retry callback, and duplicate complaint navigation.
11. `frontend/src/components/ComplaintForm/ProvenanceField.jsx` *(new)*: Renders extracted field with `verified` quote + `[PAGE N]`, `not_mentioned`, `quarantined` warning, or `manual_entry` indicator.
12. `frontend/src/components/ComplaintForm/UnverifiedCandidatesPanel.jsx` *(new)*: Displays Option A quarantined candidates (`unverified_candidates`) & warnings separately from trusted form values.
13. `frontend/src/components/ComplaintForm/QARiskPanel.jsx` *(replaces/extends `RiskAssessmentPanel.jsx`)*: Displays authoritative `effective_severity`, separated AI/deterministic `qa_assessment` breakdown (`category_label`, `uncertainty_level`, `signal_source`, `contributing_factors`, `missing_data_impacts`, `flags`, `meddra_coding_note`, collapsible `regulatory_references`), and human review state.

### Step 7.4 Intake, Ledger/Detail/Review, Semantic Search Views & Shell
14. `frontend/src/components/CopilotChat/FileUploadZone.jsx`, `ChatInputBar.jsx`, `ChatMessage.jsx`, `CopilotChat.jsx`: Fix unused `Loader2`, wire drag-and-drop `FileUploadZone`, add `accept=".pdf,.txt,.eml"`, fix upload type badge, surface `data.warnings` & structured error/retry UI.
15. `frontend/src/components/ComplaintForm/ComplaintForm.jsx`: Integrate `ProvenanceField`, `UnverifiedCandidatesPanel`, `QARiskPanel`, manual fallback edit for required `product_name`/`complaint_description`, structured save/409/422 handling, and post-save transition CTA.
16. `frontend/src/components/Ledger/ComplaintLedgerView.jsx`, `LedgerFiltersBar.jsx`, `QAReviewControlPanel.jsx`, `AuditHistoryPanel.jsx`, `ComplaintDetailView.jsx` *(new)*: Paginated complaint list, detail inspector, controlled `PATCH /qa-review` controls, audit timeline, and 1-click "Find Similar Complaints".
17. `frontend/src/components/Search/SemanticSearchView.jsx` *(new)*: Top-K semantic search form, filters, model/revision/dimension & latency bar, synthetic-cohort warning toggle, and direct navigation to complaint detail.
18. `frontend/src/App.jsx` & `frontend/src/App.css`: Workspace tabs (`Intake & Copilot`, `QMS Complaint Ledger`, `Semantic Retrieval`), hash deep-link synchronization, responsive layout without mobile height clipping, and remove unused Vite template CSS.

---

## 8. Tests, Lint & Build Verification Plan

- **Frontend Unit & Component Test Harness (Decision Required):**
  - Option A (Recommended): Add `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, and `jsdom` to `frontend/package.json` `devDependencies` (`"test": "vitest run"`) so automated React + Redux component tests run in CI/CLI.
  - Required frontend test coverage (`MOCKED_API` via mocked `fetch` — clearly labeled):
    1. `CopilotChat` + `ComplaintForm`: extracts `field_evidence`, quarantines `unverified_candidates` without populating form inputs, surfaces `warnings` & structured `detail.message` errors, fixes reuse of `complaint.id` on save retry, handles `409 DUPLICATE_COMPLAINT` link to `existing_complaint_id`.
    2. `QARiskPanel` + `QAReviewControlPanel`: displays preliminary AI severity separately from `qa_reviewer_severity` & `effective_severity`, blocks `qa_overridden` submit without `qa_override_reason`, calls `PATCH /qa-review`, refreshes detail & audit timeline.
    3. `ComplaintLedgerView`: pagination (`limit`/`offset`), search `q`, status/severity/synthetic filtering, empty/loading/error/retry states.
    4. `SemanticSearchView`: validates query >= 2 & `top_k` 1..50, renders similarity score, model/version metadata, `SYNTHETIC DEMO RECORD` badges, and navigation to detail.
- **Backend Tests (if minimal backend contract fixes are approved):**
  - Re-run `pytest -v` in `backend/` adding CORS `PATCH` preflight test + `GET /api/complaints` `severity`, `qa_review_status`, and `is_synthetic` filter tests.
- **Lint & Production Build:**
  - `npm run lint` (`oxlint`) must exit `0` with **0 errors and 0 warnings** (fixing the existing `Loader2` warning too).
  - `npm run build` (`vite build`) must exit `0` with clean production bundle output.
- **End-to-End Live Verification:**
  - Verify against running Dockerized `qualilens_backend` (`:8000`) + `qualilens_postgres` (`47,070` pgvector complaints) via browser inspection (`localhost:5173`) across desktop and mobile viewports (intake, save, ledger filtering, QA review `PATCH` + audit log refresh, semantic search).

---

## 9. Risks, Unresolved Contract Gaps & Out-of-Scope Items

### Contract Gaps Requiring Decision Before Step B

1. **Gap 1 — Missing `PATCH` in CORS `allow_methods` (`backend/app/main.py:33`):**
   - Currently `["GET", "POST", "OPTIONS"]`. Browser `PATCH /api/complaints/{id}/qa-review` will fail CORS preflight until `"PATCH"` is added.
2. **Gap 2 — Missing `severity`, `qa_review_status`, and `is_synthetic` filters on `GET /api/complaints` (`backend/app/api/routes.py:564-594`):**
   - Client-side filtering cannot operate reliably across 47,070 persisted database rows. Adding optional `severity`, `qa_review_status`, and `is_synthetic` query params is backward-compatible and recommended.
3. **Gap 3 — Intake Provenance Not Persisted in DB (`ComplaintCreate` `extra="ignore"` at `backend/app/models/schemas.py:36`, ORM at `models/complaint.py:66-128`):**
   - `field_evidence`, `unverified_candidates`, `model_interpretations`, and extraction `warnings` exist only in `POST /message` draft state; they are not persisted on `POST /{id}/save` or returned on `GET /complaints/{id}`.
   - **Decision Needed:** Accept Option 3A (render full quote provenance in the Intake Workbench and clearly label Saved Detail as showing persisted `qa_assessment`, `date_warnings`, `completeness_check`, and `audit_logs` only — zero backend schema change) OR approve Option 3B (defer provenance persistence to a future migration). Option 3A preserves all Phase 2–5 contracts with zero migration risk.
4. **Gap 4 — Frontend Test Dependencies (`frontend/package.json`):**
   - Confirm whether installing `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, and `jsdom` in `frontend/package.json` `devDependencies` is approved for automated Phase 6 frontend tests.
5. **Gap 5 — Checklist Phase Numbering Alignment (`docs/CHECKLIST.md:66-74`):**
   - `CHECKLIST.md` currently labels Phase 6 as AI Evaluation Dashboards and Phase 7 as Frontend & UX. Should Step B update `CHECKLIST.md` to align with this Phase 6 frontend scope?

### Out-of-Scope Items (Do Not Implement in Phase 6)
- Authentication, user accounts, RBAC, and 21 CFR Part 11 e-signatures (`actor="qa_reviewer_unauthenticated"` remains documented placeholder).
- Full CAPA workflow, batch master traceability lookup, or external QMS integrations.
- AI Evaluation & Cost/Telemetry Analytics dashboards or backend LLM golden benchmark harnesses (unless scheduled separately).
- `.eml` RFC 822 MIME/attachment parsing (backend remains UTF-8 plain text).
- Any production deployment/nginx/TLS hardening.

---

## 10. Expected Deliverables & Acceptance Criteria

1. **Deliverables:** Modular frontend API client, extended Redux slices (`complaint`, `chat`, `ledger`, `semanticSearch`), Intake + Evidence/Quarantine Workbench, QMS Complaint Ledger + Detail + Controlled QA Review & Audit Timeline, Semantic Complaint Search view, minimal approved backend CORS/filter fixes, automated frontend test suite, and passing lint/build checks.
2. **Acceptance Criteria:**
   - QA user can ingest complaint text or `.pdf`/`.txt`/`.eml` via Copilot, inspect verbatim `field_evidence` quotes/`[PAGE N]`, inspect quarantined `unverified_candidates` and `warnings` separately from trusted fields, edit missing required fields, save idempotently, and jump straight to duplicate records on `409`.
   - QA user can browse, search, paginate, and filter the QMS Complaint Ledger with clear separation between real records and synthetic demo records (`SYNTHETIC DEMO RECORD` badges).
   - Complaint Detail visibly separates AI/deterministic preliminary severity, human `qa_reviewer_severity`, and `effective_severity`, enforces non-empty `qa_override_reason` on overrides, submits `PATCH /qa-review`, and reflects new entries in `ComplaintAuditLog` without overwriting preliminary `risk_severity` or `qa_assessment`.
   - Semantic Search returns top-K matches with cosine similarity scores, model/revision/dimension & latency metadata, filters, and deep links to complaint detail.
   - `oxlint` (`0` errors, `0` warnings), `vite build`, frontend tests, backend `pytest -v`, and live browser checks against `:8000` all pass cleanly.
