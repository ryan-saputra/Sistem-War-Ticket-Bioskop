from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MovieReviewCreate(BaseModel):
    movie_id: int = Field(gt=0)
    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=5, max_length=1000)

    @field_validator("comment")
    @classmethod
    def strip_comment(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise ValueError("Komentar ulasan minimal 5 karakter")
        return cleaned


class MovieReviewResponse(BaseModel):
    id: int
    user_id: int
    user_name: str
    movie_id: int
    movie_title: str
    rating: int
    comment: str
    ai_grade: str
    ai_score: float
    ai_notes: str
    fallback_used: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
