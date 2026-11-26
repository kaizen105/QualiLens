from app.db.session import engine
from app.models.complaint import Base


def init_db():
    """
    Legacy convenience initializer for fresh local dev databases via create_all().
    Note: For managed environments and existing databases, prefer `alembic upgrade head`.
    create_all(checkfirst=True) skips tables that already exist and will not add new
    columns/constraints to pre-existing tables; Alembic handles incremental upgrades.
    """
    Base.metadata.create_all(bind=engine, checkfirst=True)


if __name__ == "__main__":
    init_db()
    print("Database tables initialized (checkfirst=True). For schema upgrades, run: alembic upgrade head")
