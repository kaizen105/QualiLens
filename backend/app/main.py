from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import router as complaints_router

"""
FastAPI Application Entrypoint

What it does:
Instantiates the FastAPI application, configures global middleware (like CORS),
and includes the API routers.

Why CORS?
During local development, the React frontend runs on a different port (e.g., 5173) 
than the FastAPI backend (8000). CORS middleware is required to allow the browser 
to make these cross-origin requests.
"""

app = FastAPI(
    title="AIVOA Complaint Management API",
    description="Backend API for the AI-powered Complaint Copilot",
    version="1.0.0"
)

# Configure CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict this to the exact frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include the endpoints defined in api/routes.py
app.include_router(complaints_router)

@app.get("/health")
def health_check():
    """
    Simple health check endpoint to verify the server is running.
    """
    return {"status": "ok"}
