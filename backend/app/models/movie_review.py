from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.utils.time import utc_now_naive


class MovieReview(Base):
    __tablename__ = "movie_reviews"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "movie_id",
            name="uq_movie_review_user_movie"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    movie_id = Column(Integer, ForeignKey("movies.id", ondelete="CASCADE"), nullable=False, index=True)
    rating = Column(Integer, nullable=False)
    comment = Column(Text, nullable=False)
    ai_grade = Column(String(1), nullable=False)
    ai_score = Column(Float, nullable=False)
    ai_notes = Column(Text, nullable=False)
    fallback_used = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utc_now_naive)

    user = relationship("User")
    movie = relationship("Movie")
