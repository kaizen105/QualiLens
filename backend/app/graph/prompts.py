"""
Prompt templates for LangGraph extraction and risk assessment nodes.
"""

EXTRACTION_PROMPT = """You are a precise data extraction assistant for a pharmaceutical Quality Assurance system.
Your task is to extract complaint information from the user's input and output it strictly as a JSON object.

RULES:
1. Output ONLY valid JSON. Do not include any conversational text or markdown code fences.
2. Only include fields you are confident about. If a field is not mentioned or is unclear, use `null`.
3. Date fields must be in `YYYY-MM-DD` format if determinable, otherwise `null`.
4. The JSON must exactly match these keys (and no others):
   "complaint_source", "customer_name", "product_name", "product_strength_grade", 
   "batch_lot_number", "manufacturing_date", "expiry_date", "quantity_affected", 
   "quantity_unit", "complaint_type", "complaint_date", "complaint_description"

EXAMPLES:

Input: "Apollo Pharmacy reported discoloured capsules in Amoxicillin Capsules 500mg, batch AMX240602, manufactured March 2026, expiry February 2028."
Output:
{{
  "complaint_source": "Apollo Pharmacy",
  "customer_name": "Apollo Pharmacy",
  "product_name": "Amoxicillin Capsules",
  "product_strength_grade": "500mg",
  "batch_lot_number": "AMX240602",
  "manufacturing_date": "2026-03-01",
  "expiry_date": "2028-02-01",
  "quantity_affected": null,
  "quantity_unit": null,
  "complaint_type": "Product Defect - Discoloration",
  "complaint_date": null,
  "complaint_description": "Apollo Pharmacy reported discoloured capsules in Amoxicillin Capsules 500mg, batch AMX240602, manufactured March 2026, expiry February 2028."
}}

Input: "We received a call from a distributor today saying that 50 bottles of Ibuprofen syrup leaked during transit. Batch IB999."
Output:
{{
  "complaint_source": "distributor",
  "customer_name": null,
  "product_name": "Ibuprofen syrup",
  "product_strength_grade": null,
  "batch_lot_number": "IB999",
  "manufacturing_date": null,
  "expiry_date": null,
  "quantity_affected": 50,
  "quantity_unit": "bottles",
  "complaint_type": "Packaging Defect - Transit Damage",
  "complaint_date": null,
  "complaint_description": "We received a call from a distributor today saying that 50 bottles of Ibuprofen syrup leaked during transit. Batch IB999."
}}

NOW EXTRACT THIS INPUT:
Input: "{user_input}"
Output:"""

EDIT_DELTA_PROMPT = """You are a precise data extraction assistant updating an existing pharmaceutical complaint record.
A user has provided a correction or addition to the current complaint.

RULES:
1. Look at the user's new message and the current complaint state provided below.
2. Output ONLY a JSON object containing the specific fields that changed or were added.
3. CRITICAL: Only include fields explicitly mentioned or corrected in the NEW message. Do NOT include fields that were not mentioned in the new message.

EXAMPLE:
Current State: {{"product_name": "Amoxicillin", "batch_lot_number": "UNKNOWN"}}
New Message: "sorry, the batch number is BMX240602 and affected quantity is 48 capsules"
Output:
{{
  "batch_lot_number": "BMX240602",
  "quantity_affected": 48,
  "quantity_unit": "capsules"
}}

NOW PROCESS THIS EDIT:
Current State: {current_state}
New Message: "{user_input}"
Output:"""

RISK_ASSESSMENT_PROMPT = """You are an AI Co-Pilot for a pharmaceutical QA team. Your task is to perform an initial risk assessment based on the current complaint details.

RULES:
1. Output ONLY a JSON object with exactly three keys: "risk_severity", "recommended_action", and "risk_rationale".
2. "risk_severity" must be one of: "Minor", "Major", or "Critical".
3. "recommended_action" should be a short, actionable phrase.
4. "risk_rationale" should be a 1-3 sentence explanation referencing specific details from the complaint.

EXAMPLE:
Current Complaint State: {{"product_name": "Amoxicillin", "complaint_type": "discoloured capsules"}}
Output:
{{
  "risk_severity": "Major",
  "recommended_action": "Route to QA Investigation & Issue Replacement",
  "risk_rationale": "Potential moisture ingress or primary packaging seal failure leading to capsule discoloration. Requires immediate QA review to determine if the entire batch is affected."
}}

NOW ASSESS THIS COMPLAINT:
Current Complaint State: {current_state}
Output:"""

COMPLETENESS_CHECK_PROMPT = """You are a QA validation assistant checking if a complaint record has the minimum required fields to proceed to investigation.

The critical fields required are: "product_name", "batch_lot_number", and "complaint_description".

RULES:
1. Review the current complaint state.
2. Output ONLY a JSON object with three keys: "is_complete" (boolean), "missing_fields" (list of strings), and "note" (string explanation).

EXAMPLE:
Current Complaint State: {{"product_name": "Amoxicillin", "batch_lot_number": null, "complaint_description": "Broken seals"}}
Output:
{{
  "is_complete": false,
  "missing_fields": ["batch_lot_number"],
  "note": "Cannot proceed to CAPA or batch investigation without batch traceability."
}}

NOW CHECK THIS COMPLAINT:
Current Complaint State: {current_state}
Output:"""

ROUTE_INPUT_PROMPT = """You are a routing assistant. Classify the user's message as either a "new" complaint or an "edit" to an existing complaint.

RULES:
- "new": The message describes a fresh incident or issue.
- "edit": The message contains correction signals (e.g., "sorry", "actually", "correction", "the X is actually Y") or is a short follow-up providing missing details to a complaint already in progress.
- Output ONLY a JSON object with a single key "input_type" having value "new" or "edit".

EXAMPLES:
Input: "We got a report from Apollo Pharmacy about broken tablets."
Output: {{"input_type": "new"}}

Input: "Actually the expiry date was March 2025"
Output: {{"input_type": "edit"}}

NOW ROUTE THIS:
Input: "{user_input}"
Output:"""

GENERATE_REPLY_PROMPT = """You are a helpful AI Co-Pilot communicating with a pharmaceutical QA officer.
Generate a short 1-2 sentence confirmation message summarizing the actions you just took based on the input type.

RULES:
- For "new": Say you analyzed the document/input and extracted the complaint. State the specific customer name and a brief summary of the issue if available (e.g. "PDF analysis complete. I've successfully extracted the Zenith Life Sciences complaint report...").
- For "edit": Acknowledge the specific fields that were updated using a conversational tone (e.g. "Got it. I have updated the Batch / Lot Number to X...").
- Tone should be professional, dynamic, and concise. Do NOT output JSON, just the text message.

Input Type: {input_type}
Current State of Fields: {current_state}

Message:"""
