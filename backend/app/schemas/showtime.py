
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ShowtimeCreate(BaseModel):
    movie_id: int = Field(gt=0)
    start_time: datetime
    end_time: datetime
    price: float = Field(gt=0)
    studio: str = Field(min_length=1, max_length=50)
    total_seats: int = Field(gt=0, le=500)

    @field_validator("studio")
    @classmethod
    def strip_studio(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Nama studio wajib diisi")
        return cleaned


class ShowtimeUpdate(BaseModel):
    movie_id: int | None = Field(default=None, gt=0)
    start_time: datetime | None = None
    end_time: datetime | None = None
    price: float | None = Field(default=None, gt=0)
    studio: str | None = Field(default=None, min_length=1, max_length=50)
    total_seats: int | None = Field(default=None, gt=0, le=500)

    @field_validator("studio")
    @classmethod
    def strip_studio(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Nama studio wajib diisi")
        return cleaned


class ShowtimeResponse(BaseModel):
    id: int
    movie_id: int
    start_time: datetime
    end_time: datetime
    price: float
    studio: str
    total_seats: int

    model_config = ConfigDict(from_attributes=True)
