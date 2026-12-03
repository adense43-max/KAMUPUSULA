from pydantic import BaseModel, Field, HttpUrl
from typing import Literal

class ListingCreate(BaseModel):
    title: str = Field(min_length=3, max_length=240)
    institution: str = Field(min_length=2, max_length=180)
    description: str = Field(default="", max_length=10000)
    source_url: HttpUrl
    last_checked_at: str = Field(min_length=10, max_length=40)
    deadline: str | None = None

class ListingOut(BaseModel):
    id: int
    title: str
    institution: str
    description: str
    source_url: str
    last_checked_at: str
    deadline: str | None
    status: Literal["pending", "approved", "rejected"]

class FavoriteOut(BaseModel):
    user_id: str
    listing_id: int
    favorite_count: int
