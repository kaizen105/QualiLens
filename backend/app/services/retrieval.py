import logging
import math
import time
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.complaint import Complaint, ComplaintEmbedding
from app.services.embeddings import (
    EmbedderProtocol,
    get_default_embedder,
    validate_embedding_vector,
)

logger = logging.getLogger(__name__)


def _cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a <= 1e-12 or norm_b <= 1e-12:
        return 0.0
    return max(-1.0, min(1.0, dot / (norm_a * norm_b)))


def search_similar_complaints(
    *,
    db: Session,
    query: str,
    top_k: int = 10,
    embedder: Optional[EmbedderProtocol] = None,
    model_name: Optional[str] = None,
    model_version: Optional[str] = None,
    product_name: Optional[str] = None,
    batch_lot_number: Optional[str] = None,
    status: Optional[str] = None,
    include_synthetic: bool = True,
) -> Tuple[List[Dict[str, Any]], str, str, int, float]:
    """
    Performs semantic similarity search over complaint_embeddings explicitly filtered
    by (model_name, model_version, vector_dimension) so incompatible embeddings are never mixed.
    Uses pgvector cosine_distance on PostgreSQL and exact cosine similarity on SQLite.
    """
    start = time.perf_counter()
    active_embedder = embedder or get_default_embedder()
    target_model = model_name or active_embedder.model_name
    target_version = model_version or active_embedder.model_version
    expected_dim = active_embedder.dimension

    raw_vecs = active_embedder.embed_texts([query], batch_size=1)
    if not raw_vecs:
        raise ValueError("Embedder returned no vector for query.")
    query_vec = validate_embedding_vector(raw_vecs[0], expected_dim)

    base_query = (
        db.query(Complaint, ComplaintEmbedding)
        .join(ComplaintEmbedding, ComplaintEmbedding.complaint_id == Complaint.id)
        .filter(
            ComplaintEmbedding.model_name == target_model,
            ComplaintEmbedding.model_version == target_version,
            ComplaintEmbedding.vector_dimension == expected_dim,
        )
    )

    if not include_synthetic:
        base_query = base_query.filter(Complaint.is_synthetic.is_(False))
    if status is not None:
        base_query = base_query.filter(Complaint.status == status)
    if product_name and product_name.strip():
        escaped = product_name.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        base_query = base_query.filter(Complaint.product_name.ilike(f"%{escaped}%", escape="\\"))
    if batch_lot_number and batch_lot_number.strip():
        escaped = batch_lot_number.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        base_query = base_query.filter(Complaint.batch_lot_number.ilike(f"%{escaped}%", escape="\\"))

    dialect_name = db.bind.dialect.name if db.bind is not None else "sqlite"
    results: List[Dict[str, Any]] = []

    if dialect_name == "postgresql":
        distance_expr = ComplaintEmbedding.embedding.cosine_distance(query_vec).label("distance")
        rows = (
            base_query.add_columns(distance_expr)
            .order_by(distance_expr.asc())
            .limit(top_k)
            .all()
        )
        for complaint, emb, distance in rows:
            sim = round(max(0.0, min(1.0, 1.0 - float(distance))), 6)
            results.append(_format_result_row(complaint, emb, sim))
    else:
        rows = base_query.all()
        scored: List[Tuple[float, Complaint, ComplaintEmbedding]] = []
        for complaint, emb in rows:
            sim = _cosine_similarity(query_vec, list(emb.embedding))
            scored.append((sim, complaint, emb))
        scored.sort(key=lambda item: item[0], reverse=True)
        for sim, complaint, emb in scored[:top_k]:
            results.append(_format_result_row(complaint, emb, round(float(sim), 6)))

    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
    return results, target_model, target_version, expected_dim, latency_ms


def _format_result_row(complaint: Complaint, emb: ComplaintEmbedding, similarity_score: float) -> Dict[str, Any]:
    effective_severity = (
        complaint.qa_reviewer_severity
        if complaint.qa_reviewer_severity is not None
        else complaint.risk_severity
    )
    return {
        "complaint_id": complaint.id,
        "similarity_score": similarity_score,
        "product_name": complaint.product_name,
        "batch_lot_number": complaint.batch_lot_number,
        "complaint_type": complaint.complaint_type,
        "risk_severity": complaint.risk_severity,
        "effective_severity": effective_severity,
        "complaint_description": complaint.complaint_description,
        "is_synthetic": bool(complaint.is_synthetic),
        "synthetic_record_id": complaint.synthetic_record_id,
        "model_name": emb.model_name,
        "model_version": emb.model_version,
    }
