import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

load_dotenv()

# Pull the DB connection string from the environment, fallback to SQLite if not set for local dev testing
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./test.db")

"""
Database Session Setup

Why this file?
This configures the SQLAlchemy engine (the actual connection pool to Postgres)
and the SessionLocal factory (which spins up individual db sessions for requests).
"""

engine = create_engine(DATABASE_URL)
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
