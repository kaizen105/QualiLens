# QualiLens

**Evidence-Grounded Pharmaceutical Complaint Intelligence Platform**

> *QA decision support for pharmaceutical complaint intake, evidence grounding, deterministic risk triage, human QA review, and semantic retrieval.*

QualiLens is a pharmaceutical complaint intake, triage, and retrieval workbench. It combines PyMuPDF document extraction, evidence-grounded LangGraph/Groq parsing, deterministic pharmaceutical QA risk scoring, controlled human QA review overrides, PostgreSQL + `pgvector` semantic similarity search, and Dagster synthetic batch pipelines.

- **Live Web App (Vercel):** https://quali-lens.vercel.app/
- **Live API & Swagger Docs (Render):** https://qualilens.onrender.com/docs (`/health`: https://qualilens.onrender.com/health)
- **Live Database:** Neon PostgreSQL + `pgvector` (47,070 records, 384-dim HNSW cosine index)

> **Decision-Support Disclaimer:** QualiLens provides preliminary QA decision support only. Automated classifications and risk tiers do not perform final batch disposition, close investigations, replace a validated Quality Management System (QMS), or constitute 21 CFR Part 11 electronic signatures. Verified source quotes and human QA review remain authoritative.

---

## 1. Project Overview

Pharmaceutical complaint inputs arrive from hospitals, pharmacies, distributors, and patients as unstructured PDFs, plain-text logs, or emails. QualiLens helps QA teams process and inspect those complaints without silent AI hallucinations:

- **Option A Fact Grounding:** Extracted source facts require verbatim evidence quotes (whitespace/case normalized, no fuzzy matching). Unquoted or mismatched candidates are withheld in `unverified_candidates` and flagged with warnings rather than auto-populated as verified facts.
- **Deterministic Traceability & Risk Rubric:** Completeness checks and preliminary QA severity (`Critical`, `Major`, `Minor`, or `Unavailable` on post-extraction failure) are computed deterministically (`evaluate_qa_risk`), separating source facts from model-inferred categories (`model_interpretations`) and human reviewer overrides (`qa_reviewer_severity`).
- **Authoritative Human Override & Audit Trail:** QA specialists can confirm or override preliminary severity via `PATCH /api/complaints/{id}/qa-review` with a mandatory override rationale (`qa_override_reason`), preserving the original preliminary AI/deterministic assessment while writing append-only `complaint_audit_logs` entries.
- **50k Synthetic Data Pipeline & `pgvector` Retrieval:** A Dockerized Dagster workflow generates deterministic synthetic cohorts, validates and deduplicates records, embeds them using a pinned Hugging Face model, indexes them in PostgreSQL `pgvector` (HNSW cosine index), and serves `POST /api/complaints/search/semantic`.

---

## 2. Core Capabilities

- **Multi-Modal Complaint Ingestion (`POST /api/complaints/message`)**:
  - Supports raw text plus bounded uploads (`MAX_UPLOAD_MB`, default 10 MB) for `.pdf` (via PyMuPDF with `[PAGE N]` markers; encrypted, corrupt, and image-only/scanned PDFs rejected cleanly with HTTP `422`), `.txt`, and `.eml` (plain-text UTF-8).
  - Prompt-injection defense-in-depth (`<untrusted_complaint_data>` boundary escaping, heuristic detection warnings, strict Pydantic schemas with `extra="forbid"`, JSON-mode fallback).
- **Evidence-Grounded Extraction & Conversational Edit Merges**:
  - Extracts 11 source facts + inferred `complaint_type` + structured QA signal proposals, while preserving untouched fields and verified provenance across iterative chat corrections.
  - Preserves month-level dates (`March 2026` -> `2026-03`) without fabricating calendar days and records unparseable original date text in `date_warnings`.
- **Deterministic Pharmaceutical QA Triage (`backend/app/qa/`)**:
  - Canonical 10+1 category taxonomy (`taxonomy.py`) and explainable deterministic preliminary rubric (`risk_rubric.py`) computing `uncertainty_level`, `contributing_factors`, `missing_data_impacts`, advisory regulatory flags (`qc_review_required`, `potential_far_evaluation_needed`, `pv_safety_review_needed`, `manual_verification_required`), and MedDRA coding overlap notes.
- **QMS Persistence, Deduplication & Human QA Review (`POST /{id}/save`, `GET /complaints`, `PATCH /{id}/qa-review`)**:
  - Atomic saves with 6-field deterministic `dedup_hash`, same-ID idempotency (`200`), conflict detection (`409` with `existing_complaint_id`), server-side list filtering (`q`, `status`, effective `severity`, `qa_review_status`, `is_synthetic`), and append-only `complaint_audit_logs`.
- **Dagster Data Pipeline & `pgvector` Semantic Search (`POST /api/complaints/search/semantic`)**:
  - Pinned Hugging Face `sentence-transformers/all-MiniLM-L6-v2` (384 dims, revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`), HNSW cosine similarity index (`ix_complaint_embeddings_hnsw`), explicit `(model_name, model_version, vector_dimension)` filtering, and persistent `SYNTHETIC DEMO` labeling (`SYN-42-*`).
- **React + Redux QA Workbench (`frontend/`)**:
  - Unified 3-section interface: **Intake & Copilot (`#intake`)**, **QMS Complaint Ledger & Detail (`#ledger`, `#ledger/:id`)**, and **Semantic Retrieval (`#search`)**.

---

## 3. Technology Stack

| Layer | Technology | Details / Purpose |
| :--- | :--- | :--- |
| **Frontend** | React 19, Redux Toolkit, Vite 8, Tailwind CSS 4, Lucide React | Dark-navy 3-view QA workbench (`complaint`, `chat`, `ledger`, `semanticSearch` slices), Vitest + RTL tests, `oxlint` |
| **Backend API** | FastAPI, Uvicorn, Pydantic v2 | REST endpoints, CORS (`GET`, `POST`, `PATCH`, `OPTIONS`), structured `{code, message, retryable}` errors |
| **AI Orchestration** | LangGraph, LangChain Core, Groq Cloud API | Configurable `GROQ_PRIMARY_MODEL` (`llama-3.1-8b-instant` / `openai/gpt-oss-20b`) & `GROQ_FALLBACK_MODEL` |
| **Document Parsing** | PyMuPDF (`fitz`) | Text PDF extraction with `[PAGE N]` citations + scanned/encrypted/corrupt PDF rejection |
| **QA Grounding** | Deterministic Python Taxonomy & Rubric (`backend/app/qa/`) | Canonical categories, uncertainty/missing-traceability escalation, human override support |
| **Embeddings & Vector Search** | Hugging Face `all-MiniLM-L6-v2` (`sentence-transformers` / `onnxruntime`) + `pgvector` | Pinned @ `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, 384-dim HNSW cosine index; lightweight ONNX mode for low-RAM cloud hosts |
| **Database & Migrations** | PostgreSQL 15+ (`pgvector`), SQLAlchemy 2, Alembic | Migrations `0001` (Phase 2) -> `0002` (Phase 4) -> `0003` (Phase 5 pgvector & pipeline tables) |
| **Batch Orchestration** | Dagster & Dagster Webserver | Dockerized `initial_50k_seed_job`, `nightly_incremental_job`, and `embedding_backfill_job` |
| **Cloud Hosting & Uptime** | Vercel (Frontend), Render Free Python (API), Neon (PostgreSQL + `pgvector`), UptimeRobot | Zero-cost live demo (`requirements-render.txt` + `ONNX_MODEL_FILE`) kept warm via 5-min `/health` pings |

---

## 4. Architecture Overview

```mermaid
flowchart TD
    subgraph Client["Frontend Workbench (React 19 + Redux Toolkit)"]
        IntakeUI["#intake: Intake Form, Evidence & Copilot"]
        LedgerUI["#ledger: Filtered List, Detail, QA Override & Audit"]
        SearchUI["#search: Semantic Retrieval & Similarity Scores"]
    end

    subgraph API["FastAPI Backend (:8000)"]
        MsgEP["POST /api/complaints/message"]
        SaveEP["POST /api/complaints/{id}/save"]
        ListEP["GET /api/complaints & /{id} & /{id}/audit"]
        ReviewEP["PATCH /api/complaints/{id}/qa-review"]
        SearchEP["POST /api/complaints/search/semantic"]
        PyMuPDF["PyMuPDF ([PAGE N]) / UTF-8 Text"]
    end

    subgraph Graph["LangGraph + QA Grounding Pipeline"]
        Router["route_input_node"]
        Extract["extract_new / extract_document / extract_edit_delta"]
        Verify["Option A Quote Verification & Quarantine"]
        Merge["merge_state_node"]
        Risk["risk_assessment_node + evaluate_qa_risk Rubric"]
        Complete["Deterministic completeness_check_node"]
        Reply["generate_reply_node"]

        Router --> Extract --> Verify --> Merge --> Risk --> Complete --> Reply
    end

    subgraph DataEng["Dagster Orchestration (:3000)"]
        Jobs["initial_50k_seed_job / nightly_incremental_job / embedding_backfill_job"]
        Embedder["Pinned HF all-MiniLM-L6-v2 (384-dim)"]
        Jobs --> Embedder
    end

    subgraph Storage["PostgreSQL 15 + pgvector (:5440 -> 5432)"]
        Complaints[(complaints + complaint_audit_logs)]
        Vectors[(complaint_embeddings HNSW + pipeline tables)]
    end

    IntakeUI -->|Text / PDF / EML| MsgEP
    MsgEP --> PyMuPDF --> Router
    IntakeUI -->|Commit| SaveEP --> Complaints
    LedgerUI --> ListEP --> Complaints
    LedgerUI --> ReviewEP --> Complaints
    SearchUI --> SearchEP --> Vectors
    Embedder --> Vectors
```

---

## 5. Repository Structure

```text
aivoa-complaint-system/
├── docker-compose.yml                  # pgvector/pgvector:pg15, FastAPI backend, Dagster services
├── README.md                           # Main platform documentation
├── docs/                               # Phase plans and master checklist
│   ├── CHECKLIST.md
│   └── phase1..phase7 plans
├── sample-docs/                        # Sample PDF test complaint documents
│   ├── apollo_pharmacy_complaint.pdf
│   └── global_distributors_complaint.pdf
├── backend/
│   ├── .env.example                    # Backend env template
│   ├── alembic.ini                     # Alembic configuration
│   ├── dagster.yaml                    # Dagster instance configuration
│   ├── Dockerfile                      # Shared backend/Dagster image
│   ├── pytest.ini
│   ├── requirements.txt                # Full runtime dependencies (including Dagster & sentence-transformers)
│   ├── requirements-render.txt         # Slim web-API dependencies for 512 MB cloud hosts (uses ONNX Runtime)
│   ├── requirements-dev.txt            # Test dependencies (pytest, httpx, reportlab)
│   ├── migrations/
│   │   ├── env.py
│   │   └── versions/
│   │       ├── 0001_baseline_and_phase2.py
│   │       ├── 0002_phase4_qa_grounding.py
│   │       └── 0003_phase5_pgvector_and_pipeline.py
│   ├── app/
│   │   ├── main.py                     # FastAPI app + CORS (GET, POST, PATCH, OPTIONS)
│   │   ├── api/routes.py               # Ingestion, save, list/filter, detail, audit, qa-review, semantic search
│   │   ├── db/session.py               # SQLAlchemy engine & DOCKER_DATABASE_URL precedence
│   │   ├── graph/                      # LangGraph state, prompts, extraction schemas, Option A grounding
│   │   ├── models/                     # ORM models (Complaint, AuditLog, Embedding, Quarantine, RunMetric) & schemas
│   │   ├── qa/                         # Canonical taxonomy & deterministic preliminary risk rubric
│   │   ├── services/                   # Groq LLM client, dedup/date normalization, pinned embedder, retrieval
│   │   └── data_eng/                   # Deterministic 50k synthetic generator & retrieval eval benchmark
│   ├── dagster_pipeline/               # Dagster assets, jobs, and schedules
│   └── tests/                          # Automated backend pytest suite (mocked LLM / isolated SQLite + optional live smoke)
└── frontend/
    ├── .env.example
    ├── index.html
    ├── package.json                    # React 19, Redux Toolkit, Vite 8, Tailwind 4, Vitest, oxlint
    ├── vite.config.js
    ├── public/
    └── src/
        ├── App.jsx                     # 3-tab QA workspace shell + hash sync
        ├── api/complaintsApi.js        # Normalized HTTP API client
        ├── store/                      # complaintSlice, chatSlice, ledgerSlice, semanticSearchSlice
        ├── test/                       # Vitest + React Testing Library suite
        └── components/
            ├── shared/                 # AlertBanner, SeverityBadge, ReviewStatusBadge, SyntheticBadge
            ├── ComplaintForm/          # ComplaintForm, CompletenessBanner, ProvenanceField, UnverifiedCandidatesPanel, QARiskPanel
            ├── CopilotChat/            # CopilotChat, FileUploadZone, ChatInputBar, ChatMessage
            ├── Ledger/                 # ComplaintLedgerView, LedgerFiltersBar, ComplaintDetailView, QAReviewControlPanel, AuditHistoryPanel
            └── Search/                 # SemanticSearchView
```

---

## 6. Prerequisites & Setup

### Prerequisites
- **Docker & Docker Compose** (recommended for full PostgreSQL `pgvector` + Backend + Dagster stack)
- **Python 3.12** (or `>=3.10` for local backend/test execution)
- **Node.js 18+** with `npm` (for local Vite dev server and frontend tests)
- **Groq API Key** from [console.groq.com](https://console.groq.com/) (required for live AI extraction in `#intake`; Ledger, QA Review, and Semantic Retrieval run without Groq calls)

### Option A: Full Docker Stack (PostgreSQL `pgvector` + FastAPI + Dagster)

1. Configure backend environment variables:
   ```powershell
   Copy-Item backend\.env.example backend\.env
   ```
   Set `GROQ_API_KEY` in `backend\.env`. For local non-Docker commands targeting the Compose DB, use:
   ```env
   DATABASE_URL=postgresql://postgres:postgrespassword@localhost:5440/qualilens
   ```
   *(Docker services set `DOCKER_DATABASE_URL=postgresql://postgres:postgrespassword@db:5432/qualilens` inside `docker-compose.yml` so container `.env` mounts cannot override the internal `db` hostname.)*

2. Start PostgreSQL (`pgvector/pgvector:pg15`), FastAPI (`backend`), and Dagster (`dagster`):
   ```powershell
   docker compose up -d --build
   ```
   `qualilens_backend` automatically runs `alembic upgrade head` (`0001` -> `0002` -> `0003`) before starting Uvicorn on `:8000`.

3. Verify services:
   - Backend Health: `http://localhost:8000/health` (`{"status":"ok"}`)
   - OpenAPI Docs: `http://localhost:8000/docs`
   - Dagster UI: `http://localhost:3000`
   - PostgreSQL (`pgvector`): `localhost:5440` (database `qualilens`, user `postgres`)

### Option B: Local Backend Development (Against Docker Postgres)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend Setup

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173`.

### Option C: Free Cloud Deployment (Vercel + Render + Neon)

- **Database (Neon PostgreSQL + `pgvector`):** Provision a free `pgvector` database (`CREATE EXTENSION IF NOT EXISTS vector;`) and optionally mirror the seeded 47,070-row corpus (`~296 MB`) via `pg_dump --no-owner --no-acl` → `psql`.
- **Backend API (Render Python 3 Web Service, Root Directory `backend`):**
  - **Build Command:** `pip install -r requirements-render.txt`
  - **Start Command:** `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT` (or `uvicorn app.main:app --host 0.0.0.0 --port $PORT` once schema is at `0003`)
  - Uses `OnnxEmbedder` automatically (`EMBEDDING_PROVIDER=auto` + `ONNX_MODEL_FILE=onnx/model_quint8_avx2.onnx`) so query embeddings run inside `512 MB` RAM without PyTorch.
- **Frontend (Vercel, Root Directory `frontend`):**
  - Framework preset `Vite` (`npm run build` → `dist`), setting `VITE_API_BASE_URL` to your Render API URL and adding the Vercel origin to `CORS_ALLOWED_ORIGINS` on Render.
- **Uptime Monitoring (UptimeRobot):**
  - Pings `https://qualilens.onrender.com/health` (`GET` / `HEAD`) every 5 minutes so the Render free-tier web service stays warm.

---

## 7. Environment Variables

### Backend (`backend/.env` / Docker Compose)

| Variable | Default / Example | Purpose |
| :--- | :--- | :--- |
| `GROQ_API_KEY` | `your_groq_api_key_here` | Groq Cloud API key for LangGraph extraction/chat |
| `GROQ_PRIMARY_MODEL` | `llama-3.1-8b-instant` (Docker uses `openai/gpt-oss-20b`) | Primary Groq LLM (configure an active model from your Groq account) |
| `GROQ_FALLBACK_MODEL` | `llama-3.3-70b-versatile` (Docker uses `openai/gpt-oss-120b`) | Fallback Groq model on rate-limit/schema retry |
| `GROQ_TIMEOUT_SECONDS` | `30.0` | LLM request timeout |
| `DATABASE_URL` | `postgresql://postgres:postgrespassword@localhost:5440/qualilens` | Host/local SQLAlchemy PostgreSQL URI |
| `DOCKER_DATABASE_URL` | `postgresql://postgres:postgrespassword@db:5432/qualilens` | Container override inside Docker Compose |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed browser origins |
| `MAX_UPLOAD_MB` | `10` | Streaming upload size cap (HTTP `413`) |
| `MIN_PDF_TEXT_CHARS` | `50` | Minimum non-whitespace chars before rejecting scanned PDF (`422`) |
| `EMBEDDING_MODEL_NAME` | `sentence-transformers/all-MiniLM-L6-v2` | Hugging Face SentenceTransformer model ID |
| `EMBEDDING_MODEL_REVISION` | `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` | Pinned Hugging Face commit SHA |
| `EMBEDDING_DIMENSION` | `384` | Expected vector dimensionality |
| `EMBEDDING_BATCH_SIZE` | `128` | Embedding encode batch size |
| `EMBEDDING_PROVIDER` | `auto` (`sentence_transformer`, `onnx`, `hf_inference`) | Auto-selects `sentence_transformers` locally and `OnnxEmbedder` on slim web deploys |
| `ONNX_MODEL_FILE` | `onnx/model.onnx` (or `onnx/model_quint8_avx2.onnx`) | ONNX file resolved from the pinned Hugging Face revision in `onnx` mode |
| `HF_TOKEN` | *(optional)* | Required only if `EMBEDDING_PROVIDER=hf_inference` |
| `SYNTHETIC_SEED` | `42` | Deterministic seed for synthetic generator |
| `INCREMENTAL_BATCH_SIZE` | `500` | Default batch size for `nightly_incremental_job` |

### Frontend (`frontend/.env`)

| Variable | Default / Example | Purpose |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Base URL for QualiLens FastAPI endpoints |

---

## 8. Dagster Synthetic Pipeline & Semantic Retrieval

QualiLens seeds and maintains synthetic complaint data (`is_synthetic=true`, `SYN-42-*`) strictly through Dagster (`http://localhost:3000` or CLI inside `qualilens_dagster`):

- **`initial_50k_seed_job`**: Generates 50,000 deterministic synthetic records (`42,000` clean, `2,500` exact duplicates, `2,000` near-duplicates, `1,500` incomplete traceability, `500` sterile-vial anomaly cluster, `500` stability-tablet anomaly cluster, `1,000` malformed/contradictory quarantined in `pipeline_quarantine_records`), embeds accepted rows in restart-safe chunks, and runs the 15-query benchmark (`eval_queries.json`) storing metrics in `pipeline_run_metrics`. Re-running after completion skips generation cleanly.
- **`nightly_incremental_job`**: Generates incremental batches (default `500`), deduplicates/quarantines, and embeds only newly added complaints.
- **`embedding_backfill_job`**: Resumes/backfills missing or stale embeddings (`complaint_embeddings_index` + `retrieval_quality_evaluation`) without re-running generation/load.

Execute via Docker Dagster if needed:

```powershell
docker exec qualilens_dagster dagster job execute -m dagster_pipeline.definitions -j initial_50k_seed_job
docker exec qualilens_dagster dagster job execute -m dagster_pipeline.definitions -j nightly_incremental_job
docker exec qualilens_dagster dagster job execute -m dagster_pipeline.definitions -j embedding_backfill_job
```

---

## 9. Verification Commands

### Backend Tests (Mocked LLM / Isolated SQLite)

```powershell
cd backend
pytest -v
```

Optional live Groq smoke test (requires valid `GROQ_API_KEY` and network access; skips otherwise):

```powershell
$env:RUN_LIVE_GROQ_SMOKE="1"
pytest tests/test_live_groq_smoke.py -v
```

### Frontend Lint, Tests (Mocked API) & Production Build

```powershell
cd frontend
npm run lint
npm test
npm run build
```

---

## 10. Consolidated End-to-End Demo Walkthrough

1. Open `http://localhost:5173` in a browser (with Docker `db` & `backend` running on `:5440`/`:8000`, and Dagster UI available at `http://localhost:3000`).
2. **Intake & Evidence Grounding (`#intake`)**:
   - Upload `sample-docs/apollo_pharmacy_complaint.pdf` (or paste complaint text / `.txt` / `.eml`) in **QualiLens Extraction Copilot**.
   - Review extracted fields (`Verified Source Quote · p.N` badges with expandable verbatim quotes), check **Model-Inferred** `Complaint Type`, inspect any **Quarantined Candidates & Extraction Warnings**, and review **Preliminary QA Risk Assessment**.
   - Optionally send a chat correction (e.g., updating quantity or lot), confirm delta merge preserves untouched fields, and click **Commit to QMS Ledger** (`200`). Re-submitting the same complaint demonstrates `409 DUPLICATE_COMPLAINT` linking to `existing_complaint_id`.
3. **QMS Complaint Ledger, QA Override & Audit History (`#ledger`, `#ledger/:id`)**:
   - Switch to **QMS Complaint Ledger**; filter by **Dataset Scope** (`All`, `Real Records Only`, `Synthetic Demo Only`), **Effective Severity**, **QA Review Status**, or search `q` (`SYN-ANOM-VIAL-07`).
   - Open a record via **Inspect / Review**, verify separate **Effective Severity**, **AI / Deterministic Preliminary**, and **Human QA Review** cards plus the **Provenance Scope Notice**, then submit a severity override (`qa_overridden` + mandatory **Override Reason**) and verify the updated `effective_severity` and **Record Audit History** timeline (`qa_reviewer_unauthenticated`).
4. **Semantic Retrieval (`#search`)**:
   - Click **Find Similar Complaints** from a complaint detail page (or open **Semantic Retrieval** and query `"cracked glass vial particulate matter"` with Top-K `5`).
   - Inspect similarity scores, model/revision/dimension & latency metadata, toggle **Include synthetic demo records**, and click **Open Record** to inspect any retrieved match.

---

## 11. Known Limitations

- **Session-Only Quote Provenance:** Per-field `field_evidence`, `unverified_candidates`, `model_interpretations`, and extraction `warnings` are verified and surfaced in `#intake`, but are **not persisted** in PostgreSQL on save. Saved record detail (`#ledger/:id`) explicitly discloses this and shows persisted fields, `completeness_check`, `date_warnings`, `qa_assessment`, QA review fields, and audit logs.
- **No Authentication / RBAC / E-Signatures:** `PATCH /api/complaints/{id}/qa-review` records `actor="qa_reviewer_unauthenticated"` as a placeholder until authentication and RBAC are added.
- **File Parsing Scope:** `.pdf` extraction uses PyMuPDF text extraction (scanned image-only PDFs without embedded text return `422 SCANNED_PDF_UNSUPPORTED`; OCR is not included). `.eml` uploads are decoded as plain UTF-8 text without RFC 822 MIME/attachment parsing.
- **Retrieval Benchmark Notes:** Across `eval_queries.json` (`15` labeled queries on the 47k synthetic `pgvector` index), 13/15 hit Rank 1 (`Recall@5=0.8667`, `Recall@10=0.8667`, `MRR=0.8667`, `planted_anomaly_recall_at_5=1.0`). Two misses (`Q08_PHYSICAL_CHIPPED` zero-shot MiniLM ranking overlap and `Q11_COA_INQUIRY` HNSW dense synthetic cluster island miss vs. Rank 1 under exact cosine scan) are documented benchmarks, not tuned for artificial scores.
- **Free-Tier Cold Starts:** On Render's free web tier, an unmonitored instance spins down after ~15 minutes of inactivity (~45 to 60s cold wake). UptimeRobot pings `/health` every 5 minutes to keep the live demo warm between deploys and restarts.

---

## License

Internal Pharmaceutical Quality Assurance Prototype (Decision Support Only).
