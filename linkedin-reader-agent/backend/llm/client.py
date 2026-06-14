"""Provider-agnostic LLM access via LiteLLM.

One function, any provider: model ids are LiteLLM routing strings
(ollama/..., gpt-..., anthropic/..., gemini/...). Keys come from the
environment; only models in config.AVAILABLE_MODELS are accepted.
"""
import asyncio
import logging
import os

import litellm

from config import AVAILABLE_MODELS, get_settings

logger = logging.getLogger(__name__)

_VALID_IDS = {m["id"] for m in AVAILABLE_MODELS}


def list_models() -> list[dict]:
    return AVAILABLE_MODELS


def _apply_env_keys() -> None:
    settings = get_settings()
    for env_name, value in (
        ("OPENAI_API_KEY", settings.openai_api_key),
        ("ANTHROPIC_API_KEY", settings.anthropic_api_key),
        ("GEMINI_API_KEY", settings.gemini_api_key),
    ):
        if value:
            os.environ.setdefault(env_name, value)


def _completion_sync(model: str, system: str, user: str, temperature: float) -> str:
    settings = get_settings()
    _apply_env_keys()
    kwargs: dict = {}
    if model.startswith("ollama/"):
        kwargs["api_base"] = settings.ollama_base_url
    response = litellm.completion(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=temperature,
        timeout=60,
        **kwargs,
    )
    return response.choices[0].message.content or ""


async def complete(
    model: str | None, system: str, user: str, temperature: float = 0.2
) -> str:
    settings = get_settings()
    model = model or settings.default_model
    if model not in _VALID_IDS:
        raise ValueError(f"unknown model {model!r}; see GET /models")
    # LiteLLM is synchronous here; keep the event loop free.
    return await asyncio.to_thread(_completion_sync, model, system, user, temperature)
