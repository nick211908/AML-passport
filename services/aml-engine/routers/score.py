"""
Module-level docstring for the scoring router.
"""
import time
import uuid
import structlog
from fastapi import APIRouter
from models import scorer
from schemas.score_schemas import ScoreRequest, ScoreResponse

router = APIRouter()
logger = structlog.get_logger()

@router.post("/score", response_model=ScoreResponse)
async def get_score(request: ScoreRequest):
    """Computes a dummy AML risk score."""
    start_time = time.time()
    
    risk_score, risk_band, action = scorer.dummy_score(request)
    
    processing_ms = int((time.time() - start_time) * 1000)
    
    response = ScoreResponse(
        request_id=uuid.uuid4(),
        risk_score=risk_score,
        risk_band=risk_band,
        recommended_action=action,
        processing_ms=processing_ms
    )
    
    logger.info("aml_score_computed", 
                sender_id=request.sender_id, 
                risk_score=risk_score, 
                processing_ms=processing_ms)
    
    return response

@router.get("/health")
async def health_check():
    """Service health check."""
    return {"status": "ok", "version": "0.1.0"}
