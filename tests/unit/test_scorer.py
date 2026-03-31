"""
Unit tests for the dummy AML scorer.
"""
import pytest
from aml_engine.models import scorer
from aml_engine.schemas.score_schemas import ScoreRequest

def test_dummy_score_value():
    """Test that dummy_score returns 0.05."""
    request = ScoreRequest(
        sender_id="A1",
        receiver_id="B1",
        amount=500.0,
        currency="USD",
        destination="US"
    )
    risk_score, risk_band, action = scorer.dummy_score(request)
    
    assert risk_score == 0.05
    assert risk_band == "LOW"
    assert action == "APPROVE"

def test_risk_band_logic():
    """Test that risk_band is LOW for score=0.05 (implicit in dummy_score)."""
    # In Sprint 0, the logic is hardcoded, so we just verify the return values
    request = ScoreRequest(
        sender_id="test",
        receiver_id="test",
        amount=1.0,
        currency="INR",
        destination="IN"
    )
    _, risk_band, _ = scorer.dummy_score(request)
    assert risk_band == "LOW"
