import json
import os
from dotenv import load_dotenv

load_dotenv() # Load from .env so the Groq client initializes properly

from app.graph.graph import complaint_graph
from app.graph.state import ComplaintState

def test_pipeline(text: str, current_state: dict = None):
    initial_state: ComplaintState = {"raw_input": text}
    if current_state:
        for k, v in current_state.items():
            if v is not None:
                initial_state[k] = v
                
    result = complaint_graph.invoke(initial_state)
    
    # Clean up internal fields for display
    if "_delta" in result:
        del result["_delta"]
    if "raw_input" in result:
        del result["raw_input"]
    if "input_type" in result:
        del result["input_type"]
        
    return result

print("=== TEST 1: NEW COMPLAINT ===")
input_1 = "Apollo Pharmacy reported discoloured capsules in Amoxicillin Capsules 500 mg. Batch number AMX240602. Manufacturing date March 2026. Expiry date February 2028. Please log this complaint"
res_1 = test_pipeline(input_1)
print(json.dumps(res_1, indent=2))

print("\n=== TEST 2: EDIT DELTA ===")
input_2 = "sorry, the batch number is BMX240602 and the affected quantity is 48 capsules"
res_2 = test_pipeline(input_2, current_state=res_1)
print(json.dumps(res_2, indent=2))

print("\n=== TEST 3: DOCUMENT EXTRACTION ===")
# Simulate the API route prefixing the extracted PDF text
input_3 = "[FILE_CONTENT] CONFIDENTIAL REPORT\nCustomer: PharmaCorp Dist.\nProduct: Ibuprofen 200mg\nBatch: IB-44-X\nIssue: 10 boxes crushed in transit."
res_3 = test_pipeline(input_3)
print(json.dumps(res_3, indent=2))
