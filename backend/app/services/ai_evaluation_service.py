
from app.interfaces.ai_evaluator import IAIEvaluator
from app.schemas.grading import GradingSummary


class AIEvaluationService:

    def __init__(self, evaluator: IAIEvaluator):
        self.evaluator = evaluator

    def evaluate_answer(
        self,
        answer: str,
        reference: str,
        rating: int | None = None
    ) -> GradingSummary:
        evaluation_data = {
            "answer": answer,
            "reference": reference
        }
        if rating is not None:
            evaluation_data["rating"] = rating
        return self.evaluator.evaluate(**evaluation_data)
