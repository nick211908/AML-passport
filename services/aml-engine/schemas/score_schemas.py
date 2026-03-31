"""
Module-level docstring for score schemas.
"""
from uuid import UUID
from typing import Literal
from pydantic import BaseModel, Field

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
