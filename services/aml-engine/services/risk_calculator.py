"""Risk calculation service implementing business logic."""
from typing import List
from schemas.flag_schemas import RuleFlag


class RiskCalculator:
    """Service for calculating risk metrics based on flags."""

    def calculate_risk_band(self, flags: List[RuleFlag]) -> str:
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

    def calculate_confidence(self, flags: List[RuleFlag]) -> float:
        """
        Calculate confidence score.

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

    def calculate_action(self, risk_band: str) -> str:
        """Calculate recommended action based on risk band."""
        if risk_band == "HIGH":
            return "REJECT"
        elif risk_band == "MEDIUM":
            return "REVIEW"
        else:
            return "APPROVE"

    def calculate_risk_score(self, risk_band: str) -> float:
        """Calculate numeric risk score from risk band."""
        if risk_band == "HIGH":
            return 0.9
        elif risk_band == "MEDIUM":
            return 0.5
        else:
            return 0.1
