"""
Module-level docstring for score schemas.
"""
from uuid import UUID
from typing import Literal, List
from pydantic import BaseModel, Field
from schemas.flag_schemas import RuleFlag

class ScoreRequest(BaseModel):
    """Request schema for AML scoring."""
    sender_id: str
    receiver_id: str
    amount: float
    currency: str
    destination: str

class ScoreResponse(BaseModel):
    """Response schema for AML scoring."""
    request_id: UUID
    risk_score: float
    risk_band: Literal["LOW", "MEDIUM", "HIGH"]
    recommended_action: Literal["APPROVE", "REVIEW", "REJECT"]
    processing_ms: int
    confidence: float = Field(description="Confidence level based on rule execution (1.0=CRITICAL, 0.7=WARN, 0.5=no flags)", ge=0.0, le=1.0)
    flags: List[RuleFlag] = Field(description="List of AML rule flags triggered during evaluation", default_factory=list)

