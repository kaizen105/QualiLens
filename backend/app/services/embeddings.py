import hashlib
import logging
import math
import os
from functools import lru_cache
from typing import Dict, Iterable, List, Optional, Protocol, Sequence

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
DEFAULT_EMBEDDING_MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
DEFAULT_EMBEDDING_DIMENSION = 384
DEFAULT_EMBEDDING_BATCH_SIZE = 128


def get_embedding_config() -> tuple[str, str, int, int]:
    model_name = os.getenv("EMBEDDING_MODEL_NAME", DEFAULT_EMBEDDING_MODEL_NAME).strip()
    model_revision = os.getenv("EMBEDDING_MODEL_REVISION", DEFAULT_EMBEDDING_MODEL_REVISION).strip()
    try:
        dim = int(os.getenv("EMBEDDING_DIMENSION", str(DEFAULT_EMBEDDING_DIMENSION)))
    except ValueError:
        dim = DEFAULT_EMBEDDING_DIMENSION
    try:
        batch_size = max(1, int(os.getenv("EMBEDDING_BATCH_SIZE", str(DEFAULT_EMBEDDING_BATCH_SIZE))))
    except ValueError:
        batch_size = DEFAULT_EMBEDDING_BATCH_SIZE
    return model_name, model_revision, dim, batch_size


class EmbedderProtocol(Protocol):
    model_name: str
    model_version: str
    dimension: int

    def embed_texts(self, texts: Sequence[str], batch_size: int = 128) -> List[List[float]]:
        ...


def build_complaint_embedding_text(record: Dict) -> str:
    """Builds the canonical text representation of a complaint for semantic embedding."""
    parts: List[str] = []
    product = (record.get("product_name") or "").strip()
    strength = (record.get("product_strength_grade") or "").strip()
    if product:
        parts.append(f"Product: {product} {strength}".strip())
    ctype = (record.get("complaint_type") or "").strip()
    if ctype:
        parts.append(f"Category: {ctype}")
    batch = (record.get("batch_lot_number") or "").strip()
    if batch:
        parts.append(f"Batch: {batch}")
    desc = (record.get("complaint_description") or "").strip()
    if desc:
        parts.append(f"Description: {desc}")
    return "\n".join(parts)


def compute_text_hash(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def validate_embedding_vector(vector: Iterable[float], expected_dimension: int) -> List[float]:
    """
    Validates that an embedding vector has exact expected dimension, all finite values,
    and non-zero L2 norm. Raises ValueError on invalid/corrupt embeddings.
    """
    vec = [float(x) for x in vector]
    if len(vec) != expected_dimension:
        raise ValueError(f"Embedding dimension mismatch: expected {expected_dimension}, got {len(vec)}")
    if not all(math.isfinite(x) for x in vec):
        raise ValueError("Embedding contains NaN or infinite values.")
    norm_sq = sum(x * x for x in vec)
    if norm_sq <= 1e-12:
        raise ValueError("Embedding is a zero-norm vector.")
    return vec


class SentenceTransformerEmbedder:
    """Hugging Face SentenceTransformer embedder pinned to an explicit model revision."""

    def __init__(self, model_name: str, model_version: str, dimension: int) -> None:
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self.model_version = model_version
        self.dimension = dimension
        logger.info("Loading SentenceTransformer %s@%s", model_name, model_version)
        self._model = SentenceTransformer(model_name, revision=model_version, device="cpu")
        model_dim = self._model.get_sentence_embedding_dimension()
        if model_dim is not None and int(model_dim) != dimension:
            raise ValueError(
                f"Configured EMBEDDING_DIMENSION={dimension} does not match model {model_name} dim={model_dim}"
            )

    def embed_texts(self, texts: Sequence[str], batch_size: int = 128) -> List[List[float]]:
        if not texts:
            return []
        arr = self._model.encode(
            list(texts),
            batch_size=batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return [arr[i].tolist() for i in range(len(texts))]


@lru_cache(maxsize=2)
def _cached_embedder(model_name: str, model_version: str, dimension: int) -> SentenceTransformerEmbedder:
    return SentenceTransformerEmbedder(model_name=model_name, model_version=model_version, dimension=dimension)


def get_default_embedder() -> SentenceTransformerEmbedder:
    model_name, model_revision, dim, _ = get_embedding_config()
    return _cached_embedder(model_name, model_revision, dim)
