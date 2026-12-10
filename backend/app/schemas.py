from pydantic import BaseModel, Field, HttpUrl
from typing import Any, Literal
from datetime import datetime


class ListingCreate(BaseModel):
    title: str = Field(min_length=3, max_length=240)
    institution: str = Field(min_length=2, max_length=180)
    description: str = Field(default="", max_length=80000)
    source_url: HttpUrl
    last_checked_at: str = Field(min_length=10, max_length=40)
    deadline: str | None = None
    announcement_start_date: str | None = None
    application_start_date: str | None = None
    application_end_date: str | None = None
    positions: list[str] = Field(default_factory=list, max_length=100)
    eligibility_rules: dict[str, Any] = Field(default_factory=dict)
    city: str | None = Field(default=None, max_length=100)
    institution_type: str | None = Field(default=None, max_length=100)
    recruitment_type: str | None = Field(default=None, max_length=80)
    vacancy_count: int | None = Field(default=None, ge=1, le=100000)
    application_method: str | None = Field(default=None, max_length=2000)
    pdf_url: HttpUrl | None = None


class ListingOut(BaseModel):
    id: int
    title: str
    institution: str
    description: str
    ai_readable_content: str | None = None
    ai_evidence: list[dict[str, str]] = Field(default_factory=list)
    source_url: str
    last_checked_at: str
    deadline: str | None
    announcement_start_date: str | None = None
    application_start_date: str | None = None
    application_end_date: str | None = None
    positions: list[str] = Field(default_factory=list)
    status: Literal["pending", "approved", "rejected"]
    created_at: datetime | str | None = None
    source_name: str | None = None
    source_links: list[dict[str, str]] = Field(default_factory=list)
    eligibility_rules: dict[str, Any] = Field(default_factory=dict)
    city: str | None = None
    institution_type: str | None = None
    recruitment_type: str | None = None
    vacancy_count: int | None = None
    application_method: str | None = None
    pdf_url: str | None = None
    source_details: dict[str, Any] = Field(default_factory=dict)
    seo_title: str | None = None
    seo_description: str | None = None
    seo_keywords: str | None = None
    editorial_article: dict[str, Any] | None = None
    editorial_content: str | None = None
    editorial_article_status: str | None = None
    editorial_article_word_count: int | None = None


class EligibilityProfile(BaseModel):
    birth_date: str | None = Field(default=None, max_length=10)
    education_level: str | None = Field(default=None, max_length=80)
    department: str | None = Field(default=None, max_length=160)
    kpss_scores: list[dict[str, Any]] = Field(default_factory=list, max_length=10)


class FavoriteOut(BaseModel):
    user_id: str
    listing_id: int
    favorite_count: int


class UserProfile(BaseModel):
    city: str | None = Field(default=None, max_length=100)
    education_level: str | None = Field(default=None, max_length=80)
    department: str | None = Field(default=None, max_length=160)
    kpss_score_type: str | None = Field(default=None, max_length=30)


class SavedSearchCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    institution_type: str | None = Field(default=None, max_length=100)
    education_level: str | None = Field(default=None, max_length=80)
    department: str | None = Field(default=None, max_length=160)
    kpss_score_type: str | None = Field(default=None, max_length=30)


class ApplicationCreate(BaseModel):
    listing_id: int
    status: Literal["applied", "exam", "interview", "result_pending", "accepted", "rejected"] = "applied"
    note: str = Field(default="", max_length=4000)
    result_date: str | None = None
    exam_date: str | None = None
    interview_date: str | None = None


class ReminderCreate(BaseModel):
    listing_id: int | None = None
    kind: Literal["deadline", "exam", "interview", "result", "custom"]
    remind_at: str = Field(min_length=10, max_length=40)
    note: str = Field(default="", max_length=1000)
