import logging
import os
import re
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterator, List, Optional

from dagster import (
    AssetExecutionContext,
    Backoff,
    Config,
    ConfigurableResource,
    MetadataValue,
    RetryPolicy,
    asset,
)
from pydantic import ValidationError
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.data_eng.retrieval_eval import evaluate_retrieval_quality
from app.data_eng.synthetic_generator import generate_synthetic_batch
from app.models.complaint import (
    Complaint,
    ComplaintEmbedding,
    PipelineQuarantineRecord,
    PipelineRunMetric,
)
from app.models.schemas import ComplaintCreate
from app.qa.risk_rubric import evaluate_qa_risk
from app.qa.taxonomy import classify_complaint
from app.services.dedup import compute_dedup_hash
from app.services.embeddings import (
    EmbedderProtocol,
    build_complaint_embedding_text,
    compute_text_hash,
    get_default_embedder,
    get_embedding_config,
    validate_embedding_vector,
)

logger = logging.getLogger(__name__)

_ISO_YM_OR_YMD_RE = re.compile(r"^\d{4}-\d{2}(?:-\d{2})?$")
_SYN_ID_INDEX_RE = re.compile(r"^SYN-\d+-(\d+)$")

_DB_RETRY_POLICY = RetryPolicy(max_retries=3, delay=2, backoff=Backoff.EXPONENTIAL)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class DatabaseResource(ConfigurableResource):
    """Dagster resource providing SQLAlchemy sessions from DATABASE_URL."""

    database_url: Optional[str] = None

    @contextmanager
    def get_session(self) -> Iterator[Session]:
        if self.database_url:
            from sqlalchemy import create_engine
            from sqlalchemy.orm import sessionmaker

            connect_args = {"check_same_thread": False} if self.database_url.startswith("sqlite") else {}
            eng = create_engine(self.database_url, pool_pre_ping=True, connect_args=connect_args)
            local_maker = sessionmaker(autocommit=False, autoflush=False, bind=eng)
            db = local_maker()
            try:
                yield db
            finally:
                db.close()
                eng.dispose()
        else:
            from app.db.session import SessionLocal

            db = SessionLocal()
            try:
                yield db
            finally:
                db.close()


class EmbedderResource(ConfigurableResource):
    """Dagster resource wrapping the pinned Hugging Face SentenceTransformer embedder."""

    def get_embedder(self) -> EmbedderProtocol:
        return get_default_embedder()


class SyntheticBatchConfig(Config):
    mode: str = "initial_seed"  # "initial_seed" | "incremental"
    seed: int = 42
    count: int = 50000
    start_index: Optional[int] = None
    force_reseed: bool = False


class EmbeddingBatchConfig(Config):
    chunk_size: int = 256
    embed_batch_size: int = 128


def _next_incremental_start_index(db: Session, default_start: int = 50000) -> int:
    """Finds the next non-overlapping synthetic record index across complaints and quarantine."""
    max_idx = default_start - 1
    syn_ids = [
        r[0]
        for r in db.query(Complaint.synthetic_record_id)
        .filter(Complaint.synthetic_record_id.isnot(None))
        .all()
    ]
    syn_ids.extend(
        r[0]
        for r in db.query(PipelineQuarantineRecord.synthetic_record_id)
        .filter(PipelineQuarantineRecord.synthetic_record_id.isnot(None))
        .all()
    )
    for sid in syn_ids:
        match = _SYN_ID_INDEX_RE.match(str(sid))
        if match:
            max_idx = max(max_idx, int(match.group(1)))
    return max_idx + 1


@asset(retry_policy=_DB_RETRY_POLICY)
def synthetic_raw_batch(
    context: AssetExecutionContext,
    config: SyntheticBatchConfig,
    db_resource: DatabaseResource,
) -> Dict[str, Any]:
    """
    Asset 1: Generates deterministic synthetic pharmaceutical complaints.
    - For initial_seed: skips regeneration if an initial_50k_seed_job run already succeeded
      (unless force_reseed=True), keeping re-runs 100% idempotent.
    - For incremental: derives the next deterministic index slice automatically.
    """
    t0 = time.perf_counter()
    with db_resource.get_session() as db:
        if config.mode == "initial_seed" and not config.force_reseed:
            already_seeded = (
                db.query(PipelineRunMetric)
                .filter(
                    PipelineRunMetric.job_name == "initial_50k_seed_job",
                    PipelineRunMetric.status == "success",
                )
                .first()
            )
            existing_syn_count = db.query(Complaint).filter(Complaint.is_synthetic.is_(True)).count()
            if already_seeded is not None and existing_syn_count > 0:
                context.log.info(
                    "Initial 50k seed already completed (existing synthetic rows=%d); skipping generation.",
                    existing_syn_count,
                )
                return {
                    "mode": config.mode,
                    "seed": config.seed,
                    "skipped": True,
                    "start_index": 0,
                    "records": [],
                    "generated_count": 0,
                    "started_at": t0,
                }

        if config.mode == "incremental":
            start_idx = (
                config.start_index
                if config.start_index is not None
                else _next_incremental_start_index(db, default_start=50000)
            )
            count = int(os.getenv("INCREMENTAL_BATCH_SIZE", str(config.count))) if config.count == 50000 else config.count
        else:
            start_idx = config.start_index if config.start_index is not None else 0
            count = config.count

    records = generate_synthetic_batch(
        start_index=start_idx,
        count=count,
        seed=config.seed,
        mode=config.mode,
    )
    context.add_output_metadata(
        {
            "mode": config.mode,
            "seed": config.seed,
            "start_index": start_idx,
            "generated_count": len(records),
            "skipped": False,
        }
    )
    return {
        "mode": config.mode,
        "seed": config.seed,
        "skipped": False,
        "start_index": start_idx,
        "records": records,
        "generated_count": len(records),
        "started_at": t0,
    }


def _check_date_contradiction(mfg_date: Optional[str], exp_date: Optional[str]) -> Optional[str]:
    if not mfg_date or not exp_date:
        return None
    if _ISO_YM_OR_YMD_RE.match(mfg_date) and _ISO_YM_OR_YMD_RE.match(exp_date):
        # Compare YYYY-MM prefixes cleanly without inventing days
        if exp_date[:7] < mfg_date[:7]:
            return f"CONTRADICTORY_DATES: expiry_date ({exp_date}) precedes manufacturing_date ({mfg_date})."
    return None


@asset
def validated_and_quarantined_complaints(
    context: AssetExecutionContext,
    synthetic_raw_batch: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Asset 2: Validates records via Phase 2 ComplaintCreate + contradiction checks,
    and enriches valid records with deterministic Phase 4 QA classification and risk scoring.
    """
    records = synthetic_raw_batch.get("records") or []
    valid_records: List[Dict[str, Any]] = []
    quarantined_records: List[Dict[str, Any]] = []

    for rec in records:
        sid = rec.get("synthetic_record_id")
        try:
            validated = ComplaintCreate.model_validate(rec)
        except ValidationError as exc:
            quarantined_records.append(
                {
                    "synthetic_record_id": sid,
                    "rejection_reason": f"SCHEMA_VALIDATION_ERROR: {exc.errors()[0].get('loc')}: {exc.errors()[0].get('msg')}",
                    "raw_payload": rec,
                }
            )
            continue

        contradiction = _check_date_contradiction(validated.manufacturing_date, validated.expiry_date)
        if contradiction:
            quarantined_records.append(
                {
                    "synthetic_record_id": sid,
                    "rejection_reason": contradiction,
                    "raw_payload": rec,
                }
            )
            continue

        verified_text = f"{validated.complaint_description} {validated.product_name}".strip()
        classification = classify_complaint(verified_text=verified_text)
        state_dict = validated.model_dump()
        qa_res = evaluate_qa_risk(state=state_dict, classification=classification, signal_llm_degraded=False)

        dedup_hash = compute_dedup_hash(
            product_name=validated.product_name,
            batch_lot_number=validated.batch_lot_number,
            customer_name=validated.customer_name,
            complaint_source=validated.complaint_source,
            complaint_date=validated.complaint_date,
            complaint_description=validated.complaint_description,
        )

        row_dict = {
            **state_dict,
            "id": uuid.uuid4(),
            "created_at": _utc_now(),
            "updated_at": _utc_now(),
            "status": "saved",
            "dedup_hash": dedup_hash,
            "date_warnings": validated.date_warnings,
            "is_synthetic": True,
            "synthetic_record_id": sid,
            "complaint_type": qa_res["complaint_type"],
            "risk_severity": qa_res["risk_severity"],
            "recommended_action": qa_res["recommended_action"],
            "risk_rationale": qa_res["risk_rationale"],
            "qa_assessment": qa_res["qa_assessment"],
            "qa_review_status": "pending_qa_review",
        }
        valid_records.append(row_dict)

    context.add_output_metadata(
        {
            "generated_count": synthetic_raw_batch.get("generated_count", 0),
            "accepted_count": len(valid_records),
            "quarantined_count": len(quarantined_records),
        }
    )
    return {
        **synthetic_raw_batch,
        "valid_records": valid_records,
        "quarantined_records": quarantined_records,
        "accepted_count": len(valid_records),
        "quarantined_count": len(quarantined_records),
    }


def _bulk_insert_ignore(db: Session, model_cls, rows: List[Dict[str, Any]]) -> int:
    if not rows:
        return 0
    dialect = db.bind.dialect.name if db.bind is not None else "sqlite"
    if dialect == "postgresql":
        stmt = pg_insert(model_cls).values(rows).on_conflict_do_nothing()
    else:
        stmt = sqlite_insert(model_cls).values(rows).on_conflict_do_nothing()
    res = db.execute(stmt)
    return int(res.rowcount or 0) if res.rowcount is not None and res.rowcount >= 0 else len(rows)


def _get_run_id_and_job_name(context: AssetExecutionContext, default_job_name: str) -> tuple[str, str]:
    dagster_run = getattr(context, "run", None)
    run_id = getattr(dagster_run, "run_id", None) or getattr(context, "run_id", None) or uuid.uuid4().hex
    job_name = getattr(dagster_run, "job_name", None) or default_job_name
    return str(run_id), str(job_name)


@asset(retry_policy=_DB_RETRY_POLICY)
def loaded_complaints_ledger(
    context: AssetExecutionContext,
    validated_and_quarantined_complaints: Dict[str, Any],
    db_resource: DatabaseResource,
) -> Dict[str, Any]:
    """
    Asset 3: Persists quarantined records and loads valid unique complaints idempotently
    in chunked transactions, respecting existing dedup_hash and synthetic_record_id constraints.
    """
    run_id, _ = _get_run_id_and_job_name(context, "synthetic_pipeline")
    valid_records = validated_and_quarantined_complaints.get("valid_records") or []
    quarantined_records = validated_and_quarantined_complaints.get("quarantined_records") or []

    duplicate_count = 0
    loaded_count = 0
    quarantined_inserted_count = 0
    chunk_size = 1000

    with db_resource.get_session() as db:
        # 1. Persist quarantined records idempotently (avoid duplicating rows across partial-seed retries)
        existing_quarantine_sids = {
            r[0]
            for r in db.query(PipelineQuarantineRecord.synthetic_record_id)
            .filter(PipelineQuarantineRecord.synthetic_record_id.isnot(None))
            .all()
        }
        new_quarantine = []
        for q in quarantined_records:
            q_sid = q.get("synthetic_record_id")
            if q_sid and q_sid in existing_quarantine_sids:
                continue
            if q_sid:
                existing_quarantine_sids.add(q_sid)
            new_quarantine.append(
                {
                    "id": uuid.uuid4(),
                    "run_id": run_id,
                    "synthetic_record_id": q_sid,
                    "rejection_reason": q["rejection_reason"][:255],
                    "raw_payload": q["raw_payload"],
                    "created_at": _utc_now(),
                }
            )

        for i in range(0, len(new_quarantine), chunk_size):
            q_chunk = new_quarantine[i : i + chunk_size]
            db.bulk_insert_mappings(PipelineQuarantineRecord, q_chunk)
            db.commit()
            quarantined_inserted_count += len(q_chunk)

        # 2. Pre-fetch existing hashes and synthetic_record_ids to accurately count duplicates
        existing_hashes = {
            r[0]
            for r in db.query(Complaint.dedup_hash).filter(Complaint.dedup_hash.isnot(None)).all()
        }
        existing_syn_ids = {
            r[0]
            for r in db.query(Complaint.synthetic_record_id)
            .filter(Complaint.synthetic_record_id.isnot(None))
            .all()
        }

        to_insert: List[Dict[str, Any]] = []
        for rec in valid_records:
            d_hash = rec.get("dedup_hash")
            sid = rec.get("synthetic_record_id")
            if (sid and sid in existing_syn_ids) or (d_hash and d_hash in existing_hashes):
                duplicate_count += 1
                continue
            if sid:
                existing_syn_ids.add(sid)
            if d_hash:
                existing_hashes.add(d_hash)
            to_insert.append(rec)

        for i in range(0, len(to_insert), chunk_size):
            chunk = to_insert[i : i + chunk_size]
            inserted_now = _bulk_insert_ignore(db, Complaint, chunk)
            db.commit()
            loaded_count += inserted_now
            if inserted_now < len(chunk):
                duplicate_count += len(chunk) - inserted_now

    context.add_output_metadata(
        {
            "loaded_count": loaded_count,
            "duplicate_count": duplicate_count,
            "quarantined_count": len(quarantined_records),
        }
    )
    return {
        "mode": validated_and_quarantined_complaints.get("mode"),
        "skipped": validated_and_quarantined_complaints.get("skipped", False),
        "generated_count": validated_and_quarantined_complaints.get("generated_count", 0),
        "accepted_count": validated_and_quarantined_complaints.get("accepted_count", 0),
        "quarantined_count": len(quarantined_records),
        "duplicate_count": duplicate_count,
        "loaded_count": loaded_count,
        "started_at": validated_and_quarantined_complaints.get("started_at", time.perf_counter()),
    }


@asset(retry_policy=_DB_RETRY_POLICY)
def complaint_embeddings_index(
    context: AssetExecutionContext,
    config: EmbeddingBatchConfig,
    loaded_complaints_ledger: Dict[str, Any],
    db_resource: DatabaseResource,
    embedder_resource: EmbedderResource,
) -> Dict[str, Any]:
    """
    Asset 4: Incrementally embeds complaints missing vectors for the active pinned
    (model_name, model_version) or whose canonical text_hash changed.
    Commits in restart-safe chunks and rejects invalid/zero/NaN vectors.
    """
    embedder = embedder_resource.get_embedder()
    model_name = embedder.model_name
    model_version = embedder.model_version
    expected_dim = embedder.dimension
    _, _, _, env_batch_size = get_embedding_config()
    embed_batch_size = config.embed_batch_size or env_batch_size

    embedded_count = 0
    failed_embeddings = 0

    with db_resource.get_session() as db:
        existing_map = {
            cid: text_hash
            for cid, text_hash in db.query(
                ComplaintEmbedding.complaint_id,
                ComplaintEmbedding.text_hash,
            )
            .filter(
                ComplaintEmbedding.model_name == model_name,
                ComplaintEmbedding.model_version == model_version,
            )
            .all()
        }

        candidates: List[tuple[Any, str, str]] = []
        rows = db.query(
            Complaint.id,
            Complaint.product_name,
            Complaint.product_strength_grade,
            Complaint.complaint_type,
            Complaint.batch_lot_number,
            Complaint.complaint_description,
        ).all()

        for cid, prod, strength, ctype, batch, desc in rows:
            canon_text = build_complaint_embedding_text(
                {
                    "product_name": prod,
                    "product_strength_grade": strength,
                    "complaint_type": ctype,
                    "batch_lot_number": batch,
                    "complaint_description": desc,
                }
            )
            t_hash = compute_text_hash(canon_text)
            if cid not in existing_map or existing_map[cid] != t_hash:
                candidates.append((cid, canon_text, t_hash))

        chunk_size = max(1, config.chunk_size)
        for i in range(0, len(candidates), chunk_size):
            chunk = candidates[i : i + chunk_size]
            texts = [item[1] for item in chunk]
            vectors = embedder.embed_texts(texts, batch_size=embed_batch_size)

            new_rows: List[Dict[str, Any]] = []
            for (cid, _txt, t_hash), raw_vec in zip(chunk, vectors):
                try:
                    clean_vec = validate_embedding_vector(raw_vec, expected_dim)
                except ValueError as exc:
                    failed_embeddings += 1
                    context.log.warning("Rejected invalid embedding for complaint %s: %s", cid, exc)
                    continue

                if cid in existing_map:
                    db.query(ComplaintEmbedding).filter(
                        ComplaintEmbedding.complaint_id == cid,
                        ComplaintEmbedding.model_name == model_name,
                        ComplaintEmbedding.model_version == model_version,
                    ).update(
                        {
                            "vector_dimension": expected_dim,
                            "text_hash": t_hash,
                            "embedding": clean_vec,
                            "updated_at": _utc_now(),
                        }
                    )
                    embedded_count += 1
                else:
                    new_rows.append(
                        {
                            "id": uuid.uuid4(),
                            "complaint_id": cid,
                            "model_name": model_name,
                            "model_version": model_version,
                            "vector_dimension": expected_dim,
                            "text_hash": t_hash,
                            "embedding": clean_vec,
                            "created_at": _utc_now(),
                            "updated_at": _utc_now(),
                        }
                    )

            if new_rows:
                inserted = _bulk_insert_ignore(db, ComplaintEmbedding, new_rows)
                embedded_count += inserted

            db.commit()

    context.add_output_metadata(
        {
            "model_name": model_name,
            "model_version": model_version,
            "vector_dimension": expected_dim,
            "pending_candidates": len(candidates),
            "embedded_count": embedded_count,
            "failed_embeddings": failed_embeddings,
        }
    )
    return {
        **loaded_complaints_ledger,
        "model_name": model_name,
        "model_version": model_version,
        "vector_dimension": expected_dim,
        "embedded_count": embedded_count,
        "failed_embeddings": failed_embeddings,
    }


@asset
def retrieval_quality_evaluation(
    context: AssetExecutionContext,
    complaint_embeddings_index: Dict[str, Any],
    db_resource: DatabaseResource,
    embedder_resource: EmbedderResource,
) -> Dict[str, Any]:
    """
    Asset 5: Evaluates semantic retrieval against the labeled query set (Recall@5, Recall@10,
    MRR, planted-anomaly detection, and vector health) and records PipelineRunMetric.
    """
    embedder = embedder_resource.get_embedder()
    mode = complaint_embeddings_index.get("mode", "initial_seed")
    default_job = "initial_50k_seed_job" if mode == "initial_seed" else "nightly_incremental_job"
    run_id, job_name = _get_run_id_and_job_name(context, default_job)

    with db_resource.get_session() as db:
        eval_metrics = evaluate_retrieval_quality(db, embedder=embedder)
        duration = round(
            time.perf_counter() - float(complaint_embeddings_index.get("started_at", time.perf_counter())),
            3,
        )
        metric_row = PipelineRunMetric(
            id=uuid.uuid4(),
            run_id=run_id,
            job_name=job_name,
            status="success",
            generated_count=int(complaint_embeddings_index.get("generated_count", 0)),
            accepted_count=int(complaint_embeddings_index.get("accepted_count", 0)),
            quarantined_count=int(complaint_embeddings_index.get("quarantined_count", 0)),
            duplicate_count=int(complaint_embeddings_index.get("duplicate_count", 0)),
            loaded_count=int(complaint_embeddings_index.get("loaded_count", 0)),
            embedded_count=int(complaint_embeddings_index.get("embedded_count", 0)),
            failed_embeddings=int(complaint_embeddings_index.get("failed_embeddings", 0)),
            duration_seconds=duration,
            eval_metrics=eval_metrics,
            created_at=_utc_now(),
        )
        db.add(metric_row)
        db.commit()

    context.add_output_metadata(
        {
            "recall_at_5": float(eval_metrics.get("recall_at_5", 0.0)),
            "recall_at_10": float(eval_metrics.get("recall_at_10", 0.0)),
            "mrr": float(eval_metrics.get("mrr", 0.0)),
            "planted_anomaly_recall_at_5": float(eval_metrics.get("planted_anomaly_recall_at_5", 0.0)),
            "total_indexed_vectors": MetadataValue.int(
                int(eval_metrics.get("vector_health", {}).get("total_indexed_vectors", 0))
            ),
            "duration_seconds": duration,
        }
    )
    return {
        **complaint_embeddings_index,
        "duration_seconds": duration,
        "eval_metrics": eval_metrics,
    }
