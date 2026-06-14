"""ChromaDB client for semantic search over cached post text.

Vector indexing is best-effort: a Chroma outage degrades semantic recall but
must never fail a search request, hence the broad try/except wrappers.
"""
import logging
from urllib.parse import urlparse

from db.models import Post
from config import get_settings

logger = logging.getLogger(__name__)

_collection = None


def _get_collection():
    global _collection
    if _collection is None:
        import chromadb

        settings = get_settings()
        if settings.chroma_url:
            parsed = urlparse(settings.chroma_url)
            client = chromadb.HttpClient(
                host=parsed.hostname or "localhost", port=parsed.port or 8000
            )
        else:
            client = chromadb.PersistentClient(path=settings.chroma_path)
        _collection = client.get_or_create_collection("posts")
    return _collection


def add_posts(posts: list[Post]) -> None:
    docs = [p for p in posts if p.text]
    if not docs:
        return
    try:
        _get_collection().upsert(
            ids=[p.id for p in docs],
            documents=[p.text for p in docs],
            metadatas=[
                {"author": p.author, "url": p.url, "keyword": p.keyword} for p in docs
            ],
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("chroma upsert failed (continuing without vectors): %s", exc)


def query_similar(text: str, n: int = 10) -> list[str]:
    """Return post ids semantically similar to `text`."""
    try:
        result = _get_collection().query(query_texts=[text], n_results=n)
        return result["ids"][0] if result.get("ids") else []
    except Exception as exc:  # noqa: BLE001
        logger.warning("chroma query failed (continuing without vectors): %s", exc)
        return []
