"""Interface for rule engine."""
from abc import ABC, abstractmethod
from typing import List, Dict, Any
from schemas.flag_schemas import RuleFlag


class IRuleEngine(ABC):
    """Interface for rule-based evaluation engine."""

    @abstractmethod
    def evaluate(self, features: Dict[str, Any]) -> List[RuleFlag]:
        """Evaluate features and return triggered flags."""
        pass

    @abstractmethod
    def reload_rules(self) -> None:
        """Reload rules from source."""
        pass
