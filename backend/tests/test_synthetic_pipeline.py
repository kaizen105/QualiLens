import math
import uuid
from pathlib import Path
from typing import List, Sequence

import pytest
from alembic import command
from alembic.config import Config
from dagster import RunConfig, materialize
from dagster._core.errors import DagsterMaxRetriesExceededError
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.data_eng.synthetic_generator import generate_synthetic_batch
from app.models.complaint import (
    Base,
    Complaint,
    ComplaintEmbedding,
    PipelineQuarantineRecord,
    PipelineRunMetric,
)
from app.services.embeddings import (
    DEFAULT_EMBEDDING_DIMENSION,
    DEFAULT_EMBEDDING_MODEL_NAME,
    DEFAULT_EMBEDDING_MODEL_REVISION,
    validate_embedding_vector,
)
from dagster_pipeline.assets import (
    DatabaseResource,
    EmbedderResource,
    EmbeddingBatchConfig,
    SyntheticBatchConfig,
    complaint_embeddings_index,
    loaded_complaints_ledger,
    retrieval_quality_evaluation,
    synthetic_raw_batch,
    validated_and_quarantined_complaints,
)

BACKEND_DIR = Path(__file__).resolve().parent.parent

_SEMANTIC_BUCKETS = (
    ("mold", "particulate", "contaminat", "foreign"),
    ("steril", "blister", "seal", "vial", "syn-anom-vial-07"),
    ("wrong", "tablets", "mismatch", "mix-up", "label"),
    ("tamper", "counterfeit", "suspicious"),
    ("allergic", "rash", "vomiting", "adverse", "patient"),
    ("discolour", "discolor", "odor", "stability", "syn-anom-tab-19"),
    ("chipped", "broken tablets", "physical"),
    ("smudged", "torn label", "legibility"),
    ("crushed", "outer", "carton", "transit", "shipping"),
    ("cold-chain", "temperature", "excursion"),
    ("certificate of analysis", "coa", "inquiry"),
    ("amoxicillin",),
    ("insulin", "glargine"),
)


class DeterministicMockEmbedder:
    """Fast deterministic 384-dim mock embedder for isolated unit/integration tests."""

    model_name = DEFAULT_EMBEDDING_MODEL_NAME
    model_version = DEFAULT_EMBEDDING_MODEL_REVISION
    dimension = DEFAULT_EMBEDDING_DIMENSION

    def __init__(
        self,
        *,
        inject_bad_at_index: int | None = None,
        fail_on_calls: set[int] | None = None,
    ):
        self.calls = 0
        self.embedded_text_count = 0
        self.embedded_complaint_count = 0
        self.inject_bad_at_index = inject_bad_at_index
        self.fail_on_calls = fail_on_calls or set()

    def embed_texts(self, texts: Sequence[str], batch_size: int = 128) -> List[List[float]]:
        self.calls += 1
        if self.calls in self.fail_on_calls:
            raise RuntimeError("Simulated embedder failure mid-pipeline")
        self.embedded_text_count += len(texts)
        self.embedded_complaint_count += sum(1 for t in texts if t.startswith("Product:"))
        out: List[List[float]] = []
        for idx, txt in enumerate(texts):
            if self.inject_bad_at_index is not None and idx == self.inject_bad_at_index:
                out.append([0.0] * self.dimension)
                continue
            low = txt.lower()
            vec = [0.0] * self.dimension
            for bucket_idx, keywords in enumerate(_SEMANTIC_BUCKETS):
                for kw in keywords:
                    if kw in low:
                        vec[bucket_idx * 10] += 3.0
            # Deterministic lexical hash features in remaining slots
            for token in low.split():
                slot = 200 + (sum(ord(c) for c in token) % (self.dimension - 200))
                vec[slot] += 0.5
            norm = math.sqrt(sum(x * x for x in vec)) or 1.0
            out.append([x / norm for x in vec])
        return out


_MOCK_EMBEDDERS: dict[str, DeterministicMockEmbedder] = {}


class MockEmbedderResource(EmbedderResource):
    key: str

    def get_embedder(self):
        return _MOCK_EMBEDDERS[self.key]


def make_mock_embedder_resource(embedder: DeterministicMockEmbedder) -> MockEmbedderResource:
    key = uuid.uuid4().hex
    _MOCK_EMBEDDERS[key] = embedder
    return MockEmbedderResource(key=key)


def test_synthetic_generator_deterministic_and_exact_cohorts_MOCKED():
    batch_a = generate_synthetic_batch(start_index=0, count=50000, seed=42, mode="initial_seed")
    batch_b = generate_synthetic_batch(start_index=0, count=50000, seed=42, mode="initial_seed")

    assert len(batch_a) == 50000
    assert batch_a[0] == batch_b[0]
    assert batch_a[48000] == batch_b[48000]
    assert batch_a[49999] == batch_b[49999]

    cohorts = {}
    for r in batch_a:
        cohorts[r["cohort"]] = cohorts.get(r["cohort"], 0) + 1
        assert r["is_synthetic"] is True
        assert r["synthetic_record_id"].startswith("SYN-42-")

    assert cohorts["clean"] == 42000
    assert cohorts["exact_duplicate"] == 2500
    assert cohorts["near_duplicate"] == 2000
    assert cohorts["incomplete_traceability"] == 1500
    assert cohorts["anomaly_sterile_vial"] == 500
    assert cohorts["anomaly_stability_tab"] == 500


def test_embedding_quality_rejects_empty_nan_or_wrong_dimension_vectors_MOCKED():
    with pytest.raises(ValueError, match="zero-norm"):
        validate_embedding_vector([0.0] * 384, 384)
    with pytest.raises(ValueError, match="NaN"):
        validate_embedding_vector([float("nan")] + [0.1] * 383, 384)
    with pytest.raises(ValueError, match="dimension mismatch"):
        validate_embedding_vector([0.1] * 128, 384)


def test_dagster_assets_validate_quarantine_dedup_and_idempotency_MOCKED_DB(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'dagster_p5.db'}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    # Slice covering clean + duplicate + anomaly + malformed/contradictory records
    # Use small targeted batch: 10 clean + 5 from 42000-42004 (exact dups of 0..4) + 5 from 49000-49004 (malformed)
    # Instead, test full validation/quarantine/load using initial_seed slice starting at 49000 (malformed) and 0 (clean)
    mock_embedder = DeterministicMockEmbedder()
    resources = {
        "db_resource": DatabaseResource(database_url=db_url),
        "embedder_resource": make_mock_embedder_resource(mock_embedder),
    }

    # Run 1: Load 25 clean records (0..24)
    res1 = materialize(
        [
            synthetic_raw_batch,
            validated_and_quarantined_complaints,
            loaded_complaints_ledger,
            complaint_embeddings_index,
            retrieval_quality_evaluation,
        ],
        run_config=RunConfig(
            ops={
                "synthetic_raw_batch": SyntheticBatchConfig(mode="initial_seed", seed=42, start_index=0, count=25),
            }
        ),
        resources=resources,
    )
    assert res1.success

    # Run 2: Load exact duplicates (42000..42004, duplicates of 0..4) -> all 5 skipped as duplicates!
    res2 = materialize(
        [
            synthetic_raw_batch,
            validated_and_quarantined_complaints,
            loaded_complaints_ledger,
            complaint_embeddings_index,
            retrieval_quality_evaluation,
        ],
        run_config=RunConfig(
            ops={
                "synthetic_raw_batch": SyntheticBatchConfig(
                    mode="initial_seed", seed=42, start_index=42000, count=5, force_reseed=True
                ),
            }
        ),
        resources=resources,
    )
    assert res2.success
    load_out_2 = res2.output_for_node("loaded_complaints_ledger")
    assert load_out_2["loaded_count"] == 0
    assert load_out_2["duplicate_count"] == 5

    # Run 3: Load malformed/contradictory records (49000..49009) -> quarantined
    res3 = materialize(
        [
            synthetic_raw_batch,
            validated_and_quarantined_complaints,
            loaded_complaints_ledger,
        ],
        run_config=RunConfig(
            ops={
                "synthetic_raw_batch": SyntheticBatchConfig(
                    mode="initial_seed", seed=42, start_index=49000, count=10, force_reseed=True
                ),
            }
        ),
        resources={"db_resource": DatabaseResource(database_url=db_url)},
    )
    assert res3.success
    load_out_3 = res3.output_for_node("loaded_complaints_ledger")
    assert load_out_3["quarantined_count"] == 10

    # Simulate recovery rerun of initial_seed after partial failure (no metric row yet):
    # Re-running the same slice must neither lose nor duplicate complaints or quarantine rows.
    res3_retry = materialize(
        [
            synthetic_raw_batch,
            validated_and_quarantined_complaints,
            loaded_complaints_ledger,
        ],
        run_config=RunConfig(
            ops={
                "synthetic_raw_batch": SyntheticBatchConfig(
                    mode="initial_seed", seed=42, start_index=49000, count=10, force_reseed=True
                ),
            }
        ),
        resources={"db_resource": DatabaseResource(database_url=db_url)},
    )
    assert res3_retry.success

    # Verify incremental embedding skipped already-embedded rows on Run 2
    assert mock_embedder.embedded_complaint_count == 25

    with SessionLocal() as db:
        assert db.query(Complaint).count() == 25
        assert db.query(ComplaintEmbedding).count() == 25
        assert db.query(PipelineQuarantineRecord).count() == 10
        assert db.query(PipelineRunMetric).count() == 2
    engine.dispose()


def test_dagster_completed_initial_seed_is_idempotent_and_incremental_only_embeds_new_MOCKED_DB(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'dagster_inc.db'}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    # Mark an initial_50k_seed_job as completed and seed 10 initial records
    mock_embedder = DeterministicMockEmbedder()
    resources = {
        "db_resource": DatabaseResource(database_url=db_url),
        "embedder_resource": make_mock_embedder_resource(mock_embedder),
    }

    r_init = materialize(
        [
            synthetic_raw_batch,
            validated_and_quarantined_complaints,
            loaded_complaints_ledger,
            complaint_embeddings_index,
            retrieval_quality_evaluation,
        ],
        run_config=RunConfig(
            ops={
                "synthetic_raw_batch": SyntheticBatchConfig(mode="initial_seed", seed=42, start_index=0, count=10),
            }
        ),
        resources=resources,
    )
    assert r_init.success

    # Simulate completed initial_50k_seed_job metric row
    with SessionLocal() as db:
        db.add(
            PipelineRunMetric(
                id=uuid.uuid4(),
                run_id="seed-done-run",
                job_name="initial_50k_seed_job",
                status="success",
                generated_count=10,
                loaded_count=10,
            )
        )
        db.commit()

    # Re-running initial_seed without force_reseed MUST skip generation (0 generated, 0 loaded)
    r_reseed = materialize(
        [
            synthetic_raw_batch,
            validated_and_quarantined_complaints,
            loaded_complaints_ledger,
        ],
        run_config=RunConfig(
            ops={
                "synthetic_raw_batch": SyntheticBatchConfig(mode="initial_seed", seed=42, count=50000),
            }
        ),
        resources={"db_resource": DatabaseResource(database_url=db_url)},
    )
    assert r_reseed.success
    assert r_reseed.output_for_node("synthetic_raw_batch")["skipped"] is True
    assert r_reseed.output_for_node("loaded_complaints_ledger")["loaded_count"] == 0

    # Incremental run adds 12 records and embeds ONLY the new valid rows (never re-embedding the 10 existing rows)
    count_before = mock_embedder.embedded_complaint_count
    r_inc = materialize(
        [
            synthetic_raw_batch,
            validated_and_quarantined_complaints,
            loaded_complaints_ledger,
            complaint_embeddings_index,
            retrieval_quality_evaluation,
        ],
        run_config=RunConfig(
            ops={
                "synthetic_raw_batch": SyntheticBatchConfig(mode="incremental", seed=42, count=12),
            }
        ),
        resources=resources,
    )
    assert r_inc.success
    inc_loaded = r_inc.output_for_node("loaded_complaints_ledger")["loaded_count"]
    assert inc_loaded > 0
    assert mock_embedder.embedded_complaint_count - count_before == inc_loaded
    engine.dispose()


def test_dagster_embedding_partial_failure_recovery_and_bad_vector_rejection_MOCKED_DB(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'dagster_retry.db'}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    # Seed 6 complaints directly
    with SessionLocal() as db:
        for i in range(6):
            db.add(
                Complaint(
                    id=uuid.uuid4(),
                    status="saved",
                    is_synthetic=True,
                    synthetic_record_id=f"SYN-42-{i:06d}",
                    product_name="Amoxicillin Capsules",
                    batch_lot_number=f"LOT-{i}",
                    complaint_description=f"Discoloured capsules in batch LOT-{i}.",
                )
            )
        db.commit()

    # Chunk size 3: call #1 embeds rows 0..2 and commits; calls #2..#5 fail across Dagster RetryPolicy(max_retries=3)!
    failing_embedder = DeterministicMockEmbedder(fail_on_calls={2, 3, 4, 5})
    with pytest.raises(DagsterMaxRetriesExceededError) as exc_info:
        materialize(
            [
                synthetic_raw_batch,
                validated_and_quarantined_complaints,
                loaded_complaints_ledger,
                complaint_embeddings_index,
            ],
            run_config=RunConfig(
                ops={
                    "synthetic_raw_batch": SyntheticBatchConfig(mode="initial_seed", start_index=0, count=0, force_reseed=True),
                    "complaint_embeddings_index": EmbeddingBatchConfig(chunk_size=3, embed_batch_size=3),
                }
            ),
            resources={
                "db_resource": DatabaseResource(database_url=db_url),
                "embedder_resource": make_mock_embedder_resource(failing_embedder),
            },
        )
    assert "Simulated embedder failure mid-pipeline" in str(exc_info.value)

    # Chunk 1 (3 vectors) survived commit!
    with SessionLocal() as db:
        assert db.query(ComplaintEmbedding).count() == 3

    # Recovery run injects 1 zero-norm bad vector at index 0 -> 1 failed_embeddings, 2 valid committed
    recovery_embedder = DeterministicMockEmbedder(inject_bad_at_index=0)
    res_rec = materialize(
        [
            synthetic_raw_batch,
            validated_and_quarantined_complaints,
            loaded_complaints_ledger,
            complaint_embeddings_index,
        ],
        run_config=RunConfig(
            ops={
                "synthetic_raw_batch": SyntheticBatchConfig(mode="initial_seed", start_index=0, count=0, force_reseed=True),
                "complaint_embeddings_index": EmbeddingBatchConfig(chunk_size=3, embed_batch_size=3),
            }
        ),
        resources={
            "db_resource": DatabaseResource(database_url=db_url),
            "embedder_resource": make_mock_embedder_resource(recovery_embedder),
        },
    )
    assert res_rec.success
    emb_out = res_rec.output_for_node("complaint_embeddings_index")
    assert emb_out["failed_embeddings"] == 1
    assert emb_out["embedded_count"] == 2
    with SessionLocal() as db:
        assert db.query(ComplaintEmbedding).count() == 5
    engine.dispose()


def test_alembic_0003_upgrade_and_downgrade_with_existing_data_MOCKED_DB(tmp_path, monkeypatch):
    db_url = f"sqlite:///{tmp_path / 'p5_mig.db'}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "0002_phase4_qa_grounding")
    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO complaints (id, status, product_name, complaint_description, qa_review_status) "
                "VALUES (:id, 'saved', 'Amoxicillin', 'Discoloured capsules', 'pending_qa_review')"
            ),
            {"id": uuid.uuid4().hex},
        )
    engine.dispose()

    command.upgrade(cfg, "head")

    engine2 = create_engine(db_url)
    inspector = inspect(engine2)
    assert inspector.has_table("complaint_embeddings")
    assert inspector.has_table("pipeline_quarantine_records")
    assert inspector.has_table("pipeline_run_metrics")
    cols = {c["name"] for c in inspector.get_columns("complaints")}
    assert {"is_synthetic", "synthetic_record_id"}.issubset(cols)
    with engine2.connect() as conn:
        row = conn.execute(text("SELECT product_name, is_synthetic FROM complaints")).fetchone()
        assert row[0] == "Amoxicillin"
        assert row[1] in (0, False)
    engine2.dispose()

    command.downgrade(cfg, "0002_phase4_qa_grounding")
    engine3 = create_engine(db_url)
    inspector3 = inspect(engine3)
    assert not inspector3.has_table("complaint_embeddings")
    assert "is_synthetic" not in {c["name"] for c in inspector3.get_columns("complaints")}
    with engine3.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM complaints")).scalar_one() == 1
    engine3.dispose()
