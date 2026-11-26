import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from app.models.complaint import Base

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _alembic_cfg(db_url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_alembic_upgrade_fresh_db_creates_tables_and_indexes_MOCKED_DB(tmp_path, monkeypatch):
    db_url = f"sqlite:///{tmp_path / 'fresh.db'}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    command.upgrade(_alembic_cfg(db_url), "head")

    engine = create_engine(db_url)
    inspector = inspect(engine)
    assert inspector.has_table("complaints")
    assert inspector.has_table("complaint_audit_logs")
    assert inspector.has_table("alembic_version")

    complaint_indexes = {idx["name"] for idx in inspector.get_indexes("complaints")}
    assert {
        "ix_complaints_product_name",
        "ix_complaints_batch_lot_number",
        "ix_complaints_status",
        "ix_complaints_created_at",
        "uq_complaints_dedup_hash",
    }.issubset(complaint_indexes)
    engine.dispose()


def test_alembic_upgrade_existing_db_without_duplicates_succeeds_MOCKED_DB(tmp_path, monkeypatch):
    db_url = f"sqlite:///{tmp_path / 'legacy_clean.db'}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    # Simulate legacy Phase 0 schema created without dedup_hash or date_warnings
    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE complaints (
                    id CHAR(32) PRIMARY KEY,
                    created_at DATETIME,
                    updated_at DATETIME,
                    status VARCHAR NOT NULL,
                    complaint_source VARCHAR,
                    customer_name VARCHAR,
                    product_name VARCHAR,
                    product_strength_grade VARCHAR,
                    batch_lot_number VARCHAR,
                    manufacturing_date VARCHAR,
                    expiry_date VARCHAR,
                    quantity_affected FLOAT,
                    quantity_unit VARCHAR,
                    complaint_type VARCHAR,
                    complaint_date VARCHAR,
                    complaint_description VARCHAR,
                    initial_severity VARCHAR,
                    priority VARCHAR,
                    risk_severity VARCHAR,
                    recommended_action VARCHAR,
                    risk_rationale VARCHAR,
                    completeness_check JSON
                )
                """
            )
        )
        conn.execute(
            text(
                "INSERT INTO complaints (id, status, customer_name, product_name, batch_lot_number, complaint_date, complaint_description) "
                "VALUES (:id1, 'saved', 'Apollo', 'Amoxicillin', 'AMX1', '2026-08-11', 'Discoloured'), "
                "(:id2, 'saved', 'Global', 'Ibuprofen', 'IBU1', '2026-08-12', 'Broken seals')"
            ),
            {"id1": uuid.uuid4().hex, "id2": uuid.uuid4().hex},
        )
    engine.dispose()

    command.upgrade(_alembic_cfg(db_url), "head")

    engine2 = create_engine(db_url)
    inspector = inspect(engine2)
    cols = {c["name"] for c in inspector.get_columns("complaints")}
    assert "dedup_hash" in cols
    assert "date_warnings" in cols
    assert inspector.has_table("complaint_audit_logs")
    with engine2.connect() as conn:
        hashes = [r[0] for r in conn.execute(text("SELECT dedup_hash FROM complaints")).fetchall()]
        assert len(hashes) == 2
        assert all(h is not None for h in hashes)
    engine2.dispose()


def test_alembic_upgrade_existing_db_with_duplicates_halts_with_diagnostic_MOCKED_DB(tmp_path, monkeypatch):
    db_url = f"sqlite:///{tmp_path / 'legacy_dups.db'}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    id1, id2 = uuid.uuid4().hex, uuid.uuid4().hex
    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE complaints (
                    id CHAR(32) PRIMARY KEY,
                    created_at DATETIME,
                    updated_at DATETIME,
                    status VARCHAR NOT NULL,
                    complaint_source VARCHAR,
                    customer_name VARCHAR,
                    product_name VARCHAR,
                    product_strength_grade VARCHAR,
                    batch_lot_number VARCHAR,
                    manufacturing_date VARCHAR,
                    expiry_date VARCHAR,
                    quantity_affected FLOAT,
                    quantity_unit VARCHAR,
                    complaint_type VARCHAR,
                    complaint_date VARCHAR,
                    complaint_description VARCHAR,
                    initial_severity VARCHAR,
                    priority VARCHAR,
                    risk_severity VARCHAR,
                    recommended_action VARCHAR,
                    risk_rationale VARCHAR,
                    completeness_check JSON
                )
                """
            )
        )
        conn.execute(
            text(
                "INSERT INTO complaints (id, status, customer_name, product_name, batch_lot_number, complaint_date, complaint_description) "
                "VALUES (:id1, 'saved', 'Apollo', 'Amoxicillin', 'AMX1', '2026-08-11', 'Discoloured'), "
                "(:id2, 'saved', 'Apollo', 'Amoxicillin', 'AMX1', '2026-08-11', 'Discoloured')"
            ),
            {"id1": id1, "id2": id2},
        )
    engine.dispose()

    with pytest.raises(RuntimeError, match="duplicate complaint records already exist"):
        command.upgrade(_alembic_cfg(db_url), "head")

    # Confirm records were NOT silently deleted or merged
    engine2 = create_engine(db_url)
    with engine2.connect() as conn:
        count = conn.execute(text("SELECT COUNT(*) FROM complaints")).scalar_one()
        assert count == 2
    engine2.dispose()


def test_alembic_upgrade_after_create_all_is_idempotent_MOCKED_DB(tmp_path, monkeypatch):
    db_url = f"sqlite:///{tmp_path / 'create_all.db'}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    engine = create_engine(db_url)
    Base.metadata.create_all(bind=engine)
    engine.dispose()

    command.upgrade(_alembic_cfg(db_url), "head")

    engine2 = create_engine(db_url)
    inspector = inspect(engine2)
    assert inspector.has_table("complaints")
    assert inspector.has_table("complaint_audit_logs")
    assert inspector.has_table("alembic_version")
    engine2.dispose()
