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
    generate_reply_node,
)


def route_condition(state: ComplaintState) -> str:
    """Routes after route_input_node; short-circuits to END if an error occurred."""
    if state.get("error"):
        return END
    input_type = state.get("input_type", "new")
    if input_type == "edit":
        return "extract_edit_delta_node"
    if input_type == "document":
        return "extract_document_node"
    return "extract_new_complaint_node"


def extraction_condition(state: ComplaintState) -> str:
    """Short-circuits to END if extraction failed; otherwise proceeds to merge_state_node."""
    if state.get("error"):
        return END
    return "merge_state_node"


def build_graph():
    """
    Constructs and configures the LangGraph StateGraph orchestration pipeline.
    Critical errors during routing or extraction short-circuit directly to END.
    """
    builder = StateGraph(ComplaintState)

    builder.add_node("route_input_node", route_input_node)
    builder.add_node("extract_new_complaint_node", extract_new_complaint_node)
    builder.add_node("extract_edit_delta_node", extract_edit_delta_node)
    builder.add_node("extract_document_node", extract_document_node)
    builder.add_node("merge_state_node", merge_state_node)
    builder.add_node("risk_assessment_node", risk_assessment_node)
    builder.add_node("completeness_check_node", completeness_check_node)
    builder.add_node("generate_reply_node", generate_reply_node)

    builder.set_entry_point("route_input_node")

    builder.add_conditional_edges(
        "route_input_node",
        route_condition,
        {
            "extract_new_complaint_node": "extract_new_complaint_node",
            "extract_edit_delta_node": "extract_edit_delta_node",
            "extract_document_node": "extract_document_node",
            END: END,
        },
    )

    for extract_node in (
        "extract_new_complaint_node",
        "extract_edit_delta_node",
        "extract_document_node",
    ):
        builder.add_conditional_edges(
            extract_node,
            extraction_condition,
            {
                "merge_state_node": "merge_state_node",
                END: END,
            },
        )

    builder.add_edge("merge_state_node", "risk_assessment_node")
    builder.add_edge("risk_assessment_node", "completeness_check_node")
    builder.add_edge("completeness_check_node", "generate_reply_node")
    builder.add_edge("generate_reply_node", END)

    return builder.compile()


complaint_graph = build_graph()
