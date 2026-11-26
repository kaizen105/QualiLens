import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.complaint import ComplaintEmbedding
from app.services.embeddings import EmbedderProtocol, get_default_embedder
from app.services.retrieval import search_similar_complaints

_DEFAULT_EVAL_PATH = Path(__file__).resolve().parent / "eval_queries.json"


def load_eval_queries(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    target = path or _DEFAULT_EVAL_PATH
    with target.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _is_relevant_hit(hit: Dict[str, Any], query_spec: Dict[str, Any]) -> bool:
    expected_batch = query_spec.get("expected_batch")
    if expected_batch and hit.get("batch_lot_number") == expected_batch:
        return True
    expected_product = query_spec.get("expected_product_substring")
    if expected_product and expected_product.lower() in (hit.get("product_name") or "").lower():
        return True
    expected_cat = query_spec.get("expected_category_label")
    if expected_cat and hit.get("complaint_type") == expected_cat:
        return True
    desc = (hit.get("complaint_description") or "").lower()
    keywords = query_spec.get("expected_keywords") or []
    return bool(keywords) and all(kw.lower() in desc for kw in keywords)


def check_embedding_health(
    db: Session,
    *,
    model_name: str,
    model_version: str,
    expected_dimension: int,
    sample_limit: int = 2000,
) -> Dict[str, int]:
    """Inspects stored vectors for zero-norm, NaN/Inf, or wrong-dimension anomalies."""
    total_indexed = (
        db.query(ComplaintEmbedding)
        .filter(
            ComplaintEmbedding.model_name == model_name,
            ComplaintEmbedding.model_version == model_version,
        )
        .count()
    )
    sample_rows = (
        db.query(ComplaintEmbedding)
        .filter(
            ComplaintEmbedding.model_name == model_name,
            ComplaintEmbedding.model_version == model_version,
        )
        .limit(sample_limit)
        .all()
    )
    zero_count = 0
    nan_count = 0
    wrong_dim_count = 0
    for row in sample_rows:
        vec = list(row.embedding or [])
        if len(vec) != expected_dimension or row.vector_dimension != expected_dimension:
            wrong_dim_count += 1
            continue
        if not all(math.isfinite(float(x)) for x in vec):
            nan_count += 1
            continue
        if sum(float(x) * float(x) for x in vec) <= 1e-12:
            zero_count += 1

    return {
        "total_indexed_vectors": total_indexed,
        "checked_sample_size": len(sample_rows),
        "zero_norm_vectors": zero_count,
        "nan_vectors": nan_count,
        "wrong_dimension_vectors": wrong_dim_count,
    }


def evaluate_retrieval_quality(
    db: Session,
    *,
    embedder: Optional[EmbedderProtocol] = None,
    queries: Optional[List[Dict[str, Any]]] = None,
    top_k: int = 10,
) -> Dict[str, Any]:
    """
    Evaluates semantic retrieval against labeled benchmark queries (Recall@5, Recall@10, MRR,
    CategoryPrecision@5, planted-anomaly detection) plus vector quality checks.
    """
    active_embedder = embedder or get_default_embedder()
    eval_set = queries if queries is not None else load_eval_queries()

    health = check_embedding_health(
        db,
        model_name=active_embedder.model_name,
        model_version=active_embedder.model_version,
        expected_dimension=active_embedder.dimension,
    )

    if health["total_indexed_vectors"] == 0 or not eval_set:
        return {
            "query_count": len(eval_set),
            "recall_at_5": 0.0,
            "recall_at_10": 0.0,
            "mrr": 0.0,
            "precision_at_5": 0.0,
            "planted_anomaly_recall_at_5": 0.0,
            "vector_health": health,
            "per_query": [],
        }

    hits_at_5 = 0
    hits_at_10 = 0
    rr_sum = 0.0
    p5_sum = 0.0
    anomaly_total = 0
    anomaly_hits_5 = 0
    per_query: List[Dict[str, Any]] = []

    for q_spec in eval_set:
        results, _, _, _, latency_ms = search_similar_complaints(
            db=db,
            query=q_spec["query"],
            top_k=top_k,
            embedder=active_embedder,
        )
        rel_flags = [_is_relevant_hit(item, q_spec) for item in results]
        hit_5 = any(rel_flags[:5])
        hit_10 = any(rel_flags[:10])
        if hit_5:
            hits_at_5 += 1
        if hit_10:
            hits_at_10 += 1

        first_rank = next((idx + 1 for idx, ok in enumerate(rel_flags) if ok), None)
        if first_rank is not None:
            rr_sum += 1.0 / first_rank

        denom_5 = min(5, len(rel_flags)) if rel_flags else 1
        p5 = sum(1 for ok in rel_flags[:5] if ok) / denom_5
        p5_sum += p5

        if q_spec.get("slice") == "planted_anomaly":
            anomaly_total += 1
            if hit_5:
                anomaly_hits_5 += 1

        per_query.append(
            {
                "id": q_spec["id"],
                "slice": q_spec.get("slice"),
                "hit_at_5": hit_5,
                "hit_at_10": hit_10,
                "first_relevant_rank": first_rank,
                "precision_at_5": round(p5, 4),
                "latency_ms": latency_ms,
            }
        )

    n = len(eval_set)
    return {
        "query_count": n,
        "model_name": active_embedder.model_name,
        "model_version": active_embedder.model_version,
        "recall_at_5": round(hits_at_5 / n, 4),
        "recall_at_10": round(hits_at_10 / n, 4),
        "mrr": round(rr_sum / n, 4),
        "precision_at_5": round(p5_sum / n, 4),
        "planted_anomaly_recall_at_5": round(anomaly_hits_5 / anomaly_total, 4) if anomaly_total else 0.0,
        "vector_health": health,
        "per_query": per_query,
    }
