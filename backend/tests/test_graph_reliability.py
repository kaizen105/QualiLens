import json
from unittest.mock import MagicMock

from app.graph import nodes
from app.graph.graph import complaint_graph
from app.services.llm_client import LLMResult, LLMUnavailableError


def _llm_result(content: str, model: str = "llama-3.1-8b-instant") -> LLMResult:
    return LLMResult(
        content=content,
        model=model,
        fallback_used=False,
        latency_ms=12.5,
        prompt_tokens=10,
        completion_tokens=5,
        total_tokens=15,
    )


def _valid_envelope_payload() -> dict:
    return {
        "facts": {
            "complaint_source": "Apollo Pharmacy",
            "customer_name": "Apollo Pharmacy",
            "product_name": "Amoxicillin Capsules",
            "product_strength_grade": "500mg",
            "batch_lot_number": "AMX240602",
            "manufacturing_date": "2026-03",
            "expiry_date": "2028-02",
            "quantity_affected": 4,
            "quantity_unit": "bottles",
            "complaint_date": "2026-08-11",
            "complaint_description": "Discoloured capsules in 4 bottles.",
        },
        "suggested_complaint_type": "Product Defect - Discoloration",
        "evidence": {
            "complaint_source": {"evidence_quote": "Apollo Pharmacy", "page_number": None},
            "customer_name": {"evidence_quote": "Apollo Pharmacy", "page_number": None},
            "product_name": {"evidence_quote": "Amoxicillin Capsules", "page_number": None},
            "product_strength_grade": {"evidence_quote": "500mg", "page_number": None},
            "batch_lot_number": {"evidence_quote": "AMX240602", "page_number": None},
            "manufacturing_date": {"evidence_quote": "March 2026", "page_number": None},
            "expiry_date": {"evidence_quote": "February 2028", "page_number": None},
            "quantity_affected": {"evidence_quote": "4 bottles", "page_number": None},
            "quantity_unit": {"evidence_quote": "4 bottles", "page_number": None},
            "complaint_date": {"evidence_quote": "2026-08-11", "page_number": None},
            "complaint_description": {"evidence_quote": "Discoloured capsules in 4 bottles.", "page_number": None},
        },
    }


_SOURCE_TEXT = (
    "Apollo Pharmacy reported on 2026-08-11 about Amoxicillin Capsules 500mg, "
    "batch AMX240602, manufactured March 2026, expiry February 2028. "
    "Discoloured capsules in 4 bottles."
)


def test_graph_halts_on_router_llm_failure_MOCKED(monkeypatch):
    mock_call = MagicMock(side_effect=LLMUnavailableError("Groq down"))
    monkeypatch.setattr(nodes, "call_llm_with_telemetry", mock_call)

    result = complaint_graph.invoke({"raw_input": _SOURCE_TEXT})

    assert result.get("error") is not None
    assert result["error"]["code"] == "LLM_UNAVAILABLE"
    assert result["error"]["node"] == "route_input_node"
    assert result["chat_reply"] == nodes.ERROR_REPLY_ROUTING
    assert "processed your request" not in result["chat_reply"].lower()
    assert mock_call.call_count == 1


def test_graph_halts_on_extraction_failure_MOCKED(monkeypatch):
    mock_call = MagicMock(
        side_effect=[
            _llm_result('{"input_type": "new"}'),
            LLMUnavailableError("Groq down during extraction"),
        ]
    )
    monkeypatch.setattr(nodes, "call_llm_with_telemetry", mock_call)

    result = complaint_graph.invoke({"raw_input": _SOURCE_TEXT})

    assert result.get("error") is not None
    assert result["error"]["code"] == "LLM_UNAVAILABLE"
    assert result["error"]["node"] == "extract_new_complaint_node"
    assert result["chat_reply"] == nodes.ERROR_REPLY_EXTRACTION
    assert mock_call.call_count == 2


def test_graph_halts_on_edit_delta_failure_MOCKED(monkeypatch):
    mock_call = MagicMock(
        side_effect=[
            _llm_result('{"input_type": "edit"}'),
            LLMUnavailableError("Groq down during edit"),
        ]
    )
    monkeypatch.setattr(nodes, "call_llm_with_telemetry", mock_call)

    result = complaint_graph.invoke(
        {
            "raw_input": "Actually the batch is BMX999",
            "product_name": "Amoxicillin",
            "batch_lot_number": "OLD123",
        }
    )

    assert result.get("error") is not None
    assert result["error"]["node"] == "extract_edit_delta_node"
    assert result["chat_reply"] == nodes.ERROR_REPLY_EDIT
    assert result["batch_lot_number"] == "OLD123"
    assert mock_call.call_count == 2


def test_graph_partial_failure_risk_and_reply_returns_fields_and_warnings_MOCKED(monkeypatch):
    mock_call = MagicMock(
        side_effect=[
            _llm_result('{"input_type": "new"}'),
            _llm_result(json.dumps(_valid_envelope_payload())),
            LLMUnavailableError("Risk signal LLM down"),
            LLMUnavailableError("Reply node LLM down"),
        ]
    )
    monkeypatch.setattr(nodes, "call_llm_with_telemetry", mock_call)

    result = complaint_graph.invoke({"raw_input": _SOURCE_TEXT})

    assert result.get("error") is None
    assert result["product_name"] == "Amoxicillin Capsules"
    assert result["batch_lot_number"] == "AMX240602"
    # Phase 4 Decision 2: deterministic rubric runs on verified text when signal LLM fails
    assert result["risk_severity"] == "Major"
    assert result["complaint_category"] == "STABILITY_POTENCY_DEFECT"
    assert result["qa_assessment"]["signal_source"] == "deterministic_only_degraded_llm"
    assert result["completeness_check"]["is_complete"] is True
    assert result["chat_reply"] == nodes.WARNING_REPLY_GENERATION_FAILED
    assert len(result["warnings"]) == 2
    assert any("signal enrichment unavailable" in w.lower() for w in result["warnings"])
    assert mock_call.call_count == 4


def test_graph_happy_path_new_complaint_and_telemetry_MOCKED(monkeypatch):
    qa_signal_payload = {
        "proposed_category": "STABILITY_POTENCY_DEFECT",
        "stability_or_physical_change": True,
        "signal_evidence_quotes": {"stability_or_physical_change": "Discoloured capsules"},
    }
    mock_call = MagicMock(
        side_effect=[
            _llm_result('{"input_type": "new"}'),
            _llm_result(json.dumps(_valid_envelope_payload())),
            _llm_result(json.dumps(qa_signal_payload)),
            _llm_result("Extracted Apollo Pharmacy complaint for Amoxicillin Capsules."),
        ]
    )
    monkeypatch.setattr(nodes, "call_llm_with_telemetry", mock_call)

    result = complaint_graph.invoke({"raw_input": _SOURCE_TEXT})

    assert result.get("error") is None
    assert result.get("warnings") is None
    assert result["product_name"] == "Amoxicillin Capsules"
    assert result["risk_severity"] == "Major"
    assert result["complaint_category"] == "STABILITY_POTENCY_DEFECT"
    assert result["completeness_check"]["is_complete"] is True
    assert "Apollo Pharmacy" in result["chat_reply"]
    assert len(result["telemetry"]) == 4
