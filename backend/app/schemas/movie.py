
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


MovieStatus = Literal["active", "inactive"]


def _validate_poster_url(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if not cleaned.startswith(("http://", "https://", "/")):
        raise ValueError("URL poster harus diawali http://, https://, atau /")
    return cleaned


def _strip_required(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Field tidak boleh kosong")
    return cleaned


class MovieCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    genre: str = Field(min_length=1, max_length=100)
    duration: int = Field(gt=0)
    description: str | None = None
    release_date: date | None = None
    poster_url: str | None = Field(default=None, max_length=255)
    status: MovieStatus = "active"

    @field_validator("title", "genre")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return _strip_required(value)

    @field_validator("poster_url")
    @classmethod
    def validate_poster(cls, value: str | None) -> str | None:
        return _validate_poster_url(value)


class MovieUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=150)
    genre: str | None = Field(default=None, min_length=1, max_length=100)
    duration: int | None = Field(default=None, gt=0)
    description: str | None = None
    release_date: date | None = None
    poster_url: str | None = Field(default=None, max_length=255)
    status: MovieStatus | None = None

    @field_validator("title", "genre")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return _strip_required(value)

    @field_validator("poster_url")
    @classmethod
    def validate_poster(cls, value: str | None) -> str | None:
        return _validate_poster_url(value)


class MovieResponse(BaseModel):
    id: int
    title: str
    genre: str
    duration: int
    description: str | None
    release_date: date | None
    poster_url: str | None
    status: str

    model_config = ConfigDict(from_attributes=True)
