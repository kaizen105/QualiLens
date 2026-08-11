import json
from io import BytesIO
from typing import Dict, Any

from app.graph.state import ComplaintState
from app.graph.utils import parse_llm_json, LLMParseError
from app.services.llm_client import call_llm, LLMCallError
from app.graph.prompts import (
    EXTRACTION_PROMPT, EDIT_DELTA_PROMPT, RISK_ASSESSMENT_PROMPT,
    COMPLETENESS_CHECK_PROMPT, ROUTE_INPUT_PROMPT, GENERATE_REPLY_PROMPT
)



def _clean_state_for_prompt(state: ComplaintState) -> str:
    """Helper to convert the current complaint state into a clean JSON string for context."""
    # Filter out system fields and nulls to keep context window small
    clean_dict = {k: v for k, v in state.items() if not k.startswith("_") and k not in ["raw_input", "input_type", "chat_reply"] and v is not None}
    return json.dumps(clean_dict, indent=2)


def route_input_node(state: ComplaintState) -> dict:
    """
    Node 1: Input Classifier.
    
    Determines the processing route for the incoming raw input. 
    If a '[FILE_CONTENT]' prefix is detected, the payload is routed to the document extraction node.
    Otherwise, an LLM call is utilized to classify the text as a 'new' complaint or an 'edit' to an existing record.
    """
    raw_input = state.get("raw_input", "")
    
    # Route to document processing if the file content delimiter is present.
    if raw_input.startswith("[FILE_CONTENT]"):
        return {"input_type": "document"}
    
    prompt = ROUTE_INPUT_PROMPT.format(user_input=raw_input)
    try:
        response = call_llm(prompt)
        parsed = parse_llm_json(response)
        input_type = parsed.get("input_type", "new")
        return {"input_type": input_type}
    except Exception as e:
        print(f"Routing failed, defaulting to new: {e}")
        return {"input_type": "new"}


def _perform_extraction(raw_input: str) -> dict:
    """Shared helper for new complaint and document extraction."""
    prompt = EXTRACTION_PROMPT.format(user_input=raw_input)
    
    try:
        # First attempt with primary model
        response = call_llm(prompt)
        return parse_llm_json(response)
    except (LLMParseError, LLMCallError) as e:
        # Retry once with a stricter instruction, potentially falling back to the larger model
        print(f"Extraction parsing failed, retrying... Error: {e}")
        retry_prompt = prompt + "\n\nCRITICAL: YOU MUST OUTPUT ONLY VALID JSON. NO MARKDOWN, NO PROSE."
        try:
            response = call_llm(retry_prompt, fallback_model="llama-3.3-70b-versatile")
            return parse_llm_json(response)
        except Exception as retry_e:
            print(f"Extraction retry failed: {retry_e}")
            return {"chat_reply": "Error: Failed to parse complaint details securely."}


def extract_new_complaint_node(state: ComplaintState) -> dict:
    """
    Node 2A: New Complaint Extraction.
    """
    extracted_fields = _perform_extraction(state.get("raw_input", ""))
    return extracted_fields


def extract_edit_delta_node(state: ComplaintState) -> dict:
    """
    Node 2B: Edit / Delta Extraction.
    """
    current_context = _clean_state_for_prompt(state)
    prompt = EDIT_DELTA_PROMPT.format(current_state=current_context, user_input=state.get("raw_input", ""))
    
    try:
        response = call_llm(prompt)
        delta = parse_llm_json(response)
        # We store the delta in a special key so `merge_state_node` can process it deterministically.
        return {"_delta": delta}
    except Exception as e:
        print(f"Edit delta extraction failed: {e}")
        return {"chat_reply": "Error: Failed to process the edit correctly."}


def extract_document_node(state: ComplaintState) -> dict:
    """
    Node 2C: Document Parsing.
    """
    raw_input = state.get("raw_input", "")
    
    # Strip the [FILE_CONTENT] prefix
    if raw_input.startswith("[FILE_CONTENT]"):
        text_content = raw_input.replace("[FILE_CONTENT]", "", 1).strip()
    else:
        text_content = raw_input
        
    extracted_fields = _perform_extraction(text_content)
    return extracted_fields


def merge_state_node(state: ComplaintState) -> dict:
    """
    Node 3: State Merge.
    
    Executes a deterministic dictionary merge of the extracted delta against the current state.
    This architecture intentionally avoids utilizing the LLM for full state mutation to prevent hallucinations 
    or unintended data loss. For 'edit' operations, the `_delta` dictionary is safely applied.
    """
    updates = {}
    
    # If there is a delta (from an edit), we merge it in.
    delta = state.get("_delta")
    if delta and isinstance(delta, dict):
        for k, v in delta.items():
            # Only update if the field is not None in the delta
            # This prevents the LLM from accidentally wiping fields by setting them to null 
            # when it shouldn't.
            if v is not None:
                updates[k] = v
                
    # Clear the delta so it doesn't pollute subsequent runs
    updates["_delta"] = None
    
    return updates


def risk_assessment_node(state: ComplaintState) -> dict:
    """
    Node 4: Risk Assessment.
    """
    current_context = _clean_state_for_prompt(state)
    prompt = RISK_ASSESSMENT_PROMPT.format(current_state=current_context)
    
    try:
        response = call_llm(prompt)
        parsed = parse_llm_json(response)
        
        # Ensure we only pick up the expected keys
        return {
            "risk_severity": parsed.get("risk_severity"),
            "recommended_action": parsed.get("recommended_action"),
            "risk_rationale": parsed.get("risk_rationale"),
        }
    except Exception as e:
        print(f"Risk assessment failed: {e}")
        return {}


def completeness_check_node(state: ComplaintState) -> dict:
    """
    Node 5: Completeness Checker.
    """
    current_context = _clean_state_for_prompt(state)
    prompt = COMPLETENESS_CHECK_PROMPT.format(current_state=current_context)
    
    try:
        response = call_llm(prompt)
        parsed = parse_llm_json(response)
        
        return {
            "completeness_check": {
                "is_complete": parsed.get("is_complete", False),
                "missing_fields": parsed.get("missing_fields", []),
                "note": parsed.get("note", "Completeness check failed.")
            }
        }
    except Exception as e:
        print(f"Completeness check failed: {e}")
        return {}


def generate_reply_node(state: ComplaintState) -> dict:
    """
    Node 6: Generate Chat Reply.
    """
    input_type = state.get("input_type", "new")
    
    current_context = _clean_state_for_prompt(state)
        
    prompt = GENERATE_REPLY_PROMPT.format(
        input_type=input_type,
        current_state=current_context
    )
    
    try:
        reply = call_llm(prompt)
        return {"chat_reply": reply.strip()}
    except Exception as e:
        print(f"Reply generation failed: {e}")
        return {"chat_reply": "I have processed your request."}
