"""POST /enrich — the only endpoint this assignment adds."""

from fastapi import APIRouter

from src.config import load_settings
from src.llm.schema import BookCategory, BookInput, EnrichmentResult, QualityFlag
from src.llm.service import enrich as run_enrichment

router = APIRouter()

STUB_RESULT = EnrichmentResult(
    category=BookCategory.OTHER,
    one_line_summary="Stubbed classification for offline checks.",
    quality_flags=[QualityFlag.VAGUE_DESCRIPTION],
    confidence=0.0,
)

# Kill switch: an operator can turn the feature off without a deploy.
DISABLED_RESULT = EnrichmentResult(
    category=BookCategory.OTHER,
    one_line_summary="AI classification is disabled; nothing was sent to the model.",
    quality_flags=[QualityFlag.VAGUE_DESCRIPTION],
    confidence=0.0,
)


@router.post("/enrich", response_model=EnrichmentResult)
def enrich(payload: BookInput) -> EnrichmentResult:
    settings = load_settings()
    if not settings.enabled:
        return DISABLED_RESULT
    if settings.stub:
        return STUB_RESULT
    return run_enrichment(payload, settings=settings).result
