from pydantic import BaseModel, Field, model_validator
from typing import Optional, List, Literal, Dict, Any
from datetime import datetime


# =========================
# Core Field Model
# =========================

class FieldData(BaseModel):
    value: Optional[str] = None
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)


# =========================
# Supporting Models
# =========================

class Tenant(BaseModel):
    id: str
    name: str


class Document(BaseModel):
    type: str
    filename: str
    page_count: int = Field(ge=1)


class ProcessingInstructions(BaseModel):
    workflow: str
    confidence_threshold: float = Field(ge=0.0, le=1.0)
    hitl_on_failure: bool


# =========================
# Extraction Model
# =========================

class Extraction(BaseModel):
    shipment_id: Optional[FieldData] = None
    ship_date: Optional[FieldData] = None
    recipient_name: Optional[FieldData] = None
    commodity_code: Optional[FieldData] = None
    commodity_desc: Optional[FieldData] = None

    @model_validator(mode="after")
    def validate_required_fields(self):
        errors = []

        # Required fields
        if not self.shipment_id or not self.shipment_id.value:
            errors.append({"field": "shipment_id", "reason": "missing"})

        if not self.recipient_name or not self.recipient_name.value:
            errors.append({"field": "recipient_name", "reason": "missing"})

        # At least one commodity field
        if not (
            (self.commodity_code and self.commodity_code.value) or
            (self.commodity_desc and self.commodity_desc.value)
        ):
            errors.append({"field": "commodity", "reason": "commodity_code or commodity_desc required"})

        # Validate date format only (business rule handled in service)
        if self.ship_date and self.ship_date.value:
            try:
                datetime.fromisoformat(self.ship_date.value)
            except Exception:
                errors.append({"field": "ship_date", "reason": "invalid_iso_format"})

        if errors:
            raise ValueError(errors)

        return self


# =========================
# Matching Result
# =========================

class MatchResult(BaseModel):
    matched_code: Optional[str]
    match_confidence: float = Field(ge=0.0, le=1.0)
    rationale: str
    fallback_used: bool
    source: Literal["catalog_exact", "llm_match", "no_match"]


# =========================
# Decision Model
# =========================

class Decision(BaseModel):
    route: Optional[Literal["auto_approve", "hitl_review", "rejected"]] = None


# =========================
# Audit Model
# =========================

class AuditEntry(BaseModel):
    timestamp: str
    service: str
    action: str
    envelope_id: str
    result: str
    details: Dict[str, Any]


# =========================
# Envelope Model (FINAL)
# =========================

class Envelope(BaseModel):
    envelope_id: str
    schema_version: str

    tenant: Tenant
    document: Document

    extraction: Extraction
    processing_instructions: ProcessingInstructions

    validation_results: Optional[Dict[str, Any]] = None
    matching_results: Optional[MatchResult] = None
    decision: Optional[Decision] = Decision()
    audit: List[AuditEntry] = Field(default_factory=list)