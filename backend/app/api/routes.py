from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from typing import Optional
from sqlalchemy.orm import Session
from uuid import UUID
import json

from app.db.session import get_db
from app.models.schemas import ComplaintRecordSchema
from pydantic import BaseModel
from app.graph.graph import complaint_graph
from app.graph.state import ComplaintState

import fitz  # PyMuPDF

router = APIRouter(prefix="/api/complaints", tags=["complaints"])

@router.post("/message")
async def process_message(
    session_id: str = Form(...),
    text: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    current_state_json: Optional[str] = Form(None), 
    db: Session = Depends(get_db)
):
    """
    Primary ingestion endpoint for LangGraph execution.
    Accepts raw text or PDF payloads alongside the current form state for context-aware processing.
    """
    
    raw_input = ""
    
    if file:
        if file.filename.endswith(".pdf"):
            try:
                # Utilize PyMuPDF (fitz) for robust, layout-aware PDF text extraction
                pdf_bytes = await file.read()
                doc = fitz.open(stream=pdf_bytes, filetype="pdf")
                extracted_text = ""
                for page in doc:
                    extracted_text += page.get_text() + "\n"
                raw_input = f"[FILE_CONTENT] {extracted_text}"
            except Exception as e:
                raise HTTPException(status_code=400, detail=f"Failed to process PDF via PyMuPDF: {e}")
        else:
            content = await file.read()
            raw_input = f"[FILE_CONTENT] {content.decode('utf-8')}"
    elif text:
        raw_input = text
    else:
        raise HTTPException(status_code=400, detail="Must provide either 'text' or 'file'")

    initial_state: ComplaintState = {"raw_input": raw_input}
    
    if current_state_json:
        try:
            passed_state = json.loads(current_state_json)
            for k, v in passed_state.items():
                if v is not None:
                    initial_state[k] = v
        except json.JSONDecodeError:
            print("Warning: current_state_json was invalid JSON. Ignoring.")

    try:
        final_state = complaint_graph.invoke(initial_state)
    except Exception as e:
        print(f"Graph execution failed: {e}")
        raise HTTPException(status_code=500, detail="Internal AI Processing Error.")
    
    if "_delta" in final_state:
        del final_state["_delta"]
    if "raw_input" in final_state:
        del final_state["raw_input"]
    if "input_type" in final_state:
        del final_state["input_type"]
        
    chat_reply = final_state.pop("chat_reply", None)

    return {
        "state": final_state,
        "chat_reply": chat_reply
    }

from app.models.complaint import Complaint
import uuid

@router.post("/{complaint_id}/save", response_model=ComplaintRecordSchema)
async def save_complaint(complaint_id: UUID, complaint_data: dict, db: Session = Depends(get_db)):
    # 1. Initialize SQLAlchemy model mapped from the incoming verified state
    db_complaint = Complaint(id=complaint_id, **{k: v for k, v in complaint_data.items() if hasattr(Complaint, k) and k != 'id'})
    db_complaint.status = "saved"
    
    db.add(db_complaint)
    try:
        db.commit()
        db.refresh(db_complaint)
    except Exception as e:
        db.rollback()
        print("SAVE ERROR:", repr(e))
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
        
    return db_complaint

@router.get("/{complaint_id}", response_model=ComplaintRecordSchema)
async def get_complaint(complaint_id: UUID, db: Session = Depends(get_db)):
    mock_response = ComplaintRecordSchema(id=complaint_id, status="saved")
    return mock_response
