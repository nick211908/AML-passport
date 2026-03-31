"""
Scoring router using dependency injection and SOLID principles.
"""
import time
import uuid
import structlog
from fastapi import APIRouter, Depends

from schemas.score_schemas import ScoreRequest, ScoreResponse
from schemas.flag_schemas import RuleFlag
from dependency_container import Container
from services.risk_calculator import RiskCalculator
from interfaces.rule_engine import IRuleEngine
from interfaces.feature_extractor import IFeatureExtractor
from interfaces.velocity_counter import IVelocityCounter
from models.feature_extractor import record_velocity_transaction

router = APIRouter()
logger = structlog.get_logger()


def get_container() -> Container:
    """Get dependency container."""
    return Container()


def get_rule_engine(container: Container = Depends(get_container)) -> IRuleEngine:
    """Dependency for RuleEngine interface."""
    return container.get_rule_engine()


def get_feature_extractor(container: Container = Depends(get_container)) -> IFeatureExtractor:
    """Dependency for FeatureExtractor interface."""
    return container.get_feature_extractor()


def get_velocity_counter(container: Container = Depends(get_container)) -> IVelocityCounter:
    """Dependency for VelocityCounter interface."""
    return container.get_velocity_counter()


def get_risk_calculator(container: Container = Depends(get_container)) -> RiskCalculator:
    """Dependency for RiskCalculator."""
    return container.get_risk_calculator()


@router.post("/score", response_model=ScoreResponse)
async def get_score(
    request: ScoreRequest,
    extractor: IFeatureExtractor = Depends(get_feature_extractor),
    engine: IRuleEngine = Depends(get_rule_engine),
    velocity: IVelocityCounter = Depends(get_velocity_counter),
    calculator: RiskCalculator = Depends(get_risk_calculator)
):
    """Computes AML risk score using rule-based engine."""
    start_time = time.time()

    # Record transaction BEFORE extraction (separated responsibility)
    record_velocity_transaction(velocity, request.sender_id)

    # Extract features from the request
    features = extractor.extract(request)

    # Evaluate rules
    flags = engine.evaluate(features)

    # Calculate risk metrics using RiskCalculator service
    risk_band = calculator.calculate_risk_band(flags)
    confidence = calculator.calculate_confidence(flags)
    action = calculator.calculate_action(risk_band)
    risk_score = calculator.calculate_risk_score(risk_band)

    processing_ms = int((time.time() - start_time) * 1000)

    response = ScoreResponse(
        request_id=uuid.uuid4(),
        risk_score=risk_score,
        risk_band=risk_band,
        recommended_action=action,
        processing_ms=processing_ms,
        confidence=confidence,
        flags=flags
    )

    logger.info("aml_score_computed",
                sender_id=request.sender_id,
                risk_band=risk_band,
                num_flags=len(flags),
                processing_ms=processing_ms)

    return response


@router.get("/health")
async def health_check():
    """Service health check."""
    return {"status": "ok", "version": "0.2.0"}
