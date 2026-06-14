"""GET /models — LLMs the user can pick, flagged free/paid for UI badges."""
from fastapi import APIRouter

from llm.client import list_models

router = APIRouter()


@router.get("/models")
async def get_models() -> list[dict]:
    return list_models()
