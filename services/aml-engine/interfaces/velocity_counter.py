"""Interface for velocity tracking."""
from abc import ABC, abstractmethod


class IVelocityCounter(ABC):
    """Interface for transaction velocity tracking."""

    @abstractmethod
    def record_transaction(self, sender_id: str) -> None:
        """Record a transaction."""
        pass

    @abstractmethod
    def get_count(self, sender_id: str, window_seconds: int) -> int:
        """Get transaction count for window."""
        pass
