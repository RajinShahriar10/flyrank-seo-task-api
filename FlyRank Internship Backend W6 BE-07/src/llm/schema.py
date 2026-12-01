"""Input and output contracts. These exist before any model is called."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

RatingText = Literal["One", "Two", "Three", "Four", "Five"]


class BookCategory(str, Enum):
    FICTION = "fiction"
    NON_FICTION = "non_fiction"
    CHILDREN = "children"
    BUSINESS = "business"
    TECHNOLOGY = "technology"
    OTHER = "other"


class QualityFlag(str, Enum):
    MISSING_DESCRIPTION = "missing_description"
    VAGUE_DESCRIPTION = "vague_description"
    OFF_TOPIC = "off_topic"


class BookInput(BaseModel):
    """A record shaped like one row from the BE-05 scraper."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    price_gbp: float = Field(gt=0)
    rating_text: RatingText | None = None

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("title must not be blank")
        return value


class EnrichmentResult(BaseModel):
    """The only shape this endpoint is allowed to return."""

    model_config = ConfigDict(extra="forbid")

    category: BookCategory
    one_line_summary: str = Field(min_length=1, max_length=200)
    quality_flags: list[QualityFlag] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)

    @field_validator("one_line_summary")
    @classmethod
    def summary_is_one_line(cls, value: str) -> str:
        value = value.strip()
        if "\n" in value or "\r" in value:
            raise ValueError("one_line_summary must be a single line")
        if not value:
            raise ValueError("one_line_summary must not be blank")
        return value

    @field_validator("quality_flags")
    @classmethod
    def flags_unique(cls, value: list[QualityFlag]) -> list[QualityFlag]:
        if len(value) != len(set(value)):
            raise ValueError("quality_flags must not contain duplicates")
        return value
