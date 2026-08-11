from langgraph.graph import StateGraph, END
from app.graph.state import ComplaintState
from app.graph.nodes import (
    route_input_node,
    extract_new_complaint_node,
    extract_edit_delta_node,
    extract_document_node,
    merge_state_node,
    risk_assessment_node,
    completeness_check_node,
    generate_reply_node
)

def route_condition(state: ComplaintState) -> str:
    """
    Helper function for the conditional edge.
    Reads the `input_type` from the state and returns the name of the next node.
    """
    input_type = state.get("input_type", "new")
    if input_type == "edit":
        return "extract_edit_delta_node"
    elif input_type == "document":
        return "extract_document_node"
    return "extract_new_complaint_node"

def build_graph():
    """
    Constructs and configures the LangGraph StateGraph orchestration pipeline.
    
    Architecture Note:
    The pipeline utilizes a graph-based state machine architecture. A conditional 
    routing node at the entry point dynamically directs traffic based on the input payload 
    (new text, edit delta, or document extraction). All paths subsequently converge into 
    a unified, deterministic pipeline (Merge -> Risk Assessment -> Completeness -> Reply) 
    to ensure consistent data processing and state integrity.
    """
    builder = StateGraph(ComplaintState)

    # 1. Add all nodes to the graph
    builder.add_node("route_input_node", route_input_node)
    builder.add_node("extract_new_complaint_node", extract_new_complaint_node)
    builder.add_node("extract_edit_delta_node", extract_edit_delta_node)
    builder.add_node("extract_document_node", extract_document_node)
    builder.add_node("merge_state_node", merge_state_node)
    builder.add_node("risk_assessment_node", risk_assessment_node)
    builder.add_node("completeness_check_node", completeness_check_node)
    builder.add_node("generate_reply_node", generate_reply_node)

    # 2. Define the Entry Point
    builder.set_entry_point("route_input_node")

    # 3. Add the conditional router
    builder.add_conditional_edges(
        "route_input_node",
        route_condition,
        {
            "extract_new_complaint_node": "extract_new_complaint_node",
            "extract_edit_delta_node": "extract_edit_delta_node",
            "extract_document_node": "extract_document_node"
        }
    )

    # 4. Wire the extraction nodes to the merge node
    builder.add_edge("extract_new_complaint_node", "merge_state_node")
    builder.add_edge("extract_edit_delta_node", "merge_state_node")
    builder.add_edge("extract_document_node", "merge_state_node")

    # 5. Wire the rest of the linear pipeline
    builder.add_edge("merge_state_node", "risk_assessment_node")
    builder.add_edge("risk_assessment_node", "completeness_check_node")
    builder.add_edge("completeness_check_node", "generate_reply_node")
    
    # 6. End the graph
    builder.add_edge("generate_reply_node", END)

    # Compile the graph into an executable application
    return builder.compile()

# A pre-compiled instance ready for use by the API
complaint_graph = build_graph()
