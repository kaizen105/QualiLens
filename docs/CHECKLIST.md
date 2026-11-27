# QualiLens Master Development Checklist

Status legend:
- `done`: Implemented and verified.
- `partial`: Partially implemented or verified only under mocked conditions.
- `blocked`: Blocked by external dependency / credential / missing prerequisite.
- `deferred`: Out of scope for current phase; scheduled for a later phase.
- `todo`: Not yet started.

---

## Phase 1: Fail Loudly & Core Reliability Fixes
- [x] `done` Typed `PipelineError` and `LLMTelemetryEntry` in `ComplaintState` (`backend/app/graph/state.py`)
- [x] `done` Short-circuit LangGraph to `END` when critical routing/extraction error occurs (`backend/app/graph/graph.py`)
- [x] `done` Stop swallowing errors in `nodes.py`; fixed constant failure `chat_reply` strings (`backend/app/graph/nodes.py`)
- [x] `done` Partial-failure policy: return extracted fields + `warnings` + `risk_severity="Unavailable"` when post-extraction nodes fail (`backend/app/graph/nodes.py`)
- [x] `done` Real `fallback_model` retry, typed exceptions, env-configurable models, and latency/token telemetry (`backend/app/services/llm_client.py`)
- [x] `done` Remove unused `get_db` dependency from `POST /api/complaints/message` (`backend/app/api/routes.py`)
- [x] `done` Chunked streaming upload size limit (`MAX_UPLOAD_MB`, default 10 MB -> `413 FILE_TOO_LARGE`) (`backend/app/api/routes.py`)
- [x] `done` Extension + magic-byte validation (`415 UNSUPPORTED_MEDIA_TYPE`), UTF-8 check (`400 INVALID_FILE_CONTENT`) (`backend/app/api/routes.py`)
- [x] `done` Scanned PDF (`422 SCANNED_PDF_UNSUPPORTED` below `MIN_PDF_TEXT_CHARS=50`), encrypted PDF (`422 PDF_ENCRYPTED`), corrupt PDF (`422 PDF_CORRUPT`) (`backend/app/api/routes.py`)
- [x] `done` Restrict CORS via `CORS_ALLOWED_ORIGINS` (`backend/app/main.py`)
- [x] `done` Remove `str(e)` / `traceback.print_exc()` leak in `save_complaint` (`backend/app/api/routes.py`)
- [x] `done` Add `backend/requirements-dev.txt` (`pytest`, `httpx`, `reportlab`) and `backend/pytest.ini`
- [x] `partial` Mocked unit & API reliability test suite (`30` tests passing with MOCKED LLM; live Groq & live Postgres still require live verification)
- [ ] `deferred` `.eml` RFC 822 / MIME header & attachment parsing (currently plain-text UTF-8 only)

## Phase 2: Backend Engineering
- [x] `done` Pydantic request validation (`ComplaintCreate`) on `POST /api/complaints/{id}/save` requiring `product_name` and `complaint_description` (`backend/app/models/schemas.py`)
- [x] `done` Preserve month-level dates (`March 2026` -> `2026-03`) without inventing days; preserve and flag unparseable date text in `date_warnings` (`backend/app/services/dedup.py`, `backend/app/models/schemas.py`)
- [x] `done` Deterministic deduplication (`dedup_hash`) with explicit 6-field normalization, conservative missing-anchor handling, same-ID idempotency (`200`), and conflict/duplicate (`409`) (`backend/app/services/dedup.py`, `backend/app/api/routes.py`)
- [x] `done` Replace mocked `GET /api/complaints/{id}` with real DB lookup + `404 COMPLAINT_NOT_FOUND` (`backend/app/api/routes.py`)
- [x] `done` Implement `GET /api/complaints` listing with pagination (`limit` default 25 / max 100, `offset`), `q` search on product/batch, and `status` filter (`backend/app/api/routes.py`)
- [x] `done` Append-only `complaint_audit_logs` table recording atomic system record-creation events (`actor="system"`) + `GET /api/complaints/{id}/audit` (`backend/app/models/complaint.py`, `backend/app/api/routes.py`)
- [x] `done` Database indexes, unique `dedup_hash` constraint, and Alembic baseline/upgrade migration supporting fresh and legacy schemas with duplicate pre-check (`backend/alembic.ini`, `backend/migrations/versions/0001_baseline_and_phase2.py`)
- [x] `done` Replace deprecated Pydantic v2 class-based `Config` with `ConfigDict(from_attributes=True)` (`backend/app/models/schemas.py`)
- [x] `partial` Isolated SQLite persistence, retrieval, dedup, rollback, and migration tests (`18` Phase 2 tests passing; live PostgreSQL `alembic upgrade head` requires running Postgres)

## Phase 3: AI Engineering & LangGraph
- [x] `done` Native JSON mode with narrow unsupported-`response_format` 400 fallback + system/user role separation (`backend/app/services/llm_client.py`)
- [x] `done` Strict Pydantic extraction schemas (`extra="forbid"`) & `parse_and_validate_llm_output` rejecting malformed/invalid types (`backend/app/graph/extraction_schemas.py`, `backend/app/graph/utils.py`)
- [x] `done` Separate source facts (`facts`) from model-inferred classifications (`model_interpretations`) and preserve month-level dates in prompts (`backend/app/graph/prompts.py`, `backend/app/graph/state.py`)
- [x] `done` Option A deterministic evidence quote verification (whitespace/case normalization only, no fuzzy matching) quarantining unverified/missing quotes into `unverified_candidates` + `warnings` (`backend/app/graph/grounding.py`)
- [x] `done` Prompt injection defense-in-depth: role isolation, `<untrusted_complaint_data>` escaping, heuristic scanner, strict schema whitelist, and deterministic completeness (`backend/app/graph/grounding.py`, `backend/app/graph/prompts.py`)
- [x] `done` Deterministic `completeness_check_node` without LLM calls + provenance survival across `edit` merges (`backend/app/graph/nodes.py`)
- [x] `done` Page-numbered PDF text output `[PAGE N]` for page-level citations (`backend/app/api/routes.py`)
- [x] `partial` Mocked extraction, schema-validation, quarantine, injection, retry, and save-compatibility test suite (`12` new Phase 3 tests passing with MOCKED LLM; live Groq verification pending)

## Phase 4: Pharmaceutical QA & Regulatory Grounding
- [x] `done` Canonical 11-category pharmaceutical complaint taxonomy with deterministic signal precedence (`backend/app/qa/taxonomy.py`)
- [x] `done` Deterministic, explainable preliminary risk rubric (`evaluate_qa_risk`) handling boundaries, missing traceability, conflicting/unverified evidence, and advisory regulatory flags (`backend/app/qa/risk_rubric.py`)
- [x] `done` MedDRA / Pharmacovigilance overlap advisory note (no bundled dictionary or MSSO license assumed) (`backend/app/qa/taxonomy.py`)
- [x] `done` LLM proposes structured `QASignalProposal` signals only; deterministic fallback runs on verified facts + degraded-LLM warning if signal LLM fails (`backend/app/graph/nodes.py`, `backend/app/graph/prompts.py`)
- [x] `done` Dedicated `PATCH /api/complaints/{id}/qa-review` preserving preliminary `risk_severity`/`qa_assessment`, enforcing `qa_override_reason` (`422`), computing `effective_severity`, and writing atomic `ComplaintAuditLog` entries (`backend/app/api/routes.py`, `backend/app/models/schemas.py`)
- [x] `done` Alembic migration `0002_phase4_qa_grounding` adding QA columns with clean upgrade/downgrade (`backend/migrations/versions/0002_phase4_qa_grounding.py`)
- [x] `partial` Deterministic rubric & QA integration tests (`11` new Phase 4 tests passing with MOCKED LLM / isolated SQLite; live Groq & live Postgres verification pending)
- [ ] `deferred` Batch/product master traceability & full CAPA workflow module

## Phase 5: Synthetic Data & Data Engineering
- [x] `done` Deterministic 50,000 synthetic complaint cohort generator (`clean`, `exact_duplicate`, `near_duplicate`, `incomplete_traceability`, `anomaly_sterile_vial`, `anomaly_stability_tab`, `malformed/contradictory`) + incremental generator (`backend/app/data_eng/synthetic_generator.py`)
- [x] `done` Pinned Hugging Face `sentence-transformers/all-MiniLM-L6-v2` (384-dim, rev `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`) embedder + canonical text + vector validation (`backend/app/services/embeddings.py`)
- [x] `done` PostgreSQL `pgvector` extension (`0.8.7`), separate `complaint_embeddings` table with HNSW cosine index (`ix_complaint_embeddings_hnsw`), quarantine/run-metrics tables, and Alembic migration `0003` (`backend/app/models/complaint.py`, `backend/migrations/versions/0003_phase5_pgvector_and_pipeline.py`)
- [x] `done` Dockerized Dagster orchestration (`initial_50k_seed_job`, `nightly_incremental_job`, `embedding_backfill_job`) verified live against `pgvector/pgvector:pg15` (`47,070` complaints & `47,070` vectors indexed, `905` quarantined, idempotent re-run verified) (`backend/dagster_pipeline/assets.py`, `backend/dagster_pipeline/definitions.py`, `docker-compose.yml`)
- [x] `done` Retrieval quality benchmark (`eval_queries.json`, Recall@5 `0.8667`, Recall@10 `0.8667`, MRR `0.8667`, planted-anomaly Recall@5 `1.0`) and `POST /api/complaints/search/semantic` endpoint (`backend/app/data_eng/retrieval_eval.py`, `backend/app/services/retrieval.py`, `backend/app/api/routes.py`)

## Phase 6: Frontend QA Workbench, Evidence/Risk Review & Semantic Retrieval UI
- [x] `done` Modular API client & Redux state slices (`complaint`, `chat`, `ledger`, `semanticSearch`) with persistent draft UUID & structured error/retry handling (`frontend/src/api/complaintsApi.js`, `frontend/src/store/`)
- [x] `done` Intake & Evidence Workbench surfacing verified source quotes/`[PAGE N]`, quarantined `unverified_candidates`, `warnings`, `model_interpretations`, and manual required-field editing (`frontend/src/components/ComplaintForm/`)
- [x] `done` Copilot Chat wiring drag-and-drop `FileUploadZone` (`.pdf,.txt,.eml`), `data.warnings`, structured retryable errors, and removal of unused `Loader2` (`frontend/src/components/CopilotChat/`)
- [x] `done` QMS Complaint Ledger & Detail view with server-side filters (product/batch/synthetic search, status, effective severity, QA review status, real vs synthetic scope) and explicit non-persisted session provenance disclosure (`frontend/src/components/Ledger/`, `backend/app/api/routes.py`)
- [x] `done` Separate AI preliminary vs human reviewer severity vs effective severity panel + controlled `PATCH /qa-review` override form + CORS `PATCH` support + audit timeline (`frontend/src/components/ComplaintForm/QARiskPanel.jsx`, `frontend/src/components/Ledger/QAReviewControlPanel.jsx`, `backend/app/main.py`)
- [x] `done` Semantic Complaint Search UI (`POST /api/complaints/search/semantic`) with top-k, similarity %, model/version/latency metadata, and persistent `SYNTHETIC DEMO` labeling (`frontend/src/components/Search/SemanticSearchView.jsx`)
- [x] `done` Automated Vitest + React Testing Library test suite, `oxlint` clean check, and `vite build` (`frontend/src/test/qualilens.test.jsx`)

## Phase 7: Final Integration, Verification & Demo Readiness
- [x] `done` Phase 5 follow-up audit: fixed duplicate `PipelineQuarantineRecord` inserts across partial-seed re-runs, resolved Dagster `context.run` deprecation warnings, inspected per-query eval misses (`Q08`, `Q11`), and verified pinned HF model/revision parity across stored and query embeddings (`backend/dagster_pipeline/assets.py`, `backend/tests/test_synthetic_pipeline.py`)
- [x] `done` Removed dead legacy/starter frontend files (`RiskAssessmentPanel.jsx`, `App.css`, starter SVGs/PNG) and verified zero references (`frontend/src/`)
- [x] `done` Added optional live Groq extraction smoke test skipped unless `RUN_LIVE_GROQ_SMOKE=1` (`backend/tests/test_live_groq_smoke.py`)
- [x] `done` Aligned `README.md`, `frontend/README.md`, and consolidated user walkthrough documentation (`README.md`, `docs/phase7_plan.md`)
- [x] `done` Final integrated regression suite (`pytest`, `oxlint`, `vitest`, `vite build`) and live Docker/PostgreSQL/CORS verification; browser visual walkthrough queued for user sign-off

## Phase 8: Testing, Security & Deployment
- [ ] `todo` Authentication & RBAC (JWT)
- [ ] `todo` Frontend component test suite (`vitest`) & CI/CD pipeline
