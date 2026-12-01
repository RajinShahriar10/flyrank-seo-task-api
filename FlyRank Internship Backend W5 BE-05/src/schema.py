"""Schema for a finished, storable book record."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

ALLOWED_HOST = "books.toscrape.com"


class BookRecord(BaseModel):
    """Checked shape written to output/books.json."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1)
    product_url: str
    price_text: str
    price_gbp: float = Field(gt=0)
    availability_text: str = Field(min_length=1)
    rating_text: str = Field(min_length=1)
    description: str | None = None
    source_page: str
    fetched_at: str

    @field_validator("product_url", "source_page")
    @classmethod
    def must_be_https_sandbox_url(cls, value: str) -> str:
        if not value.startswith("https://"):
            raise ValueError("URL must start with https://")
        if ALLOWED_HOST not in value:
            raise ValueError(f"URL must stay on {ALLOWED_HOST}")
        return value
