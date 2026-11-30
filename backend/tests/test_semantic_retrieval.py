import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.data_eng.retrieval_eval import evaluate_retrieval_quality, load_eval_queries
from app.data_eng.synthetic_generator import generate_synthetic_batch
from app.db.session import get_db
from app.main import app
from app.models.complaint import Base, Complaint, ComplaintEmbedding
from app.qa.taxonomy import classify_complaint
from app.services import retrieval
from app.services.embeddings import (
    DEFAULT_EMBEDDING_MODEL_NAME,
    DEFAULT_EMBEDDING_MODEL_REVISION,
    build_complaint_embedding_text,
    compute_text_hash,
)
from tests.test_synthetic_pipeline import DeterministicMockEmbedder


@pytest.fixture
def seeded_retrieval_db(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'retrieval_test.db'}",
        connect_args={"check_same_thread": False},
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    embedder = DeterministicMockEmbedder()
    monkeypatch.setattr(retrieval, "get_default_embedder", lambda: embedder)

    # Seed clean records covering all templates + planted anomalies + 1 incompatible model-version embedding
    clean_records = generate_synthetic_batch(start_index=0, count=22, seed=42, mode="initial_seed")
    anom_vial = generate_synthetic_batch(start_index=48000, count=2, seed=42, mode="initial_seed")
    anom_tab = generate_synthetic_batch(start_index=48500, count=2, seed=42, mode="initial_seed")
    all_recs = clean_records + anom_vial + anom_tab

    with TestingSession() as db:
        texts = []
        orm_rows = []
        for rec in all_recs:
            cls_res = classify_complaint(rec["complaint_description"])
            cid = uuid.uuid4()
            row = Complaint(
                id=cid,
                status="saved",
                is_synthetic=True,
                synthetic_record_id=rec["synthetic_record_id"],
                complaint_source=rec["complaint_source"],
                customer_name=rec["customer_name"],
                product_name=rec["product_name"],
                product_strength_grade=rec["product_strength_grade"],
                batch_lot_number=rec["batch_lot_number"],
                complaint_type=cls_res.metadata.label,
                complaint_description=rec["complaint_description"],
                risk_severity=cls_res.metadata.base_tier,
            )
            db.add(row)
            orm_rows.append(row)
            texts.append(
                build_complaint_embedding_text(
                    {
                        "product_name": row.product_name,
                        "product_strength_grade": row.product_strength_grade,
                        "complaint_type": row.complaint_type,
                        "batch_lot_number": row.batch_lot_number,
                        "complaint_description": row.complaint_description,
                    }
                )
            )
        db.flush()

        vectors = embedder.embed_texts(texts)
        for row, txt, vec in zip(orm_rows, texts, vectors):
            db.add(
                ComplaintEmbedding(
                    id=uuid.uuid4(),
                    complaint_id=row.id,
                    model_name=DEFAULT_EMBEDDING_MODEL_NAME,
                    model_version=DEFAULT_EMBEDDING_MODEL_REVISION,
                    vector_dimension=384,
                    text_hash=compute_text_hash(txt),
                    embedding=vec,
                )
            )

        # Add an incompatible model_version embedding that MUST be excluded from active search
        incompat_cid = uuid.uuid4()
        db.add(
            Complaint(
                id=incompat_cid,
                status="saved",
                is_synthetic=False,
                product_name="Legacy Product",
                complaint_description="Broken blister seal in legacy model embedding.",
            )
        )
        db.add(
            ComplaintEmbedding(
                id=uuid.uuid4(),
                complaint_id=incompat_cid,
                model_name=DEFAULT_EMBEDDING_MODEL_NAME,
                model_version="old-incompatible-sha",
                vector_dimension=384,
                text_hash="legacy-hash",
                embedding=vectors[0],
            )
        )
        db.commit()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestingSession, embedder
    app.dependency_overrides.clear()
    engine.dispose()


def test_semantic_search_returns_scores_metadata_and_excludes_incompatible_versions_MOCKED_DB(
    client, seeded_retrieval_db
):
    resp = client.post(
        "/api/complaints/search/semantic",
        json={"query": "broken blister seal compromising sterility", "top_k": 5},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["model_name"] == DEFAULT_EMBEDDING_MODEL_NAME
    assert body["model_version"] == DEFAULT_EMBEDDING_MODEL_REVISION
    assert body["vector_dimension"] == 384
    assert body["total_returned"] == 5
    assert all(item["model_version"] == DEFAULT_EMBEDDING_MODEL_REVISION for item in body["results"])
    assert all(item["product_name"] != "Legacy Product" for item in body["results"])
    scores = [item["similarity_score"] for item in body["results"]]
    assert scores == sorted(scores, reverse=True)
    assert body["results"][0]["complaint_type"] == "Sterility / Container-Closure Integrity Breach"


def test_semantic_search_batch_and_include_synthetic_filters_MOCKED_DB(client, seeded_retrieval_db):
    r_batch = client.post(
        "/api/complaints/search/semantic",
        json={
            "query": "broken sterile seal",
            "top_k": 5,
            "batch_lot_number": "SYN-ANOM-VIAL-07",
        },
    )
    assert r_batch.status_code == 200
    assert r_batch.json()["total_returned"] == 2
    assert all(item["batch_lot_number"] == "SYN-ANOM-VIAL-07" for item in r_batch.json()["results"])

    r_no_syn = client.post(
        "/api/complaints/search/semantic",
        json={
            "query": "broken sterile seal",
            "top_k": 5,
            "include_synthetic": False,
        },
    )
    assert r_no_syn.status_code == 200
    assert r_no_syn.json()["total_returned"] == 0


def test_retrieval_evaluation_benchmark_recall_and_vector_health_MOCKED_DB(seeded_retrieval_db):
    TestingSession, embedder = seeded_retrieval_db
    eval_queries = load_eval_queries()
    assert len(eval_queries) == 15

    with TestingSession() as db:
        report = evaluate_retrieval_quality(db, embedder=embedder, queries=eval_queries)

    assert report["query_count"] == 15
    assert report["recall_at_5"] >= 0.85
    assert report["recall_at_10"] >= 0.90
    assert report["planted_anomaly_recall_at_5"] == 1.0
    assert report["vector_health"]["zero_norm_vectors"] == 0
    assert report["vector_health"]["nan_vectors"] == 0
    assert report["vector_health"]["wrong_dimension_vectors"] == 0


def test_hf_inference_embedder_normalizes_and_validates_MOCKED(monkeypatch):
    import math
    import httpx
    from app.services.embeddings import HFInferenceEmbedder, get_default_embedder

    monkeypatch.setenv("EMBEDDING_PROVIDER", "hf_inference")
    monkeypatch.setenv("HF_TOKEN", "hf_test_token")
    embedder = get_default_embedder()
    assert isinstance(embedder, HFInferenceEmbedder)

    raw_vec = [2.0] + [0.0] * 383

    class FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return [raw_vec]

    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: FakeResp())
    out = embedder.embed_texts(["cracked vial"])
    assert len(out) == 1
    assert len(out[0]) == 384
    norm = math.sqrt(sum(x * x for x in out[0]))
    assert abs(norm - 1.0) < 1e-6


def test_auto_provider_falls_back_to_onnx_when_sentence_transformers_missing_MOCKED(monkeypatch):
    import importlib.util
    from app.services import embeddings

    monkeypatch.setenv("EMBEDDING_PROVIDER", "auto")
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None if name == "sentence_transformers" else object())

    sentinel = object()
    monkeypatch.setattr(embeddings, "_cached_onnx_embedder", lambda *args: sentinel)
    assert embeddings.get_default_embedder() is sentinel
