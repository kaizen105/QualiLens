import os
import pytest

from app.graph.graph import complaint_graph


def _live_groq_enabled() -> bool:
    key = (os.getenv("GROQ_API_KEY") or "").strip()
    if os.getenv("RUN_LIVE_GROQ_SMOKE") != "1":
        return False
    return bool(key) and key != "your_groq_api_key_here"


@pytest.mark.skipif(
    not _live_groq_enabled(),
    reason="Optional live Groq smoke test requires RUN_LIVE_GROQ_SMOKE=1 and a configured GROQ_API_KEY.",
)
def test_live_groq_extraction_and_grounding_smoke():
    sample_text = (
        "From Metro Pharmacy on 2026-09-10: Received 24 bottles of Amoxicillin Capsules 500mg, "
        "batch LOT-9988, manufactured 2026-01, expiring 2028-01. "
        "Several capsules showed dark discoloration and unusual odor."
    )
    result = complaint_graph.invoke({"raw_input": sample_text})

    assert result.get("error") is None
    assert result.get("product_name")
    assert result.get("complaint_description")
    assert result.get("risk_severity") in ("Minor", "Major", "Critical")
    assert result.get("qa_assessment") is not None
    assert isinstance(result.get("field_evidence"), dict)
