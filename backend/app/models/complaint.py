import uuid
from datetime import datetime, date
from sqlalchemy import Column, String, Float, Date, DateTime, JSON, UUID
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class Complaint(Base):
    """
    SQLAlchemy ORM Model representing a single Customer Complaint.
    
    Why this structure?
    This table serves as the single source of truth for the application. It closely
    mirrors the LangGraph state and Pydantic schemas. 
    
    Why are most fields nullable?
    Because the AI uses progressive extraction. When a user first says "We had a problem 
    with the Amoxicillin batch", we might only know `product_name`. The other fields remain
    NULL until the user provides more info via subsequent messages or documents.
    """
    __tablename__ = "complaints"

    # --- Meta ---
    # The primary key. We use UUIDs to prevent ID guessing and for better distributed scale.
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # Timestamps are automatically managed to track when the complaint was opened/updated.
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    # Status tracks if it's currently being worked on ("draft") or finalized ("saved")
    status = Column(String, default="draft", nullable=False)

    # --- Section 1: Origin & Customer Details ---
    # E.g., "Email", "Phone", "Distributor". Nullable if not provided yet.
    complaint_source = Column(String, nullable=True)
    customer_name = Column(String, nullable=True)

    # --- Section 2: Product & Batch Identification ---
    product_name = Column(String, nullable=True)
    product_strength_grade = Column(String, nullable=True)
    batch_lot_number = Column(String, nullable=True)
    
    # Dates are stored as String in the DB for easy JSON manipulation and to avoid parsing errors.
    manufacturing_date = Column(String, nullable=True)
    expiry_date = Column(String, nullable=True)
    
    quantity_affected = Column(Float, nullable=True)
    quantity_unit = Column(String, nullable=True) # E.g., "kg", "bottles"

    # --- Section 3: Complaint Details ---
    complaint_type = Column(String, nullable=True)
    complaint_date = Column(String, nullable=True)
    # Free-text description of the issue. Can be long, so we use String (which is TEXT in PG).
    complaint_description = Column(String, nullable=True)

    # --- Section 4: Initial Assessment & Priority ---
    # Could be set by user or AI, usually "Low", "Medium", "High", "Critical".
    initial_severity = Column(String, nullable=True)
    priority = Column(String, nullable=True)

    # --- AI Co-Pilot Risk Assessment ---
    # These fields are specifically for the AI's internal reasoning output.
    risk_severity = Column(String, nullable=True)
    recommended_action = Column(String, nullable=True)
    risk_rationale = Column(String, nullable=True)

    # --- Bonus: Completeness Checker ---
    # We use Postgres JSONB for flexible, queryable unstructured data.
    # This will store a dict like: {"is_complete": false, "missing_fields": ["batch"], "note": "..."}
    completeness_check = Column(JSON, nullable=True)
