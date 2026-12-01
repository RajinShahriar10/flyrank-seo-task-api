"""POST /enrich — the only endpoint this assignment adds."""

from fastapi import APIRouter, HTTPException

from src.config import load_settings
from src.llm.schema import BookCategory, BookInput, EnrichmentResult, QualityFlag

router = APIRouter()

STUB_RESULT = EnrichmentResult(
    category=BookCategory.OTHER,
    one_line_summary="Stubbed classification for offline checks.",
    quality_flags=[QualityFlag.VAGUE_DESCRIPTION],
    confidence=0.0,
)


@router.post("/enrich", response_model=EnrichmentResult)
def enrich(payload: BookInput) -> EnrichmentResult:
    settings = load_settings()
    if settings.stub:
        return STUB_RESULT
    raise HTTPException(
        status_code=503,
        detail="Model call is wired in Stage 2; set LLM_STUB=1 until then.",
    )
