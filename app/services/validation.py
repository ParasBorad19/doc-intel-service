
from datetime import datetime, timedelta
from fastapi import HTTPException
from app.models.envelope import Envelope, AuditEntry, Decision

# =========================
# Audit Helper
# =========================

def add_audit(envelope, result, details):
    envelope.audit.append(AuditEntry(
        timestamp=datetime.utcnow().isoformat(),
        service="validation_service",
        action="validate",
        envelope_id=envelope.envelope_id,
        result=result,
        details=details
    ))


# =========================
# Validation Logic
# =========================

def validate_envelope(envelope: Envelope) -> Envelope:
    failed = []
    threshold = envelope.processing_instructions.confidence_threshold
    ext = envelope.extraction

    # -------------------------
    # Confidence Checks
    # -------------------------

    fields_to_check = [
        "shipment_id",
        "recipient_name",
    ]

    # Commodity logic (important)
    if ext.commodity_code and ext.commodity_code.value:
        fields_to_check.append("commodity_code")
    elif ext.commodity_desc and ext.commodity_desc.value:
        fields_to_check.append("commodity_desc")

    for name in fields_to_check:
        field = getattr(ext, name)

        if field and field.confidence is not None:
            if field.confidence < threshold:
                failed.append({
                    "field": name,
                    "reason": "low_confidence",
                    "confidence": field.confidence,
                    "threshold": threshold
                })

    # -------------------------
    # Date Validation
    # -------------------------

    if ext.ship_date and ext.ship_date.value:
        try:
            date_val = datetime.fromisoformat(ext.ship_date.value)

            if date_val > datetime.utcnow():
                failed.append({
                    "field": "ship_date",
                    "reason": "future_date"
                })

            elif date_val < datetime.utcnow() - timedelta(days=365):
                failed.append({
                    "field": "ship_date",
                    "reason": "older_than_365_days"
                })

        except Exception:
            # Should not happen if Pydantic already validates,
            # but kept for safety (never crash rule)
            failed.append({
                "field": "ship_date",
                "reason": "invalid_format"
            })

    # -------------------------
    # Decision Routing
    # -------------------------

    if not failed:
        route = "auto_approve"
        result_status = "success"
    else:
        if envelope.processing_instructions.hitl_on_failure:
            route = "hitl_review"
        else:
            route = "rejected"
        result_status = "failure"

    # -------------------------
    # Enrichment
    # -------------------------

    envelope.validation_results = {
        "status": result_status,
        "failed_fields": failed
    }

    if envelope.decision is None:
        envelope.decision = Decision()
    envelope.decision.route = route

    # -------------------------
    # Audit Entry
    # -------------------------

    add_audit(
        envelope,
        result_status,
        {
            "failed_fields": failed,
            "route": route
        }
    )

    return envelope
