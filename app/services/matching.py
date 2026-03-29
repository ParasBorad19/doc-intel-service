import os
import json
import httpx
from datetime import datetime
from app.models.envelope import Envelope, MatchResult, AuditEntry, Decision
import re
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")


# =========================
# Expanded Catalog (8+ items)
# =========================

catalog = [
    {"hs_code": "8471.30.0100", "description": "laptop under 10kg", "category": "electronics", "restricted": False, "typical_weight_kg": 2.5},
    {"hs_code": "8517.12.0000", "description": "mobile phone", "category": "electronics", "restricted": False, "typical_weight_kg": 0.3},
    {"hs_code": "8528.72.0000", "description": "television", "category": "electronics", "restricted": False, "typical_weight_kg": 8},
    {"hs_code": "8504.40.0000", "description": "power adapter", "category": "electronics", "restricted": False, "typical_weight_kg": 0.5},
    {"hs_code": "8473.30.5100", "description": "computer parts", "category": "electronics", "restricted": False, "typical_weight_kg": 1.2},
    {"hs_code": "4202.92.0000", "description": "backpack", "category": "accessories", "restricted": False, "typical_weight_kg": 0.7},
    {"hs_code": "6403.99.0000", "description": "Cricket Kits", "category": "sports", "restricted": False, "typical_weight_kg": 1.0},
    {"hs_code": "9503.00.0000", "description": "toys", "category": "consumer_goods", "restricted": False, "typical_weight_kg": 0.4},
]


# =========================
# Audit
# =========================

def add_audit(envelope, result, details):
    envelope.audit.append(AuditEntry(
        timestamp=datetime.utcnow().isoformat(),
        service="matching_service",
        action="match",
        envelope_id=envelope.envelope_id,
        result=result,
        details=details
    ))


def safe_parse_llm_json(content: str):
    try:
        # 1. Remove markdown code blocks
        content = re.sub(r"```json|```", "", content).strip()

        # 2. Extract JSON object using regex
        match = re.search(r"\{.*\}", content, re.DOTALL)
        if not match:
            raise ValueError("No JSON object found")

        json_str = match.group(0)

        # 3. Parse JSON
        return json.loads(json_str)

    except Exception as e:
        raise ValueError(f"Failed to parse LLM output: {str(e)}")


# =========================
# LLM Call (SAFE)
# =========================

async def call_llama(desc: str):
    url = "https://api.groq.com/openai/v1/chat/completions"

    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }

    prompt = f"""
    You are an HS code classifier.

    Return STRICT JSON ONLY:
    {{
    "matched_code": "...",
    "match_confidence": 0.0-1.0,
    "rationale": "..."
    }}

    Description: {desc}
    Catalog: {catalog}
    """

    payload = {
        "model": "openai/gpt-oss-20b",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0
    }

    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()

        data = resp.json()
        content = data["choices"][0]["message"]["content"]

        # Safe parse
        try:
            return safe_parse_llm_json(content)
        except Exception:
            raise ValueError("Invalid LLM JSON output")


# =========================
# Matching Logic
# =========================

async def match_envelope(envelope: Envelope) -> Envelope:

    # Ensure decision exists
    if envelope.decision is None:
        envelope.decision = Decision()

    threshold = envelope.processing_instructions.confidence_threshold
    ext = envelope.extraction

    code_conf = ext.commodity_code.confidence if ext.commodity_code else 1

    try:
        # Only trigger when needed
        if code_conf >= threshold:
            return envelope

        if not ext.commodity_desc or not ext.commodity_desc.value:
            raise ValueError("Missing commodity_desc")

        desc = ext.commodity_desc.value.lower()

        # -------------------------
        # 1. Catalog Exact Match (FAST PATH)
        # -------------------------
        for item in catalog:
            if item["description"] in desc:
                match = MatchResult(
                    matched_code=item["hs_code"],
                    match_confidence=0.95,
                    rationale="Exact catalog keyword match",
                    fallback_used=False,
                    source="catalog_exact"
                )

                envelope.matching_results = match
                add_audit(envelope, "success", {"source": "catalog_exact"})
                return envelope

        # -------------------------
        # 2. LLM Matching
        # -------------------------
        llm_resp = await call_llama(desc)
        match = MatchResult(
            matched_code=llm_resp.get("matched_code"),
            match_confidence=float(llm_resp.get("match_confidence", 0)),
            rationale=llm_resp.get("rationale", ""),
            fallback_used=True,
            source="llm_match"
        )

        envelope.matching_results = match

        # Decision override rule
        if match.match_confidence < 0.70:
            envelope.decision.route = "hitl_review"

        add_audit(envelope, "success", {
            "source": "llm_match",
            "confidence": match.match_confidence
        })

    except Exception as e:
        # -------------------------
        # 3. Graceful Degradation
        # -------------------------
        envelope.matching_results = MatchResult(
            matched_code=None,
            match_confidence=0.0,
            rationale="LLM failure or no match",
            fallback_used=False,
            source="no_match"
        )

        envelope.decision.route = "hitl_review"

        add_audit(envelope, "failure", {
            "error": str(e),
            "source": "no_match"
        })

    return envelope
