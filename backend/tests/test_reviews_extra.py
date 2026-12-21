from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.models.movie import Movie
from app.models.user import User
from app.main import app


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


def seed_movie(title="Petualangan Langit"):
    db = TestingSessionLocal()
    movie = Movie(
        title=title,
        genre="Action",
        duration=120,
        status="active"
    )
    db.add(movie)
    db.commit()
    db.refresh(movie)
    movie_id = movie.id
    db.close()
    return movie_id


def seed_user(email="reviewer@example.com", role="user"):
    db = TestingSessionLocal()
    user = User(
        name="Penonton Uji",
        email=email,
        hashed_password=hash_password("Password123"),
        role=role
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    headers = {
        "Authorization": f"Bearer {create_access_token({'sub': str(user.id)})}"
    }
    user_id, db_user_id = user.id, None
    db.close()
    return user_id, headers


def test_reviews_listing_is_public_and_never_500():
    movie_id = seed_movie()
    user_id, headers = seed_user()

    created = client.post(
        "/reviews/",
        headers=headers,
        json={
            "movie_id": movie_id,
            "rating": 5,
            "comment": "Alur cerita seru, akting mantap, visual dan audio memukau, wajib ditonton."
        }
    )
    assert created.status_code == 201
    review_id = created.json()["id"]

    response = client.get("/reviews/")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == review_id

    # Ulasan tidak boleh menampilkan data pengguna lain kepada anonim,
    # tetapi gaya response tetap harus konsisten dengan schema public.
    anonymous = client.get("/reviews/")
    assert anonymous.status_code == 200

    by_movie = client.get(f"/reviews/movie/{movie_id}")
    assert by_movie.status_code == 200
    assert by_movie.json()[0]["id"] == review_id

    missing_movie = client.get("/reviews/movie/999999")
    assert missing_movie.status_code == 404

    # Data film yang sudah tidak ada sebaiknya tidak memicu 500 saat
    # mengambil ulasan, tapi endpoint tetap menjawab dengan pesan jelas.
    nonexistent_movie = client.get("/reviews/movie/0")
    assert nonexistent_movie.status_code == 404


def test_create_review_with_unicode_and_limits():
    movie_id = seed_movie(title="Çözüm ☃")
    _, headers = seed_user(email="unicode@example.com")

    long_comment = "Bagus. " * 400
    too_long = client.post(
        "/reviews/",
        headers=headers,
        json={
            "movie_id": movie_id,
            "rating": 3,
            "comment": long_comment
        }
    )
    assert too_long.status_code == 422

    valid = client.post(
        "/reviews/",
        headers=headers,
        json={
            "movie_id": movie_id,
            "rating": 3,
            "comment": "Cerita ramah dengan emoji ☃ dan simbol Çözüm."
        }
    )
    assert valid.status_code == 201
    body = valid.json()
    assert body["ai_grade"] in {"A", "B", "C", "D"}
    assert 0.0 <= body["ai_score"] <= 1.0
    assert body["ai_notes"]