from fastapi import APIRouter, HTTPException
from app.models.envelope import Envelope, Decision
from app.services.validation import validate_envelope
from app.services.matching import match_envelope

router = APIRouter()


# =========================
# Common Error Handler
# =========================

def handle_exception(e: Exception, field: str = "unknown"):
    raise HTTPException(
        status_code=422,
        detail={
            "errors": [
                {
                    "field": field,
                    "reason": str(e)
                }
            ]
        }
    )


# =========================
# Validate
# =========================

@router.post("/validate")
async def validate(envelope: Envelope):
    try:
        return validate_envelope(envelope)

    except HTTPException:
        raise

    except Exception as e:
        handle_exception(e, "validate")


# =========================
# Match
# =========================

@router.post("/match")
async def match(envelope: Envelope):
    try:
        return await match_envelope(envelope)

    except HTTPException:
        raise

    except Exception as e:
        handle_exception(e, "match")


# =========================
# Process (Pipeline)
# =========================

@router.post("/process")
async def process(envelope: Envelope):
    try:
        # Step 1: Validate
        envelope = validate_envelope(envelope)

        # Step 2: Conditional Match
        threshold = envelope.processing_instructions.confidence_threshold
        ext = envelope.extraction

        code_conf = ext.commodity_code.confidence if ext.commodity_code else 1

        if code_conf < threshold:
            envelope = await match_envelope(envelope)

        return envelope

    except HTTPException:
        raise

    except Exception as e:
        handle_exception(e, "process")


# =========================
# Health
# =========================

@router.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "doc-intel",
        "version": "1.0"
    }