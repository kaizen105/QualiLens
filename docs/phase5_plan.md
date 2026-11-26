# Phase 5 Plan: Synthetic Data Engineering, Dagster Orchestration & pgvector Semantic Retrieval

**Status:** PLAN ONLY — Awaiting approval before modifying any application code, Docker config, dependencies, or migrations.  
**Goal:** Build a reproducible 50,000-record synthetic pharmaceutical complaint generator, a local Dockerized Dagster orchestration pipeline with incremental updates, a Hugging Face embedding pipeline backed by PostgreSQL + `pgvector`, a semantic retrieval API/service, and a quantitative retrieval evaluation suite—without breaking Phases 1–4.

---

## 1. Current-State Findings (Code Inspection)

### A. Docker & Compose Configuration
- **`docker-compose.yml:1-20`:** Defines only a single `db` service using `image: postgres:15` (`line 5`, **no `pgvector` extension installed**), `container_name: qualilens_postgres` (`line 6`), `POSTGRES_DB: qualilens` (`line 12`), port `5440:5432` (`line 14`), and volume `postgres_data` (`line 16`). There are no `backend`, `dagster_webserver`, or `dagster_daemon` services.

### B. Dependencies & Environment
- **`backend/requirements.txt:1-12`:** Declares FastAPI, Uvicorn, SQLAlchemy, `psycopg2-binary`, Pydantic, LangGraph, `langchain-core`, Groq, PyMuPDF, `python-multipart`, `python-dotenv`, and Alembic. It does **not** declare `pgvector`, `dagster`, `dagster-webserver`, or `sentence-transformers`.
- **Installed environment check:** `sentence_transformers`, `transformers`, `torch`, and `numpy` are already installed in the local Python 3.12 environment, while `dagster`, `dagster_webserver`, and `pgvector` are not installed.
- **`backend/.env.example:1-13`:** Documents Groq, `DATABASE_URL`, CORS, and upload limit env vars. No embedding model or Dagster env vars exist yet.

### C. Database Models, Deduplication & Migrations (Through Phase 4)
- **`backend/app/models/complaint.py:13-91`:** `Complaint` stores 18 complaint/risk fields plus `dedup_hash`, `date_warnings`, `qa_assessment`, `qa_review_status`, `qa_reviewer_severity`, and `qa_override_reason`, with 5 indexes including `uq_complaints_dedup_hash` (`line 25`). There are no synthetic-origin columns, no embedding table, and no pipeline run/quarantine tables.
- **`backend/migrations/versions/0001_baseline_and_phase2.py:1-166` & `0002_phase4_qa_grounding.py:1-62`:** Manage `complaints` and `complaint_audit_logs` idempotently. Neither enables `pgvector` (`CREATE EXTENSION IF NOT EXISTS vector`).
- **`backend/app/services/dedup.py:62-119` (`compute_dedup_hash`):** Computes SHA-256 across 6 separate slots (`product_name`, `batch_lot_number`, `customer_name`, `complaint_source`, `complaint_date`, `complaint_description`), returning `None` when key batch/date/customer anchors are missing.
- **`backend/app/db/session.py:9-19`:** Configures SQLAlchemy `engine` from `DATABASE_URL` with `pool_pre_ping=True`.

### D. Existing Seed Scripts & APIs
- **`backend/generate_pdfs.py:1-23`:** Generates only 2 static sample PDFs into `sample-docs/`. No bulk synthetic generator exists.
- **`backend/app/api/routes.py:481-572`:** Provides SQL `ILIKE` search (`GET /api/complaints?q=...`), `GET /{id}`, `POST /{id}/save`, `PATCH /{id}/qa-review`, and `GET /{id}/audit`. No semantic retrieval endpoint exists.

---

## 2. Proposed Synthetic Schema & Generation Strategy (50,000 Records)

### Synthetic Origin & Privacy Guarantee
- All generated records are **100% synthetic** (`is_synthetic = True`, `synthetic_record_id = f"SYN-{seed}-{global_index:06d}"`), using artificial pharmacy/distributor names (`"Synthetic Pharmacy #0042"`, `"Synthetic Regional Distributor #0011"`) and synthetic lot codes (`"SYN-AMX-2601"`).
- Documentation and model/API metadata explicitly note that these records do **not** represent real patients, real customers, or real postmarketing safety reports.

### Deterministic Generator (`backend/app/data_eng/synthetic_generator.py`)
- Uses an isolated `random.Random(seed)` instance (default `SYNTHETIC_SEED=42`) plus deterministic per-record sub-seeding by `(seed, global_index)` so generating slice `[0..49,999]` or incremental slice `[50,000..50,499]` is 100% reproducible regardless of chunking.

### 50,000-Record Cohort Breakdown
| Cohort | Count | % | Purpose |
|---|---:|---:|---|
| **Clean valid records** | 42,000 | 84% | Realistic pharmaceutical products (tablets, capsules, sterile vials, syrups, inhalers), varied strengths, synthetic batches, month-level & ISO dates, narratives across all 11 Phase 4 categories. |
| **Exact duplicates** | 2,500 | 5% | Exact/whitespace-case variants of earlier clean records (matching `dedup_hash`) to test deterministic deduplication and idempotent DB loading. |
| **Near-duplicates** | 2,000 | 4% | Similar-but-distinct complaints (e.g., same product & batch from a different synthetic pharmacy, or slight unit/description difference) that must **not** merge on `dedup_hash` and serve as semantic retrieval neighbors. |
| **Incomplete / missing traceability** | 1,500 | 3% | Missing `batch_lot_number`, `complaint_date`, or `customer_name` to test conservative `dedup_hash=None` handling and Phase 4 `uncertainty_level="high"` behavior. |
| **Planted anomaly clusters** | 1,000 | 2% | Concentrated recurring defects (e.g., 500 complaints on `SYN-ANOM-VIAL-07` for broken sterile seals/particulates; 500 on `SYN-ANOM-TAB-19` for discoloration) for anomaly retrieval & later Phase 6 evaluation. |
| **Malformed / contradictory records** | 1,000 | 2% | Blank `product_name` or `complaint_description`, negative `quantity_affected`, `expiry_date < manufacturing_date`, unparseable dates (`"Q9 2099"`), or adversarial prompt-injection strings to test validation & quarantine. |
| **Total** | **50,000** | **100%** | Deterministic baseline seed |

---

## 3. Dagster Architecture & Asset / Job Dependencies

Execution is **orchestrated exclusively through Dagster assets, jobs, and schedules** (not ad-hoc manual terminal scripts).

```mermaid
flowchart TD
    A1["Asset 1: synthetic_raw_batch\n(Deterministic 50k seed OR daily incremental partition)"] --> A2
    A2["Asset 2: validated_and_quarantined_complaints\n(Pydantic + contradiction rules + Phase 4 QA taxonomy/rubric)"] --> A3
    A2 -->|Invalid / Contradictory| Q["DB: pipeline_quarantine_records"]
    A3["Asset 3: loaded_complaints_ledger\n(Dedup hash + chunked idempotent Postgres insert)"] --> A4
    A4["Asset 4: complaint_embeddings_index\n(Incremental HF embeddings for un-embedded / changed text_hash)"] --> A5
    A5["Asset 5: retrieval_quality_evaluation\n(Labeled query benchmark: Recall@k, MRR, vector health)"]
```

### Assets (`backend/dagster_pipeline/assets.py`)
1. **`synthetic_raw_batch`:** Accepts run config (`mode: "initial_seed" | "incremental"`, `start_index`, `count`, `seed`). For `"initial_seed"`, checks existing `is_synthetic=True` count / marker and generates `50,000` records once; for `"incremental"`, derives the next non-overlapping deterministic range (`max_synthetic_index + 1 .. + incremental_count`).
2. **`validated_and_quarantined_complaints`:** Validates each record via `ComplaintCreate` plus structural consistency rules (`expiry_date < manufacturing_date` when both are parseable full/month dates -> reject with `CONTRADICTORY_DATES`; negative quantity / blank core fields -> reject). Valid records receive deterministic Phase 4 `classify_complaint` + `evaluate_qa_risk` (`qa_assessment`, `risk_severity`, `complaint_type`). Invalid records are routed to `quarantined` with explicit `rejection_reason`.
3. **`loaded_complaints_ledger`:** Persists quarantined records to `pipeline_quarantine_records`. For valid records: computes `dedup_hash`, deduplicates within the batch, queries existing `dedup_hash` / `synthetic_record_id` in chunks of 1,000, and inserts only new rows (`ON CONFLICT DO NOTHING` / chunked safe insert). Records counts (`inserted`, `duplicates_skipped`).
4. **`complaint_embeddings_index`:** Queries `complaints` left-joined with `complaint_embeddings` (for active `model_name` + `model_version`) where embedding is missing OR `complaints` canonical `text_hash` differs from stored `text_hash`. Encodes in batches (`batch_size=128`), validates finite values / non-zero norm / exact `384` dims, and upserts into `complaint_embeddings`. Logs duration, throughput, and failed-vector count.
5. **`retrieval_quality_evaluation`:** Executes the labeled benchmark queries against `complaint_embeddings`, checks vector health, and records `Recall@5`, `Recall@10`, `MRR`, and category precision into `pipeline_run_metrics` + Dagster asset materialization metadata.

### Jobs & Schedules (`backend/dagster_pipeline/definitions.py`)
- **`initial_50k_seed_job`:** Materializes all 5 assets for the initial 50,000-record dataset.
- **`nightly_incremental_job` + `@schedule(cron_schedule="0 2 * * *")`:** Generates a deterministic nightly incremental batch (default `500` records, configurable via `INCREMENTAL_BATCH_SIZE`), loads new unique records, embeds **only** new/changed rows, and runs evaluation.
- **`embedding_backfill_job`:** Runs `complaint_embeddings_index` + `retrieval_quality_evaluation` independently for recovery or model upgrades.

---

## 4. Docker & Local Development Setup

### `docker-compose.yml` Updates
1. **`db` service:** Switch `image: postgres:15` -> `image: pgvector/pgvector:pg15` (preserves `postgres_data` volume compatibility while bundling `pgvector`). Add healthcheck (`pg_isready -U postgres -d qualilens`).
2. **`backend` service:** Builds `./backend` (`Dockerfile`), runs `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000`, mounts Hugging Face cache volume (`hf_cache:/root/.cache/huggingface`), depends on healthy `db`.
3. **`dagster` service:** Uses the same `./backend` image + `DAGSTER_HOME=/opt/dagster/dagster_home` persistent volume (`dagster_home:/opt/dagster/dagster_home`), runs `dagster dev -h 0.0.0.0 -p 3000 -m dagster_pipeline.definitions` (exposing Dagster UI at `http://localhost:3000` with both webserver and daemon active locally in Docker!).

### Local Resource Expectations
- Hugging Face `sentence-transformers/all-MiniLM-L6-v2` (~90 MB weights, CPU `torch`): ~1.5–2.5 GB container RAM for Dagster/backend; 50,000 x 384-dim `float32` vectors = ~77 MB raw vector data (~150–250 MB with PostgreSQL HNSW index).

---

## 5. Database & Migration Design (`0003_phase5_pgvector_and_pipeline.py`)

1. **PostgreSQL Extension:** Execute `CREATE EXTENSION IF NOT EXISTS vector` when `bind.dialect.name == "postgresql"` (no-op on SQLite test DBs).
2. **`complaints` Additions (nullable/defaulted, Phase 1–4 compatible):**
   - `is_synthetic`: `Boolean`, `nullable=False`, `server_default=sa.false()`
   - `synthetic_record_id`: `String(64)`, `nullable=True` + unique index `uq_complaints_synthetic_record_id`
   - `ix_complaints_is_synthetic` index
3. **New `complaint_embeddings` Table:**
   - `id`: `UUID(as_uuid=True)`, PK
   - `complaint_id`: `UUID(as_uuid=True)`, `ForeignKey("complaints.id", ondelete="CASCADE")`, `nullable=False`
   - `model_name`: `String(150)`, `nullable=False`
   - `model_version`: `String(64)`, `nullable=False`
   - `vector_dimension`: `Integer`, `nullable=False`
   - `text_hash`: `String(64)`, `nullable=False`
   - `embedding`: `EmbeddingVector(384)` (`TypeDecorator` using `pgvector.sqlalchemy.Vector(384)` on PostgreSQL and `JSON` on SQLite so tests work identically without a live Postgres server!)
   - `created_at`, `updated_at`: `DateTime`, `nullable=False`
   - Unique index `uq_complaint_embeddings_complaint_model` on `(complaint_id, model_name, model_version)`
   - PostgreSQL HNSW index: `CREATE INDEX IF NOT EXISTS ix_complaint_embeddings_hnsw ON complaint_embeddings USING hnsw (embedding vector_cosine_ops)`
4. **New `pipeline_quarantine_records` & `pipeline_run_metrics` Tables:**
   - `pipeline_quarantine_records`: `id` (UUID PK), `run_id` (String), `synthetic_record_id` (String, nullable), `rejection_reason` (String), `raw_payload` (JSON), `created_at` (DateTime).
   - `pipeline_run_metrics`: `id` (UUID PK), `run_id` (String), `job_name` (String), `status` (String), `generated_count`, `valid_count`, `quarantined_count`, `duplicates_skipped`, `inserted_count`, `embedded_count`, `failed_embeddings`, `duration_seconds` (Float), `eval_metrics` (JSON), `created_at` (DateTime).

---

## 6. Embedding & Vector-Index Design

- **Model:** `EMBEDDING_MODEL_NAME` env var (default `"sentence-transformers/all-MiniLM-L6-v2"`), `EMBEDDING_MODEL_VERSION` (default `"v1"`), `EMBEDDING_DIMENSION=384`, `EMBEDDING_BATCH_SIZE=128`.
- **Canonical Embedded Text:**
  ```text
  Product: {product_name} {product_strength_grade}
  Category: {complaint_type}
  Batch: {batch_lot_number}
  Description: {complaint_description}
  ```
  (Omitting `None` fields cleanly; hashed with SHA-256 into `text_hash`.)
- **Vector Quality Validation (`validate_embedding_vector`):** Before writing to DB, assert `len(vec) == expected_dim`, every component is finite (`math.isfinite`), and L2 norm `> 1e-6`. Invalid vectors increment `failed_embeddings` and are logged/quarantined rather than inserted as corrupt zero/NaN vectors.
- **Index Choice (HNSW vs. IVFFlat):** Use pgvector **HNSW** (`vector_cosine_ops`) because HNSW supports incremental nightly inserts without needing a separate training step or periodic index rebuilds.

---

## 7. Idempotency, Retries & Incremental Processing

- **Generation & Loading Idempotency:** Every synthetic row carries a deterministic `synthetic_record_id` and `dedup_hash`. Re-running a partition skips existing `synthetic_record_id` / `dedup_hash` rows via conflict-safe chunked inserts (`batch_size=1000`).
- **Incremental Embedding:** `complaint_embeddings_index` selects only rows missing `(complaint_id, model_name, model_version)` or whose `text_hash` changed. Nightly 500-record increments embed only ~500 rows (~1–2 seconds), leaving the 50,000 existing embeddings untouched!
- **Partial Failure Recovery & Retries:** Dagster `RetryPolicy(max_retries=3, delay=5, backoff=Backoff.EXPONENTIAL)` wraps transient DB/model errors. Chunked commits (`batch_size=256` embeddings) ensure already-committed chunks survive a crash, and the next retry resumes strictly from remaining un-embedded rows.

---

## 8. Semantic Retrieval API & Service Design

- **Service (`backend/app/services/retrieval.py`):**
  - `search_similar_complaints(db, query, top_k=10, product_name=None, batch_lot_number=None, status=None, include_synthetic=True)`
  - Encodes `query` via the configured Hugging Face embedder, validates query vector, executes cosine similarity search (`1 - embedding.cosine_distance(query_vec)` on PostgreSQL `pgvector`; exact Python cosine distance on SQLite test DBs) filtered to active `(model_name, model_version)` + optional structured filters.
- **Endpoint (`POST /api/complaints/search/semantic` in `backend/app/api/routes.py`):**
  - Request schema `SemanticSearchRequest`: `query: str (min_length=2, max_length=1000)`, `top_k: int = Field(10, ge=1, le=50)`, optional `product_name`, `batch_lot_number`, `status`, `include_synthetic: bool = True`.
  - Response schema `SemanticSearchResponse`: `results: List[SemanticSearchResultItem]` (each containing `complaint_id`, `similarity_score`, `product_name`, `batch_lot_number`, `complaint_type`, `risk_severity`, `effective_severity`, `complaint_description`, `is_synthetic`, `synthetic_record_id`, `model_name`, `model_version`), `total_returned`, `model_name`, `model_version`, `latency_ms`.

---

## 9. Evaluation & Monitoring Plan

- **Labeled Evaluation Dataset (`backend/app/data_eng/retrieval_eval.py` + `tests/fixtures/retrieval_eval_queries.json`):**
  15–20 curated test queries spanning 4 evaluation slices:
  1. *Relevant defect queries* (e.g., `"mold or fungal growth inside bottle"` -> expects `CONTAMINATION_FOREIGN_MATTER` hits)
  2. *Similar-but-not-identical discrimination* (e.g., `"crushed outer shipping carton"` vs `"broken sterile blister seal"` -> verifies top hits match the intended defect sub-type rather than conflating all packaging defects)
  3. *Batch/product-related queries* (e.g., `"Amoxicillin 500mg discoloration batch AMX"` or planted anomaly `"SYN-ANOM-VIAL-07"`)
  4. *Vector health checks*: counts of missing embeddings, zero-norm vectors, NaN vectors, and dimension mismatches.
- **Metrics Computed:** `Recall@5`, `Recall@10`, `MRR` (Mean Reciprocal Rank), and `CategoryPrecision@5`—recorded in `pipeline_run_metrics.eval_metrics` and Dagster materialization metadata.
- *Explicit Caveat:* Synthetic retrieval evaluation measures pipeline correctness and baseline semantic separability on synthetic data; it does not establish real-world clinical or postmarketing recall.

---

## 10. File-by-File Implementation Steps

1. **Dependencies & Docker:** Add `pgvector`, `dagster`, `dagster-webserver`, `sentence-transformers` to `backend/requirements.txt` (with one-line justification each); create `backend/Dockerfile`; update `docker-compose.yml` (`pgvector/pgvector:pg15`, `backend`, `dagster` services + volumes); update `backend/.env.example`.
2. **DB Models & Migration `0003`:** Update `backend/app/models/complaint.py` (`is_synthetic`, `synthetic_record_id`, `ComplaintEmbedding`, `PipelineQuarantineRecord`, `PipelineRunMetric`); create `backend/migrations/versions/0003_phase5_pgvector_and_pipeline.py`.
3. **Synthetic Generator & Embedder:** Create `backend/app/data_eng/__init__.py`, `backend/app/data_eng/synthetic_generator.py`, `backend/app/services/embeddings.py`, and `backend/app/data_eng/retrieval_eval.py` + labeled query fixture.
4. **Dagster Pipeline:** Create `backend/dagster_pipeline/__init__.py`, `assets.py`, `jobs.py`, `schedules.py`, `definitions.py`, and `backend/dagster.yaml`.
5. **Retrieval Service & API:** Create `backend/app/services/retrieval.py`, add `SemanticSearchRequest` / `SemanticSearchResponse` to `backend/app/models/schemas.py`, and add `POST /api/complaints/search/semantic` to `backend/app/api/routes.py`.
6. **Tests & Checklist:** Create `backend/tests/test_synthetic_pipeline.py` and `backend/tests/test_semantic_retrieval.py`; update `docs/CHECKLIST.md`.

---

## 11. Test Plan & Expected Assertions

All automated tests run cleanly in CI using an **isolated SQLite test DB** and a **deterministic lightweight fake embedder** (`MOCKED` Hugging Face model) so tests execute in seconds without downloading 90 MB weights in CI, alongside an explicit optional live-model/live-Postgres verification check if services are running.

1. `test_synthetic_generator_deterministic_and_exact_cohorts_MOCKED`: Verifies fixed seed reproducibility, non-PII synthetic markers, exact counts across duplicates/near-duplicates/incomplete/anomalies/malformed cohorts.
2. `test_validation_quarantines_malformed_and_contradictory_records_MOCKED_DB`: Verifies blank fields, negative quantities, and `expiry_date < manufacturing_date` are quarantined with explicit `rejection_reason` into `pipeline_quarantine_records`.
3. `test_dagster_load_deduplicates_and_is_idempotent_MOCKED_DB`: Materializes Dagster assets on a 200-record deterministic slice twice; verifies duplicates are skipped, zero duplicate errors occur, and second run inserts `0` new rows.
4. `test_dagster_incremental_embedding_only_processes_new_or_changed_rows_MOCKED_DB`: Runs initial batch, runs incremental slice, asserts embedder is invoked **only** on newly inserted/changed `text_hash` rows (never re-embedding existing rows).
5. `test_embedding_quality_rejects_empty_nan_or_wrong_dimension_vectors_MOCKED`: Verifies zero-norm, `NaN`, and wrong-dimension vectors are caught by `validate_embedding_vector` and counted in `failed_embeddings`.
6. `test_dagster_partial_failure_recovery_resumes_unembedded_rows_MOCKED_DB`: Simulates failure on chunk 2 of embeddings; verifies chunk 1 stayed committed and retry embeds only chunk 2+.
7. `test_semantic_retrieval_ranks_relevant_and_distinguishes_near_duplicates_MOCKED_DB`: Inserts representative records + embeddings; verifies `POST /api/complaints/search/semantic` returns similarity scores, metadata, structured filters (`product_name`, `batch_lot_number`), and `Recall@5` / `MRR` evaluation metrics pass threshold.
8. `test_alembic_0003_upgrade_and_downgrade_MOCKED_DB`: Verifies `0002 -> 0003 -> 0002` cleanly preserves existing Phase 1–4 rows.

---

## 12. Risks, Resource Requirements & Rollback Strategy

| Risk | Mitigation |
|---|---|
| **Downloading HF model in offline/sandboxed CI** | Use deterministic fake embedder in unit/integration tests; document Hugging Face model caching (`hf_cache` volume) for Docker/live runs. |
| **Memory/time for 50k embeddings on CPU** | Stream generation & embed in chunks (`batch_size=128`), use lightweight 384-dim `all-MiniLM-L6-v2` (~90 MB), and skip already-embedded `text_hash` rows. |
| **PostgreSQL `pgvector` missing on existing Postgres container** | Switch `docker-compose.yml` image to `pgvector/pgvector:pg15` (binary-compatible with Postgres 15 `postgres_data` volume) and check dialect before `CREATE EXTENSION vector`. |
| **Rollback** | `alembic downgrade 0002_phase4_qa_grounding` cleanly drops `complaint_embeddings`, `pipeline_quarantine_records`, `pipeline_run_metrics`, and the 2 `is_synthetic` columns on `complaints` without touching Phase 1–4 data. |

---

## 13. Explicit Out-of-Scope Items

- Trend analytics dashboards, time-series anomaly UI, or Phase 6 full AI extraction evaluation platform
- Frontend semantic search UI (Phase 7)
- Authentication / RBAC (Phase 8)
- Production cloud deployment (Kubernetes/ECS/RDS)
- Real external complaint ingestion connectors (Veeva, TrackWise, IMAP)
- Any regulatory compliance claims.

---

## 14. Decisions Requiring Your Approval

1. **Embedding Model Choice:** Confirm `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions, ~90 MB, CPU-friendly) as the default Hugging Face embedding model (`EMBEDDING_MODEL_NAME` configurable via env).
2. **Docker Compose Expansion:** Confirm updating `docker-compose.yml` to `pgvector/pgvector:pg15` and adding local `backend` + `dagster` services (using a shared `backend/Dockerfile` and persistent `dagster_home` volume).
3. **Separate `complaint_embeddings` Table:** Confirm storing vectors in a normalized `complaint_embeddings` table (keyed by `(complaint_id, model_name, model_version)`) rather than adding a vector column directly onto `complaints`.
4. **Nightly Incremental Batch Size:** Confirm default `500` synthetic records per nightly incremental run (with `initial_50k_seed_job` generating all `50,000` once).
