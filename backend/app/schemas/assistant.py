"""Schemas for the prototype retrieval-grounded equipment assistant."""

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    asset_id: str | None = Field(default=None, max_length=64)


class ChatSource(BaseModel):
    title: str
    section: str
    excerpt: str


class ChatResponse(BaseModel):
    answer: str
    mode: str
    asset_id: str | None
    asset_name: str | None
    current_readings: dict[str, float] | None
    units: dict[str, str] | None
    abnormal: bool
    threshold_hits: list[dict[str, object]]
    sources: list[ChatSource]
