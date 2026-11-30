import logging
import os

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import router as complaints_router

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)

app = FastAPI(
    title="QualiLens Quality Intelligence API",
    description="Backend API for QualiLens AI-powered Pharmaceutical Quality Intelligence Platform",
    version="1.0.0",
)

_raw_origins = os.getenv(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
allowed_origins = [origin.strip() for origin in _raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

app.include_router(complaints_router)


@app.api_route("/", methods=["GET", "HEAD"])
def root_status():
    """Lightweight root status endpoint for platform probes."""
    return {"status": "ok", "service": "QualiLens API"}


@app.api_route("/health", methods=["GET", "HEAD"])
def health_check():
    """Simple health check endpoint supporting both GET and HEAD monitors."""
    return {"status": "ok"}
