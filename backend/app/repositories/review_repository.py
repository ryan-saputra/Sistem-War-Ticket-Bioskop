from sqlalchemy.orm import Session, joinedload

from app.models.movie_review import MovieReview


class ReviewRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, review_data: dict) -> MovieReview:
        review = MovieReview(**review_data)
        self.db.add(review)
        self.db.commit()
        self.db.refresh(review)
        return (
            self.db.query(MovieReview)
            .options(joinedload(MovieReview.user), joinedload(MovieReview.movie))
            .filter(MovieReview.id == review.id)
            .one()
        )

    def get_all(self, movie_id: int | None = None) -> list[MovieReview]:
        query = self.db.query(MovieReview).options(
            joinedload(MovieReview.user),
            joinedload(MovieReview.movie)
        )
        if movie_id is not None:
            query = query.filter(MovieReview.movie_id == movie_id)
        return query.order_by(MovieReview.created_at.desc(), MovieReview.id.desc()).all()

    def get_by_id(self, review_id: int) -> MovieReview | None:
        return (
            self.db.query(MovieReview)
            .options(joinedload(MovieReview.user), joinedload(MovieReview.movie))
            .filter(MovieReview.id == review_id)
            .first()
        )

    def get_by_user_and_movie(self, user_id: int, movie_id: int) -> MovieReview | None:
        return (
            self.db.query(MovieReview)
            .filter(
                MovieReview.user_id == user_id,
                MovieReview.movie_id == movie_id
            )
            .first()
        )

    def delete(self, review: MovieReview) -> None:
        self.db.delete(review)
        self.db.commit()
