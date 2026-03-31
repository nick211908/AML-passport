"""Interface for feature extraction."""
from abc import ABC, abstractmethod
from schemas.score_schemas import ScoreRequest


class IFeatureExtractor(ABC):
    """Interface for feature extraction from requests."""

    @abstractmethod
    def extract(self, request: ScoreRequest) -> dict:
        """Extract features without side effects."""
        pass
