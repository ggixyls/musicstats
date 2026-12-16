
from pydantic import BaseModel, Field


class UserCreate(BaseModel):
    username: str = Field(min_length=1, max_length=100)


class TrackCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    artist: str = Field(min_length=1, max_length=200)
    genre: str = Field(min_length=1, max_length=100)
    duration_seconds: int = Field(gt=0)


class ListeningCreate(BaseModel):
    user_id: int = Field(gt=0)
    track_id: int = Field(gt=0)
