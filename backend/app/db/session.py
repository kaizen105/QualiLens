import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

load_dotenv()

# Pull the DB connection string from the environment (DOCKER_DATABASE_URL prevents container .env overrides), fallback to SQLite for local dev
DATABASE_URL = os.getenv("DOCKER_DATABASE_URL") or os.getenv("DATABASE_URL", "sqlite:///./test.db")

_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args=_connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """
    Dependency generator for FastAPI.
    Yields a database session and ensures it is closed after the request is finished.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
