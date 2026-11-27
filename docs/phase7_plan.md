# QualiLens Phase 7 Implementation Plan — Final Integration, Verification, Polish & Demo Readiness

> **Step A Status:** Plan only. No application code, tests, configuration, database schema/data, or other documentation have been modified. All file paths, commits, and status findings below were inspected directly from the current repository.

---

## 1. Current Repository & Git Status Baseline

### 1.1 Recent Commits & Phase Completion Status (`docs/CHECKLIST.md`)
- **Phases 1–6** are implemented and committed on `master` through `366b6e7`:
  - `72e6c83`, `e6918cf`, `366b6e7` — Phase 6 (CORS `PATCH` + server-side list filters, modular frontend API client & Redux slices, Intake & Evidence Workbench, QMS Complaint Ledger/Detail/QA Review/Audit Timeline, Semantic Search UI, Vitest + RTL test suite, `oxlint`, `vite build`, `CHECKLIST.md` updated to mark Phases 5–6 `done`).
  - `4d29ec8`, `f1ed8f5`, `6833966` — Phase 5 (pgvector schema/migration `0003`, pinned HF embedder, 50k synthetic cohort generator, semantic search API, Docker Compose + Dagster orchestration).
  - `f4ae6d8`, `f762de2` — Phase 4 (QA taxonomy, deterministic rubric, `PATCH /qa-review`, migration `0002`).
- **`docs/CHECKLIST.md:75-82`** tracks Phase 7 (`Remaining Integration, Evaluation Dashboards & Polish`) and Phase 8 (`Testing, Security & Deployment` — out of scope). In accordance with the Phase 7 scope definition, Phase 7 here is strictly **final integration, verification, targeted defect/cleanup fixes, documentation, and demo readiness** (no new feature dashboards or Phase 8 auth/RBAC/deployment).

### 1.2 Current Uncommitted / Untracked Files (Pre-Existing Before Phase 7)
`git status -s` currently shows these pre-existing working-tree changes left untouched from earlier work:
- `M README.md` — pre-existing draft rewrite (still outdated for Phases 3–6: mentions legacy 8-node Groq completeness flow, `init_db` instead of `alembic upgrade head`, "compliant QMS database", and omits Phases 4–6 features/Dagster/pgvector).
- `M frontend/README.md` — pre-existing rewrite reflecting dual-panel intake only (predates Phase 6 Ledger & Semantic Search views).
- `M frontend/index.html` — pre-existing title/description update (`QualiLens — Pharmaceutical Quality Intelligence`).
- `M backend/app/qa/__init__.py` — 1-byte newline diff.
- `?? QUALILENS_EXISTING_CODEBASE_AUDIT.md` — pre-existing audit markdown file.

**Handling rule for Phase 7 Step B:**
- `README.md` (and `frontend/README.md`, if aligned) will be updated cleanly for Phase 7 demo/documentation readiness if approved.
- `backend/app/qa/__init__.py` and `QUALILENS_EXISTING_CODEBASE_AUDIT.md` remain untouched unless explicitly requested otherwise.

---

## 2. Phase 5 Follow-Up & Defect Review Findings

Inspection of Phase 5 & Phase 6 artifacts surfaced concrete items for focused Phase 7 verification and minimal fixes:

1. **Quarantine Duplication on Partial-Seed Recovery (`backend/dagster_pipeline/assets.py:143-153, 332-348`):**
   - If `initial_50k_seed_job` fails during `complaint_embeddings_index` (or `retrieval_quality_evaluation`) and is re-run before a `PipelineRunMetric(status="success")` row exists, `complaints` and `complaint_embeddings` skip duplicates cleanly, **but** `loaded_complaints_ledger` executes `db.bulk_insert_mappings(PipelineQuarantineRecord, q_chunk)` (`assets.py:346`) unconditionally, creating duplicate rows in `pipeline_quarantine_records`.
   - `embedding_backfill_job` (`definitions.py:60-64`) avoids re-running Asset 3 when resuming embeddings, so documenting `embedding_backfill_job` AND adding an idempotent `synthetic_record_id` pre-check before inserting `PipelineQuarantineRecord` in `initial_seed` mode resolves partial-seed re-run idempotency cleanly.
2. **Dagster Context Deprecation Warnings (`backend/dagster_pipeline/assets.py:324, 546, 547, 559`):**
   - `pytest` reports 20+ Dagster warnings calling `context.run_id` and `context.dagster_run` instead of `context.run.run_id` and `context.run.job_name`. Updating those 4 attribute lookups removes noise without changing runtime behavior.
3. **Retrieval Evaluation Query-Level Audit (`backend/app/data_eng/eval_queries.json:1-109`, `retrieval_eval.py:85-178`):**
   - Phase 5 verified aggregate metrics (`Recall@5=0.8667`, `Recall@10=0.8667`, `MRR=0.8667`, `planted_anomaly_recall_at_5=1.0`), meaning 2 of the 15 benchmark queries missed in top-10. Phase 7 will query `pipeline_run_metrics.eval_metrics->'per_query'` from live PostgreSQL to inspect exact per-query ranks/misses and confirm whether misses stem from expected lexical phrasing vs. an actual retrieval issue.
4. **Embedding Revision Consistency (`backend/app/services/embeddings.py:10-18`, `retrieval.py:46-63`, `docker-compose.yml:24-69`):**
   - `DEFAULT_EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"` and `DEFAULT_EMBEDDING_MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"` are defined in `embeddings.py:10-11` and `backend/.env.example:16-17`, while `docker-compose.yml` does not explicitly set `EMBEDDING_MODEL_NAME` / `EMBEDDING_MODEL_REVISION` in container `environment:`. Phase 7 will verify via live SQL + API response that all stored rows in `complaint_embeddings` match the query embedder `(model_name, model_version, vector_dimension)` and optionally pin env defaults explicitly in `docker-compose.yml`.
5. **Unused Legacy Frontend Files (`frontend/src/components/ComplaintForm/RiskAssessmentPanel.jsx`, `frontend/src/App.css`, Vite starter SVGs):**
   - `RiskAssessmentPanel.jsx` was superseded by `QARiskPanel.jsx` in Phase 6 (`ComplaintForm.jsx` and `ComplaintDetailView.jsx` import `QARiskPanel.jsx`). Phase 7 will confirm zero imports and remove dead starter/legacy files cleanly so future maintainers aren't confused.
6. **Live Browser UI Verification Was Blocked in Phase 6:**
   - Chrome DevTools MCP could not connect (`DevToolsActivePort` missing). Live HTTP/CORS/PostgreSQL checks succeeded, **but real visual Chrome interaction, layout inspection, and browser `fetch` preflight execution have not yet occurred** and will be covered via the structured user manual walkthrough after Step B.

---

## 3. Planned Phase 7 Tasks (Ordered Execution Plan)

### Task 1 — Phase 5 Follow-Up Verification & Partial-Seed Idempotency Fix
- **Scope & Rationale:**
  - Verify live `pipeline_run_metrics.eval_metrics->'per_query'` breakdown for all 15 queries in `eval_queries.json` against PostgreSQL (`qualilens`).
  - Verify exact `(model_name, model_version, vector_dimension)` parity between all stored `complaint_embeddings` rows and `POST /api/complaints/search/semantic` responses, plus verify rejection/empty match when querying an incompatible `model_version`.
  - Fix duplicate `PipelineQuarantineRecord` inserts on partial-seed recovery in `loaded_complaints_ledger` and replace deprecated `context.run_id` / `context.dagster_run` in `assets.py` (with helper fallback if `context.run` is absent in ephemeral contexts).
- **Relevant Files / Modules:**
  - `backend/dagster_pipeline/assets.py`
  - `backend/tests/test_synthetic_pipeline.py`
  - `docker-compose.yml` (optional explicit `EMBEDDING_MODEL_NAME` / `EMBEDDING_MODEL_REVISION` env defaults)
  - Live `qualilens_postgres` (`pipeline_run_metrics`, `complaint_embeddings`) & `qualilens_backend`
- **Acceptance Criteria:**
  - Re-running `initial_seed` after a simulated mid-pipeline failure produces zero duplicate `PipelineQuarantineRecord` rows for already-quarantined `synthetic_record_id` values.
  - Zero Dagster `run_id` / `dagster_run` deprecation warnings remain in `pytest`.
  - Query-level report documents exact hit/miss ranks for `Q01`–`Q15` and confirms `model_name`, `model_version` (`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`), and `vector_dimension` (`384`) match across stored rows and live search responses.
- **Tests / Verification Method:**
  - Extend `test_synthetic_pipeline.py` (`MOCKED_DB`) to assert quarantine non-duplication on re-execution after interrupted seed.
  - Run live `psql` inspection queries on `qualilens_postgres` (`complaint_embeddings`, `pipeline_run_metrics`) and live `POST /api/complaints/search/semantic` checks (including mismatched `model_version` check).
- **Dependencies / Order:** Run **first**, so any backend/pipeline defect is fixed before the final regression suite.

### Task 2 — Targeted Cleanup & Integration Defect Fixes
- **Scope & Rationale:**
  - Audit and remove confirmed dead files (`frontend/src/components/ComplaintForm/RiskAssessmentPanel.jsx`, unused starter `frontend/src/App.css`, unused starter `frontend/src/assets/hero.png` / `react.svg` after verifying zero imports).
  - Verify live backend container (`qualilens_backend`) reflects all Phase 6/7 backend updates cleanly and inspect `frontend/.env` + `backend/.env` alignment for local demo startup (`DATABASE_URL` pointing to `localhost:5440/qualilens` vs legacy `aivoa` noted accurately in docs).
  - Fix any runtime defects surfaced during live end-to-end API/UI smoke checks (intake save/duplicate conflict, ledger pagination/filters, `PATCH /qa-review`, semantic search).
- **Relevant Files / Modules:**
  - `frontend/src/components/ComplaintForm/RiskAssessmentPanel.jsx` (remove if zero references)
  - `frontend/src/App.css`, `frontend/src/assets/*` (remove only unreferenced starter assets)
  - Only affected application files if an integration defect is found (no refactors or new features)
- **Acceptance Criteria:**
  - `oxlint` reports 0 errors and 0 warnings; `vite build` succeeds without broken asset references.
  - Dead/duplicate legacy component `RiskAssessmentPanel.jsx` no longer misleads contributors.
- **Tests / Verification Method:**
  - Repo-wide import grep (`rg`) before removal, followed by `npm run lint`, `npm test`, and `npm run build`.
- **Dependencies / Order:** Execute after Task 1, prior to running final regression checks.

### Task 3 — Documentation & Demo Readiness (`README.md`, `frontend/README.md`, `docs/CHECKLIST.md`)
- **Scope & Rationale:**
  - Replace outdated pre-existing draft claims in `README.md` (and align `frontend/README.md`) so setup, architecture, environment variables, migrations, Dagster jobs, semantic search, and known limitations match the actual implemented Phases 1–6 codebase.
  - Remove unsupported compliance language (e.g., rewrite *"compliant QMS database"* -> *"persistent PostgreSQL QMS ledger (preliminary QA decision support only; not a 21 CFR Part 11 validated QMS)"*).
  - Document:
    - Real LangGraph + Option A grounding + deterministic `evaluate_qa_risk` rubric + deterministic `completeness_check_node`
    - Alembic migrations (`alembic upgrade head` across `0001`, `0002`, `0003`) instead of stale `init_db` / `test_pipeline.py`
    - Phase 5 Docker Compose stack (`pgvector/pgvector:pg15` on `:5440`, FastAPI `:8000`, Dagster `:3000`), Dagster jobs (`initial_50k_seed_job`, `nightly_incremental_job`, `embedding_backfill_job`), and pinned HF model (`sentence-transformers/all-MiniLM-L6-v2@1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, 384-dim)
    - Phase 6 workspace views (`#intake`, `#ledger`, `#search`), human QA override workflow (`PATCH /api/complaints/{id}/qa-review`), and synthetic data distinction (`SYNTHETIC DEMO` badges)
    - Exact known limitations (session-only extraction quote provenance, placeholder `actor="qa_reviewer_unauthenticated"`, plain-text `.eml`, no OCR on scanned PDFs, unverified live Groq extraction without API call / browser walkthrough pending user verification)
    - Update `docs/CHECKLIST.md` Phase 7 items concisely to match this integration/verification/demo-readiness scope without altering Phases 1–6 statuses.
- **Relevant Files / Modules:**
  - `README.md`
  - `frontend/README.md`
  - `docs/CHECKLIST.md`
- **Acceptance Criteria:**
  - Every CLI command, endpoint, env var, migration command, and workflow step in `README.md` exists and matches the codebase verbatim.
  - Zero unsupported regulatory/compliance claims remain.
- **Tests / Verification Method:**
  - Cross-check all referenced file paths, env vars (`.env.example`), Docker Compose service names, Alembic revision IDs, and npm/pytest commands against the repo.
- **Dependencies / Order:** After Tasks 1–2 so documented test counts, behavior, and file trees reflect the final state.

### Task 4 — Final Integrated Regression Suite & Live Service Verification (Antigravity)
- **Scope & Rationale:**
  - Run the project's existing regression checks without adding redundant frameworks:
    1. Backend `pytest -v` (all unit, migration, QA rubric, synthetic pipeline, semantic retrieval, CORS `PATCH`, and server-side list filter tests — mocked LLM/SQLite labeled as such).
    2. Frontend `npm run lint` (`oxlint`), `npm test` (`vitest run`), and `npm run build` (`vite build`).
    3. Live integration checks against Docker Compose (`qualilens_postgres`, `qualilens_backend`, `qualilens_dagster`) and running Vite frontend (`:5173`):
       - `GET /health`
       - `GET /api/complaints` (filters: `severity`, `qa_review_status`, `is_synthetic=false`, `is_synthetic=true`, `q`, `limit`, `offset`)
       - `POST /api/complaints/{id}/save` (idempotent repeat `200`, `409 DUPLICATE_COMPLAINT` check or valid test record + cleanup/note, or non-destructive validation `422`)
       - `OPTIONS` + `PATCH /api/complaints/{id}/qa-review` + `GET /api/complaints/{id}/audit` (and restore synthetic record state cleanly)
       - `POST /api/complaints/search/semantic` (real pgvector HNSW query, filter flags, pinned model/revision parity, incompatible `model_version` returning 0 hits)
       - Live `psql` checks for `alembic current`, `vector` extension, `ix_complaint_embeddings_hnsw`, `pipeline_run_metrics`, and untouched legacy `aivoa` DB.
       - Optional: if Chrome DevTools MCP becomes available or if live Groq API key in `backend/.env` is valid and intended for a non-destructive 1-call smoke test, check explicitly and report exact result separately (never fabricate).
- **Relevant Files / Modules:**
  - Existing backend `backend/tests/*` and frontend `frontend/src/test/qualilens.test.jsx`
  - Docker services (`db`, `backend`, `dagster`) and Vite (`:5173`)
- **Acceptance Criteria:**
  - Backend `pytest -v`: 100% pass, 0 failures.
  - Frontend `oxlint`: 0 errors, 0 warnings; `vitest run`: 100% pass; `vite build`: exit 0.
  - All live PostgreSQL, FastAPI, Dagster UI (`:3000`), and Vite (`:5173`) health/endpoint checks pass cleanly after final edits.
- **Dependencies / Order:** Must run **last**, strictly after all code/doc edits in Tasks 1–3.

---

## 4. Separation of Verification Responsibilities

### 4.1 Verification Performed by Antigravity (Automated + CLI Live Service Checks)
- Automated Python tests (`pytest -v` with mocked LLM / SQLite DB / mock embedder, labeled `MOCKED` / `MOCKED_DB`).
- Automated JavaScript/React tests (`vitest run` with mocked `fetch`, labeled `MOCKED_API`), static lint (`oxlint`), and production bundle build (`vite build`).
- Live Docker service verification (`alembic current`, `psql` checks on `qualilens` & legacy `aivoa`, Dagster service/metrics inspection, real Hugging Face model revision parity, `POST /api/complaints/search/semantic` via pgvector HNSW, `GET /api/complaints` server-side filtering & pagination, `OPTIONS` CORS `PATCH` preflight, and `PATCH /qa-review` + `/audit` persistence).
- **Explicit limitation:** HTTP `200` and `curl`/`Invoke-RestMethod` responses prove API and database correctness only—they do **not** prove React rendering, CSS responsiveness, focus visibility, or browser UX in Chrome unless a real browser walkthrough succeeds.

### 4.2 End-to-End Manual Browser Verification Plan (To Be Executed by User After Phase 7)
Once Phase 7 Step B finishes, the user can verify Phases 1–7 end-to-end in a single browser session (`http://localhost:5173` frontend, `http://localhost:8000` backend, `http://localhost:3000` Dagster UI):

1. **Setup & Health Check:**
   - Open `http://localhost:3000` (confirm Dagster shows `initial_50k_seed_job`, `nightly_incremental_job`, and `embedding_backfill_job`) and `http://localhost:5173` (confirm QualiLens loads with 3 top tabs: `Intake & Copilot`, `QMS Complaint Ledger`, `Semantic Retrieval`).
2. **Intake, Extraction, Evidence Grounding, Upload & Save (`#intake`):**
   - Upload `sample-docs/apollo_pharmacy_complaint.pdf` (or paste complaint text / `.txt` / `.eml` file via drag-and-drop `FileUploadZone`).
   - Confirm extracted fields show **Verified Source Quote · p.N** with expandable verbatim quotes, `Complaint Type` displays **Model-Inferred** (not verbatim quote), and any unquoted/missing-quote candidate appears in **Quarantined Candidates & Extraction Warnings** without auto-filling the form field.
   - Verify **Completeness Banner** highlights any missing traceability fields (`product_name`, `batch_lot_number`, `complaint_description`).
   - Test an edit correction in Copilot chat (e.g., updating batch or quantity) and verify untouched verified fields and provenance remain intact.
   - Test validation & save: attempt saving if required field is cleared (verify inline warning), restore required fields, click **Commit to QMS Ledger**, verify **Saved to QMS Ledger** banner + **Open in QMS Ledger & QA Review** CTA.
   - Test duplicate guard: click **New Draft / Reset**, submit identical payload/file again, confirm `409 DUPLICATE_COMPLAINT` banner displays **Inspect Existing Record** linking directly to the original saved record.
   - *(Optional negative checks)*: upload a `.exe`/fake-header `.pdf` or scanned/empty PDF to verify structured `415`/`422` error banner renders in Copilot Chat without crashing.
3. **QMS Complaint Ledger, Filters, Detail, QA Override & Audit History (`#ledger`, `#ledger/:id`):**
   - Switch to **QMS Complaint Ledger**; confirm `47,070+` records appear with `SYNTHETIC DEMO · SYN-42-*` badges on synthetic rows and `Real Record` badge on your newly saved complaint.
   - Test server-side filters: switch **Dataset Scope** to `Real Records Only` (confirm only real complaints appear), switch back to `All`, filter by **Effective Severity** (`Critical`), **QA Review Status**, and search `q` (`SYN-ANOM-VIAL-07`); paginate with **Next** / **Previous** and verify range counts update accurately.
   - Click **Inspect / Review** on both a real saved complaint and a synthetic demo complaint:
     - Confirm **Synthetic Benchmark Record** banner appears on synthetic records.
     - Confirm **Provenance Scope Notice** explicitly discloses that intake quote provenance is session-only and not persisted in the database.
     - Confirm three separate cards appear: **Effective Severity**, **AI / Deterministic Preliminary**, and **Human QA Review**.
   - In **Human QA Review & Severity Override**, select `Override Severity (QA Overridden)`, choose a new severity, leave **Override Reason** blank, submit -> confirm client-side validation error blocks submission.
   - Enter a rationale and submit -> confirm **Effective Severity** updates (`Authoritative: Human QA Override`), **AI / Deterministic Preliminary** remains unchanged, no CORS/network error occurs, and **Record Audit History** appends new `qa_reviewer_unauthenticated` entries.
4. **Semantic Complaint Retrieval (`#search`):**
   - From Detail view click **Find Similar Complaints**, and also run a manual search on **Semantic Retrieval** (e.g., `"cracked sterile vial particulate"` with `Top-K = 5`).
   - Confirm similarity %, `Effective` vs `Prelim` severity, `sentence-transformers/all-MiniLM-L6-v2` + revision `1110a243fdf4`, vector dimension (`384`), query latency (`ms`), and `SYNTHETIC DEMO` pills render accurately; test toggling **Include synthetic demo records** off vs. on; click **Open Record** to jump to `#ledger/:id`.
5. **Responsive & Accessibility Check:**
   - Resize browser width to ~`390px` (mobile) and `~768px` (tablet): confirm Intake dual-column stacks cleanly without clipping, Ledger switches to stacked mobile cards without horizontal page overflow, and keyboard `Tab` / `Enter` navigation reaches tabs, upload dropzone, form controls, and QA review controls with visible focus rings.

---

## 5. Planned Final Handoff Format (For Step B Completion)

At the end of Phase 7 Step B, the final handoff report will use this exact structure:
1. **What Changed:** Bullet list of every modified/removed file across backend, Dagster, frontend, and documentation.
2. **Tests & Checks Executed:** Exact commands, pass/fail counts, timing, and warnings for `pytest -v`, `oxlint`, `vitest run`, and `vite build`.
3. **Live Verified vs. Mocked Verification:** Explicit separation of live PostgreSQL/pgvector/Dagster/HTTP checks vs. mocked unit/API/component tests vs. manual Chrome UI steps reserved for user walkthrough (plus any Phase 5 per-query retrieval and model-revision audit outputs).
4. **Known Limitations & Items for User Verification:** Non-persisted quote provenance disclosure, placeholder `qa_reviewer_unauthenticated`, non-OCR PDFs, and the user browser checklist.
5. **Commits Created:** Phase 7 commit hashes and messages.
6. **Pre-Existing Uncommitted Changes Left Untouched:** Exact `git status` paths preserved without modification.

---

## 6. Decisions / Confirmations Needed Before Step B
1. Approve fixing duplicate `PipelineQuarantineRecord` inserts on interrupted `initial_seed` re-runs and updating deprecated `context.run_id` / `context.dagster_run` calls in `backend/dagster_pipeline/assets.py`.
2. Approve removing unused legacy/starter frontend files (`frontend/src/components/ComplaintForm/RiskAssessmentPanel.jsx`, unreferenced `frontend/src/App.css`, unused starter SVGs if confirmed unimported).
3. Approve replacing the pre-existing uncommitted draft in `README.md` (and aligning `frontend/README.md`) with accurate Phase 1–6 setup/demo/architecture docs and committing those doc updates in Phase 7 (while keeping `backend/app/qa/__init__.py` and `QUALILENS_EXISTING_CODEBASE_AUDIT.md` untouched).
4. Confirm whether Phase 7 Step B should run a single live Groq extraction smoke test (using `backend/.env`'s `GROQ_API_KEY`) or keep LLM testing mocked and leave live Groq extraction for the user's manual browser walkthrough.
