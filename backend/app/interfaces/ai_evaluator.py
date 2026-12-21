from abc import ABC, abstractmethod

from app.schemas.grading import GradingSummary


class IAIEvaluator(ABC):

    @abstractmethod
    def evaluate(
        self,
        answer: str,
        reference: str,
        rating: int | None = None
    ) -> GradingSummary:
        """Mengevaluasi kualitas ulasan dan, bila tersedia, konsistensi rating."""
        raise NotImplementedError
