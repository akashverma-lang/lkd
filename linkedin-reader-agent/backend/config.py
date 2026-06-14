"""Environment-driven settings (pydantic-settings). No secrets are hardcoded."""
from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # SQLite fallback keeps the tool zero-setup; docker-compose .env uses Postgres.
    database_url: str = "sqlite:///./linkedin_reader.db"

    chroma_path: str = "./chroma_data"
    chroma_url: str = ""  # when set (e.g. http://localhost:8001), use Chroma server mode

    llm_provider: str = "ollama"
    default_model: str = "ollama/qwen2.5"
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    gemini_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"

    browser_profile_dir: str = "./browser_profile"

    daily_search_cap: int = 5
    daily_post_cap: int = 100
    # If cache + tier 1 (public search) yield fewer posts than this, the
    # pipeline escalates to tier 2 (logged-in browser).
    tier2_min_results: int = 5

    cors_origins: str = "http://localhost:5173"

    model_config = {"env_file": ".env", "extra": "ignore"}


# Models the frontend may select. IDs are LiteLLM routing strings.
AVAILABLE_MODELS: list[dict] = [
    {"id": "ollama/qwen2.5", "label": "Qwen 2.5 (Ollama, local)", "free": True},
    {"id": "gpt-5.4-mini", "label": "GPT-5.4 mini (OpenAI)", "free": False},
    {"id": "anthropic/claude-haiku-4-5", "label": "Claude Haiku 4.5 (Anthropic)", "free": False},
    {"id": "gemini/gemini-2.0-flash", "label": "Gemini 2.0 Flash (Google)", "free": False},
]


@lru_cache
def get_settings() -> Settings:
    return Settings()
