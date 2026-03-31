"""
Dependency injection container for AML engine services.
Follows Dependency Inversion Principle.
"""
from pathlib import Path
from services.rule_loader import RuleLoader
from services.risk_calculator import RiskCalculator
from models.rule_engine import RuleEngine
from models.feature_extractor import FeatureExtractor
from models.velocity_counter import VelocityCounter
from interfaces.rule_engine import IRuleEngine
from interfaces.feature_extractor import IFeatureExtractor
from interfaces.velocity_counter import IVelocityCounter


class Container:
    """Dependency injection container."""

    def __init__(self, rules_file_path: str = None):
        """Initialize container with configuration."""
        self._rules_file_path = rules_file_path or str(
            Path(__file__).parent / "config" / "rules.yaml"
        )

        # Initialize shared state
        self._velocity_counter: IVelocityCounter = None
        self._rule_loader = None
        self._rule_engine: IRuleEngine = None
        self._feature_extractor: IFeatureExtractor = None
        self._risk_calculator = None

    def get_velocity_counter(self) -> IVelocityCounter:
        """Get velocity counter instance (singleton)."""
        if not self._velocity_counter:
            self._velocity_counter = VelocityCounter()
        return self._velocity_counter

    def get_rule_loader(self) -> RuleLoader:
        """Get rule loader instance."""
        if not self._rule_loader:
            self._rule_loader = RuleLoader(self._rules_file_path)
        return self._rule_loader

    def get_rule_engine(self) -> IRuleEngine:
        """Get rule engine instance."""
        if not self._rule_engine:
            self._rule_engine = RuleEngine(self.get_rule_loader())
        return self._rule_engine

    def get_feature_extractor(self) -> IFeatureExtractor:
        """Get feature extractor instance."""
        if not self._feature_extractor:
            self._feature_extractor = FeatureExtractor(
                self.get_velocity_counter()
            )
        return self._feature_extractor

    def get_risk_calculator(self) -> RiskCalculator:
        """Get risk calculator instance."""
        if not self._risk_calculator:
            self._risk_calculator = RiskCalculator()
        return self._risk_calculator

    def override_velocity_counter(self, counter: IVelocityCounter) -> None:
        """Override velocity counter for testing."""
        self._velocity_counter = counter
        # Reset dependent services
        self._feature_extractor = None

    def override_rule_engine(self, engine: IRuleEngine) -> None:
        """Override rule engine for testing."""
        self._rule_engine = engine
