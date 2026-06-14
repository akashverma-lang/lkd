"""LLM-assisted query normalization: free text -> clean search keyword.

The LLM is advisory only — on any failure the original keyword passes
through unchanged so a dead Ollama/API key never blocks a search.
"""
import json
import logging
import re

from llm.client import complete

logger = logging.getLogger(__name__)

_SYSTEM = (
    "You normalize search queries for a LinkedIn content search. "
    "Reply ONLY with JSON: {\"keyword\": \"<2-5 word search phrase>\"}. "
    "Strip filler words; keep the core topic; fix obvious typos."
)


def _extract_json(text: str) -> dict | None:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


async def parse_query(keyword: str, model: str) -> dict:
    cleaned = " ".join(keyword.split())
    try:
        response = await complete(model, _SYSTEM, f"Query: {cleaned}")
        data = _extract_json(response) or {}
        normalized = str(data.get("keyword", "")).strip()
        if normalized:
            logger.info("query parser: %r -> %r", cleaned, normalized)
            return {"keyword": normalized}
    except Exception as exc:  # noqa: BLE001
        logger.warning("query parser LLM failed, passing query through: %s", exc)
    return {"keyword": cleaned}
