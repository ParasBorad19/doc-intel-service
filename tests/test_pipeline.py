import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


# =========================
# Helper: Base Payload
# =========================

def get_base_payload():
    return {
        "envelope_id": "env_test_1",
        "schema_version": "envelope-v1",
        "tenant": {"id": "t1", "name": "Test"},
        "document": {"type": "shipping_manifest", "filename": "file.pdf", "page_count": 1},
        "extraction": {
            "shipment_id": {"value": "SHP-123", "confidence": 0.95},
            "ship_date": {"value": "2026-03-20", "confidence": 0.9},
            "recipient_name": {"value": "ABC Corp", "confidence": 0.95},
            "commodity_code": {"value": "8471", "confidence": 0.95},
            "commodity_desc": {"value": "laptop", "confidence": 0.95}
        },
        "processing_instructions": {
            "workflow": "test",
            "confidence_threshold": 0.8,
            "hitl_on_failure": True
        },
        "validation_results": None,
        "matching_results": None,
        "decision": None,
        "audit": []
    }


# =========================
# 1. Happy Path
# =========================

def test_happy_path_auto_approve():
    payload = get_base_payload()

    res = client.post("/process", json=payload)
    data = res.json()

    assert res.status_code == 200
    assert data["decision"]["route"] == "auto_approve"
    assert data["validation_results"]["status"] == "success"


# =========================
# 2. Low Confidence → hitl_review
# =========================

def test_low_confidence_recipient():
    payload = get_base_payload()
    payload["extraction"]["recipient_name"]["confidence"] = 0.5

    res = client.post("/process", json=payload)
    data = res.json()

    assert res.status_code == 200
    assert data["decision"]["route"] == "hitl_review"
    assert len(data["validation_results"]["failed_fields"]) > 0


# =========================
# 3. Low commodity_code → triggers matching
# =========================

def test_matching_trigger(monkeypatch):
    payload = get_base_payload()
    payload["extraction"]["commodity_code"]["confidence"] = 0.5

    async def mock_match(*args, **kwargs):
        return {
            "matched_code": "8471",
            "match_confidence": 0.85,
            "rationale": "Mock match",
            "fallback_used": True,
            "source": "llm_match"
        }

    from app.services import matching
    monkeypatch.setattr(matching, "call_llama", mock_match)

    res = client.post("/process", json=payload)
    data = res.json()

    assert res.status_code == 200
    assert data["matching_results"] is not None
    assert data["matching_results"]["source"] == "llm_match"


# =========================
# 4. Invalid Envelope → 422
# =========================

def test_invalid_schema():
    payload = get_base_payload()
    del payload["extraction"]["shipment_id"]

    res = client.post("/process", json=payload)

    assert res.status_code == 422
    assert "errors" in res.json()["detail"]


# =========================
# 5. LLM Failure → graceful fallback
# =========================

def test_llm_failure(monkeypatch):
    payload = get_base_payload()
    payload["extraction"]["commodity_code"]["confidence"] = 0.5

    async def mock_fail(*args, **kwargs):
        raise Exception("LLM down")

    from app.services import matching
    monkeypatch.setattr(matching, "call_llama", mock_fail)

    res = client.post("/process", json=payload)
    data = res.json()

    assert res.status_code == 200
    assert data["matching_results"]["source"] == "no_match"
    assert data["decision"]["route"] == "hitl_review"