from sqlalchemy.exc import IntegrityError

from app.core.exceptions import InvalidMovieDataError, MovieNotFoundError
from app.repositories.movie_repository import MovieRepository
from app.repositories.review_repository import ReviewRepository
from app.schemas.grading import GradingSummary
from app.services.ai_evaluation_service import AIEvaluationService
from app.services.retry_service import RetryService
from app.services.review_feedback_evaluator import ReviewFeedbackEvaluator


class ReviewNotFoundError(Exception):
    """Terjadi ketika data ulasan film tidak ditemukan."""


class ReviewService:
    def __init__(
        self,
        review_repository: ReviewRepository,
        movie_repository: MovieRepository,
        ai_service: AIEvaluationService,
        retry_service: RetryService
    ):
        self.review_repository = review_repository
        self.movie_repository = movie_repository
        self.ai_service = ai_service
        self.retry_service = retry_service

    @staticmethod
    def _fallback_summary(comment: str, rating: int, reference: str) -> GradingSummary:
        # Evaluator lokal tetap menilai rating meskipun jalur evaluator utama gagal.
        summary = ReviewFeedbackEvaluator().evaluate(
            answer=comment,
            reference=reference,
            rating=rating
        )
        return summary.model_copy(update={
            "notes": "Evaluasi cadangan lokal aktif. " + summary.notes
        })

    def create_review(
        self,
        user_id: int,
        movie_id: int,
        rating: int,
        comment: str
    ):
        movie = self.movie_repository.get_by_id(movie_id)
        if movie is None:
            raise MovieNotFoundError("Film tidak ditemukan")

        existing = self.review_repository.get_by_user_and_movie(user_id, movie_id)
        if existing is not None:
            raise InvalidMovieDataError(
                "Anda sudah memberikan ulasan untuk film ini"
            )

        reference = f"{movie.title} {movie.genre} cerita akting visual audio"
        evaluation = self.retry_service.execute(
            operation=lambda: self.ai_service.evaluate_answer(
                answer=comment,
                reference=reference,
                rating=rating
            ),
            service_name="movie_review_ai_evaluator",
            fallback=lambda: self._fallback_summary(comment, rating, reference)
        )
        summary: GradingSummary = evaluation["result"]

        try:
            return self.review_repository.create({
                "user_id": user_id,
                "movie_id": movie_id,
                "rating": rating,
                "comment": comment,
                "ai_grade": summary.grade,
                "ai_score": summary.similarity_score,
                "ai_notes": summary.notes,
                "fallback_used": bool(evaluation["fallback_used"]),
            })
        except IntegrityError as error:
            self.review_repository.db.rollback()
            raise InvalidMovieDataError(
                "Anda sudah memberikan ulasan untuk film ini"
            ) from error

    def get_reviews(self, movie_id: int | None = None):
        if movie_id is not None and self.movie_repository.get_by_id(movie_id) is None:
            raise MovieNotFoundError("Film tidak ditemukan")
        return self.review_repository.get_all(movie_id=movie_id)

    def get_review(self, review_id: int):
        review = self.review_repository.get_by_id(review_id)
        if review is None:
            raise ReviewNotFoundError("Ulasan tidak ditemukan")
        return review

    def delete_review(self, review_id: int):
        review = self.get_review(review_id)
        self.review_repository.delete(review)
        return True
