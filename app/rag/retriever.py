import json
import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx
from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchValue

logger = logging.getLogger(__name__)

OLLAMA_URL = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434")
QDRANT_URL = os.getenv("QDRANT_URL", "http://qdrant:6333")
EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL") or os.getenv("EMBEDDING_MODEL", "bge-m3")
DOCS_COLLECTION = os.getenv("QDRANT_DOCS_COLLECTION", "docs_officiels_secours")


def _resolve_docs_path() -> Path:
    env_path = os.getenv("OFFICIAL_DOCS_PATH")
    if env_path:
        return Path(env_path)
    docker_path = Path("/code/data/docs/guides_secours_officiels.json")
    if docker_path.exists():
        return docker_path
    return Path(__file__).resolve().parent.parent.parent / "data" / "docs" / "guides_secours_officiels.json"


@lru_cache(maxsize=1)
def load_official_docs() -> list[dict[str, Any]]:
    path = _resolve_docs_path()
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    return raw.get("documents", [])


def _embed_query(text: str) -> list[float]:
    with httpx.Client(timeout=httpx.Timeout(10.0, connect=2.5)) as client:
        resp = client.post(
            f"{OLLAMA_URL}/api/embeddings",
            json={"model": EMBED_MODEL, "prompt": text},
        )
        resp.raise_for_status()
        return resp.json()["embedding"]


def _keyword_fallback_doc(query: str, scenario_id: str | None, lang: str) -> dict[str, str] | None:
    docs = load_official_docs()
    if not docs:
        return None
    low = (query or "").lower()

    best_doc: dict[str, Any] | None = None
    best_score = -1
    for doc in docs:
        score = 0
        if scenario_id and doc.get("scenario_id") == scenario_id:
            score += 3
        for kw in doc.get("keywords", []):
            if kw in low:
                score += 2
        if score > best_score:
            best_score = score
            best_doc = doc

    if not best_doc or best_score <= 0:
        return None
    content = best_doc.get("content", {})
    return {
        "text": content.get(lang, content.get("fr", "")),
        "source": best_doc.get("source", "Documentation officielle"),
    }


def search_official_guidance(
    query: str,
    scenario_id: str | None = None,
    lang: str = "fr",
    qdrant_client: QdrantClient | None = None,
    use_vector: bool = True,
) -> dict[str, str] | None:
    """Recherche une réponse sourcée dans la documentation officielle (Qdrant + fallback local)."""
    if use_vector:
        try:
            client = qdrant_client or QdrantClient(url=QDRANT_URL, timeout=3.0)
            if client.collection_exists(DOCS_COLLECTION):
                vector = _embed_query(query)
                query_filter = (
                    Filter(must=[FieldCondition(key="scenario_id", match=MatchValue(value=scenario_id))])
                    if scenario_id
                    else None
                )
                hits = client.query_points(
                    collection_name=DOCS_COLLECTION,
                    query=vector,
                    query_filter=query_filter,
                    score_threshold=0.60,
                    limit=1,
                    with_payload=True,
                ).points
                if hits:
                    payload = hits[0].payload or {}
                    content = payload.get("content", {})
                    text = content.get(lang, content.get("fr", ""))
                    if text:
                        return {
                            "text": text,
                            "source": payload.get("source", "Documentation officielle"),
                        }
        except Exception:
            logger.warning("Recherche Qdrant docs officiels indisponible — fallback local")

    return _keyword_fallback_doc(query, scenario_id, lang)
