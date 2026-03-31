"""
Module-level docstring for the scoring router.
"""
import time
import uuid
import structlog
from fastapi import APIRouter, Depends
from pathlib import Path

from schemas.score_schemas import ScoreRequest, ScoreResponse
from schemas.flag_schemas import RuleFlag
from models.rule_engine import RuleEngine
from models.feature_extractor import FeatureExtractor
from models.velocity_counter import VelocityCounter

router = APIRouter()
logger = structlog.get_logger()

# Dependency injection
RULES_FILE = Path(__file__).parent.parent / "config" / "rules.yaml"
velocity_counter = VelocityCounter()
feature_extractor = FeatureExtractor(velocity_counter)
rule_engine = RuleEngine(str(RULES_FILE))


def get_rule_engine() -> RuleEngine:
    """Dependency for RuleEngine."""
    return rule_engine


def get_feature_extractor() -> FeatureExtractor:
    """Dependency for FeatureExtractor."""
    return feature_extractor


def calculate_risk_band(flags: list[RuleFlag]) -> str:
    """
    Calculate risk band based on flags.

    HIGH: Any CRITICAL flag
    MEDIUM: Any WARN flag with no CRITICAL
    LOW: No flags or only INFO flags
    """
    has_critical = any(flag.severity == "CRITICAL" for flag in flags)
    has_warn = any(flag.severity == "WARN" for flag in flags)

    if has_critical:
        return "HIGH"
    elif has_warn:
        return "MEDIUM"
    else:
        return "LOW"


def calculate_confidence(flags: list[RuleFlag]) -> float:
    """
    Calculate confidence based on flags.

    1.0: Any CRITICAL flag
    0.7: Any WARN flag (no CRITICAL)
    0.5: No flags
    """
    has_critical = any(flag.severity == "CRITICAL" for flag in flags)
    has_warn = any(flag.severity == "WARN" for flag in flags)

    if has_critical:
        return 1.0
    elif has_warn:
        return 0.7
    else:
        return 0.5


def calculate_action(risk_band: str) -> str:
    """Calculate recommended action based on risk band."""
    if risk_band == "HIGH":
        return "REJECT"
    elif risk_band == "MEDIUM":
        return "REVIEW"
    else:
        return "APPROVE"


@router.post("/score", response_model=ScoreResponse)
async def get_score(
    request: ScoreRequest,
    extractor: FeatureExtractor = Depends(get_feature_extractor),
    engine: RuleEngine = Depends(get_rule_engine)
):
    """Computes AML risk score using rule-based engine."""
    start_time = time.time()

    # Extract features from the request
    features = extractor.extract(request)

    # Evaluate rules
    flags = engine.evaluate(features)

    # Calculate risk metrics
    risk_band = calculate_risk_band(flags)
    confidence = calculate_confidence(flags)
    action = calculate_action(risk_band)

    # Calculate risk_score based on flags (0.1 for LOW, 0.5 for MEDIUM, 0.9 for HIGH)
    if risk_band == "HIGH":
        risk_score = 0.9
    elif risk_band == "MEDIUM":
        risk_score = 0.5
    else:
        risk_score = 0.1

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
