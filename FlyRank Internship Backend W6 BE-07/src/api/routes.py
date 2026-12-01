"""POST /enrich — the only endpoint this assignment adds."""

from fastapi import APIRouter

from src.config import load_settings
from src.llm.prompt import PROMPT_VERSION, build_user_message, load_system_prompt, make_client
from src.llm.schema import BookCategory, BookInput, EnrichmentResult, QualityFlag

router = APIRouter()

STUB_RESULT = EnrichmentResult(
    category=BookCategory.OTHER,
    one_line_summary="Stubbed classification for offline checks.",
    quality_flags=[QualityFlag.VAGUE_DESCRIPTION],
    confidence=0.0,
)


@router.post("/enrich")
def enrich(payload: BookInput):
    settings = load_settings()
    if settings.stub:
        return STUB_RESULT

    # Stage 2 debug shape: raw text is returned only for inspection here.
    # Stage 3 replaces this with parse + validate + repair + quarantine.
    client = make_client(settings)
    completion = client.complete(load_system_prompt(), build_user_message(payload))
    return {
        "raw_model_text": completion.text,
        "prompt_version": PROMPT_VERSION,
        "duration_ms": completion.duration_ms,
    }
