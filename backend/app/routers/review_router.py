from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.core.database import get_db
from app.core.exceptions import InvalidMovieDataError, MovieNotFoundError
from app.models.user import User
from app.repositories.movie_repository import MovieRepository
from app.repositories.review_repository import ReviewRepository
from app.schemas.review import MovieReviewCreate, MovieReviewResponse
from app.services.ai_evaluation_service import AIEvaluationService
from app.services.retry_service import RetryService
from app.services.review_feedback_evaluator import ReviewFeedbackEvaluator
from app.services.review_service import ReviewNotFoundError, ReviewService


router = APIRouter(prefix="/reviews", tags=["Movie Reviews"])


def get_review_service(db: Session = Depends(get_db)) -> ReviewService:
    return ReviewService(
        review_repository=ReviewRepository(db),
        movie_repository=MovieRepository(db),
        ai_service=AIEvaluationService(ReviewFeedbackEvaluator()),
        retry_service=RetryService(max_retries=2, base_delay=0.1)
    )


def serialize_review(review) -> MovieReviewResponse:
    return MovieReviewResponse(
        id=review.id,
        user_id=review.user_id,
        user_name=review.user.name if review.user else "Pengguna",
        movie_id=review.movie_id,
        movie_title=review.movie.title if review.movie else f"Film #{review.movie_id}",
        rating=review.rating,
        comment=review.comment,
        ai_grade=review.ai_grade,
        ai_score=review.ai_score,
        ai_notes=review.ai_notes,
        fallback_used=review.fallback_used,
        created_at=review.created_at
    )


@router.post(
    "/",
    response_model=MovieReviewResponse,
    status_code=status.HTTP_201_CREATED
)
def create_review(
    review_data: MovieReviewCreate,
    service: ReviewService = Depends(get_review_service),
    current_user: User = Depends(get_current_user)
):
    try:
        review = service.create_review(
            user_id=current_user.id,
            movie_id=review_data.movie_id,
            rating=review_data.rating,
            comment=review_data.comment
        )
        return serialize_review(review)
    except MovieNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except InvalidMovieDataError as error:
        raise HTTPException(status_code=409, detail=str(error))


@router.get("/", response_model=list[MovieReviewResponse])
def get_reviews(
    movie_id: int | None = Query(default=None, gt=0),
    service: ReviewService = Depends(get_review_service)
):
    try:
        return [serialize_review(item) for item in service.get_reviews(movie_id=movie_id)]
    except MovieNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.get("/movie/{movie_id}", response_model=list[MovieReviewResponse])
def get_reviews_by_movie(
    movie_id: int,
    service: ReviewService = Depends(get_review_service)
):
    try:
        return [serialize_review(item) for item in service.get_reviews(movie_id=movie_id)]
    except MovieNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.delete("/{review_id}")
def delete_review(
    review_id: int,
    service: ReviewService = Depends(get_review_service),
    current_user: User = Depends(get_current_user)
):
    try:
        review = service.get_review(review_id)
        if current_user.role != "admin" and review.user_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="Tidak boleh menghapus ulasan pengguna lain"
            )
        service.delete_review(review_id)
        return {"message": "Ulasan berhasil dihapus"}
    except ReviewNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
