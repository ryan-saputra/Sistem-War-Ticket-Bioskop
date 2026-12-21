from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.interfaces.ai_evaluator import IAIEvaluator
from app.main import app
from app.models.movie import Movie
from app.models.user import User
from app.repositories.movie_repository import MovieRepository
from app.repositories.review_repository import ReviewRepository
from app.schemas.grading import GradingSummary
from app.services.ai_evaluation_service import AIEvaluationService
from app.services.retry_service import RetryService
from app.services.review_feedback_evaluator import ReviewFeedbackEvaluator
from app.services.review_service import ReviewService


engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
)
TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


client = TestClient(app)


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    app.dependency_overrides[get_db] = override_get_db


def teardown_function():
    app.dependency_overrides.clear()


def seed_user_and_movie(email="reviewer@example.com", role="user"):
    db = TestingSessionLocal()
    user = User(
        name="Penonton Uji",
        email=email,
        hashed_password=hash_password("Password123"),
        role=role
    )
    movie = Movie(
        title="Petualangan Langit",
        genre="Action",
        duration=120,
        status="active"
    )
    db.add_all([user, movie])
    db.commit()
    db.refresh(user)
    db.refresh(movie)
    token = create_access_token({"sub": str(user.id)})
    user_id, movie_id = user.id, movie.id
    db.close()
    return user_id, movie_id, {"Authorization": f"Bearer {token}"}


def test_review_feedback_evaluator_follows_interface():
    evaluator = ReviewFeedbackEvaluator()
    assert isinstance(evaluator, IAIEvaluator)

    result = evaluator.evaluate(
        answer="Cerita dan alur sangat seru, akting bagus, visual memukau, sangat rekomendasi!",
        reference="Petualangan Langit Action cerita akting visual audio"
    )
    assert isinstance(result, GradingSummary)
    assert result.grade in {"A", "B"}
    assert result.similarity_score >= 0.6


def test_create_list_and_delete_review():
    _, movie_id, headers = seed_user_and_movie()

    unauthorized = client.post("/reviews/", json={
        "movie_id": movie_id,
        "rating": 5,
        "comment": "Cerita seru dan visual sangat bagus."
    })
    assert unauthorized.status_code == 401

    created = client.post("/reviews/", headers=headers, json={
        "movie_id": movie_id,
        "rating": 5,
        "comment": "Alur cerita seru, akting mantap, visual dan audio memukau, wajib ditonton."
    })
    assert created.status_code == 201
    data = created.json()
    assert data["ai_grade"] in {"A", "B", "C", "D"}
    assert 0.0 <= data["ai_score"] <= 1.0
    assert data["fallback_used"] is False
    assert data["movie_title"] == "Petualangan Langit"

    duplicate = client.post("/reviews/", headers=headers, json={
        "movie_id": movie_id,
        "rating": 4,
        "comment": "Ulasan kedua untuk film yang sama."
    })
    assert duplicate.status_code == 409

    listed = client.get(f"/reviews/movie/{movie_id}")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    # User lain tidak boleh menghapus
    db = TestingSessionLocal()
    other = User(
        name="User Lain",
        email="other-review@example.com",
        hashed_password=hash_password("Password123"),
        role="user"
    )
    db.add(other)
    db.commit()
    db.refresh(other)
    other_headers = {"Authorization": f"Bearer {create_access_token({'sub': str(other.id)})}"}
    db.close()

    forbidden = client.delete(f"/reviews/{data['id']}", headers=other_headers)
    assert forbidden.status_code == 403

    deleted = client.delete(f"/reviews/{data['id']}", headers=headers)
    assert deleted.status_code == 200
    assert client.get(f"/reviews/movie/{movie_id}").json() == []


def test_review_validation_and_missing_movie():
    _, movie_id, headers = seed_user_and_movie()

    bad_rating = client.post("/reviews/", headers=headers, json={
        "movie_id": movie_id,
        "rating": 6,
        "comment": "Rating melebihi batas."
    })
    assert bad_rating.status_code == 422

    short_comment = client.post("/reviews/", headers=headers, json={
        "movie_id": movie_id,
        "rating": 4,
        "comment": "ok"
    })
    assert short_comment.status_code == 422

    missing_movie = client.post("/reviews/", headers=headers, json={
        "movie_id": 99999,
        "rating": 4,
        "comment": "Film tidak ada di database."
    })
    assert missing_movie.status_code == 404


def test_review_uses_retry_fallback_when_evaluator_fails():
    class FailingEvaluator(IAIEvaluator):
        def evaluate(self, answer: str, reference: str) -> GradingSummary:
            raise TimeoutError("Layanan AI timeout")

    user_id, movie_id, _ = seed_user_and_movie()
    db = TestingSessionLocal()
    try:
        service = ReviewService(
            review_repository=ReviewRepository(db),
            movie_repository=MovieRepository(db),
            ai_service=AIEvaluationService(FailingEvaluator()),
            retry_service=RetryService(max_retries=1, base_delay=0)
        )
        review = service.create_review(
            user_id=user_id,
            movie_id=movie_id,
            rating=5,
            comment="Film ini sangat seru dan layak direkomendasikan kepada semua penonton."
        )
        assert review.fallback_used is True
        assert review.ai_grade in {"A", "B", "C", "D"}
        assert "cadangan" in review.ai_notes.lower()
    finally:
        db.close()


def test_rating_mismatch_is_flagged_by_evaluator():
    evaluator = ReviewFeedbackEvaluator()
    result = evaluator.evaluate(
        answer="Film ini sangat bagus, alurnya menarik, akting pemerannya luar biasa dan visualnya memukau.",
        reference="Petualangan Langit Action cerita akting visual audio",
        rating=1
    )
    assert "Sentimen komentar: positif" in result.notes
    assert "Konsistensi rating 1/5: perlu dikonfirmasi" in result.notes
    assert "tidak mengubah rating otomatis" in result.notes


def test_matching_negative_rating_is_accepted():
    evaluator = ReviewFeedbackEvaluator()
    result = evaluator.evaluate(
        answer="Alur film membosankan, akting buruk, visual jelek dan ceritanya sangat mengecewakan.",
        reference="Petualangan Langit Action cerita akting visual audio",
        rating=1
    )
    assert "Sentimen komentar: negatif" in result.notes
    assert "Konsistensi rating 1/5: sesuai" in result.notes


def test_neutral_three_star_review_is_not_flagged():
    evaluator = ReviewFeedbackEvaluator()
    result = evaluator.evaluate(
        answer="Film ini memiliki cerita sederhana dengan durasi yang cukup panjang.",
        reference="Petualangan Langit Action cerita akting visual audio",
        rating=3
    )
    assert "Konsistensi rating 3/5: belum dapat dinilai" in result.notes


def test_negative_word_with_negation_is_analyzed_as_positive():
    evaluator = ReviewFeedbackEvaluator()
    result = evaluator.evaluate(
        answer="Film ini tidak buruk, alurnya menarik dan aktingnya bagus.",
        reference="Petualangan Langit Action cerita akting visual audio",
        rating=5
    )
    assert "Sentimen komentar: positif" in result.notes
    assert "Konsistensi rating 5/5: sesuai" in result.notes


def test_review_api_passes_rating_into_ai_evaluation():
    _, movie_id, headers = seed_user_and_movie()
    response = client.post("/reviews/", headers=headers, json={
        "movie_id": movie_id,
        "rating": 1,
        "comment": "Film ini sangat bagus, alurnya menarik, akting pemerannya luar biasa dan visualnya memukau."
    })
    assert response.status_code == 201
    result = response.json()
    assert "Sentimen komentar: positif" in result["ai_notes"]
    assert "Konsistensi rating 1/5: perlu dikonfirmasi" in result["ai_notes"]
