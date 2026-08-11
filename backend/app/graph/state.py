from typing import TypedDict, Optional, Dict, Any

class ComplaintState(TypedDict):
    """
    LangGraph State TypedDict for the Complaint Management workflow.
    
    Why this TypedDict?
    LangGraph requires a state definition to pass data between nodes. Every node 
    receives this dictionary, can read from it, and returns a dictionary with updates 
    that get merged into this state.
    
    Why are date fields typed as Optional[str] here but Optional[date] in the DB/Pydantic?
    Because the LangGraph state is continuously serialized/deserialized as JSON as it
    moves between nodes and potentially across process boundaries. Native Python `date`
    objects aren't automatically JSON serializable. Keeping them as ISO-format strings
    in the graph state simplifies the logic dramatically. They will be cast to real
    `date` objects right before saving to Postgres or returning via FastAPI.
    """
    # --- System / Input ---
    # The raw message or extracted document text provided by the user
    raw_input: Optional[str]
    # Classified type: "new", "edit", or "document"
    input_type: Optional[str] 
    
    # --- System / Output ---
    # The final natural language message the bot sends to the user
    chat_reply: Optional[str]
    
    # Internal: Tracks delta updates during an edit flow before merging
    _delta: Optional[Dict[str, Any]]
    
    # --- Complaint Record Fields ---
    # Origin & Customer Details
    complaint_source: Optional[str]
    customer_name: Optional[str]
    
    # Product & Batch Identification
    product_name: Optional[str]
    product_strength_grade: Optional[str]
    batch_lot_number: Optional[str]
    manufacturing_date: Optional[str] 
    expiry_date: Optional[str]
    quantity_affected: Optional[float]
    quantity_unit: Optional[str]
    
    # Complaint Details
    complaint_type: Optional[str]
    complaint_date: Optional[str]
    complaint_description: Optional[str]
    
    # Initial Assessment & Priority
    initial_severity: Optional[str]
    priority: Optional[str]
    
    # AI Co-Pilot Risk Assessment
    risk_severity: Optional[str]
    recommended_action: Optional[str]
    risk_rationale: Optional[str]
    
    # Completeness Checker
    completeness_check: Optional[Dict[str, Any]]
