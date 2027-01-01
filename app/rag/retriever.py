import json
import logging
import math
import os
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx
from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchValue

try:
    from rag.web_loader import load_web_chunks_cache
except ImportError:
    from web_loader import load_web_chunks_cache  # type: ignore[no-redef]

logger = logging.getLogger(__name__)

OLLAMA_URL = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434")
QDRANT_URL = os.getenv("QDRANT_URL", "http://qdrant:6333")
EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL") or os.getenv("EMBEDDING_MODEL", "bge-m3")
DOCS_COLLECTION = os.getenv("QDRANT_DOCS_COLLECTION", "docs_officiels_secours")

_TOKEN_RE = re.compile(r"[a-z0-9\u0600-\u06FF]{3,}")
_STOPWORDS = frozenset({
    "que", "qui", "quoi", "quel", "quelle", "quelqu", "faire", "comment", "pour", "avec",
    "dans", "sur", "une", "les", "des", "par", "pas", "plus", "est", "sont", "cette", "mon",
    "what", "how", "when", "where", "with", "from", "that", "this", "should", "can", "are",
    "the", "and", "for", "you", "your", "does",
})


def _strip_accents(text: str) -> str:
    low = (text or "").lower()
    decomposed = unicodedata.normalize("NFD", low)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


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


def _format_hit(payload: dict[str, Any], lang: str, score: float | None = None) -> dict[str, Any]:
    content = payload.get("content") or {}
    text = (
        payload.get("text")
        if payload.get("source_type") == "web" and payload.get("text")
        else (content.get(lang) or content.get("fr") or payload.get("text") or "")
    )
    return {
        "text": text,
        "source": payload.get("source", "Documentation officielle"),
        "authority": payload.get("authority", payload.get("source", "Documentation officielle")),
        "url": payload.get("url"),
        "title": payload.get("title"),
        "scenario_id": payload.get("scenario_id"),
        "language": payload.get("language", lang),
        "chunk_index": payload.get("chunk_index"),
        "total_chunks": payload.get("total_chunks"),
        "source_type": payload.get("source_type", "local_fallback"),
        "score": round(float(score), 4) if score is not None else None,
    }


def _keyword_fallback_web_cache(
    query: str,
    scenario_id: str | None,
    lang: str,
    top_k: int = 3,
) -> list[dict[str, Any]]:
    """Recherche lexicale TF-IDF + boost titre de secours sur les vrais chunks web mis en cache."""
    chunks = load_web_chunks_cache()
    if not chunks:
        return []
    norm_query = _strip_accents(query)
    q_tokens = [t for t in _TOKEN_RE.findall(norm_query) if t not in _STOPWORDS]
    if not q_tokens and not scenario_id:
        return []

    # Préparation des termes (racine légère pour tolérer singulier/pluriel/conjugaison)
    q_stems = list({(t[:5] if len(t) >= 6 else t): t for t in q_tokens}.items())
    doc_count = len(chunks)

    # Calcul des fréquences documentaires (DF) pour pondérer les mots discriminants (IDF)
    prep: list[tuple[dict[str, Any], str, str]] = []
    df: dict[str, int] = {stem: 0 for stem, _ in q_stems}
    for ch in chunks:
        title_n = _strip_accents(f"{ch.get('title', '')} {ch.get('source', '')}")
        text_n = _strip_accents(ch.get("text", ""))
        prep.append((ch, title_n, text_n))
        combined = f"{title_n} {text_n}"
        for stem, tok in q_stems:
            if tok in combined or (len(stem) >= 5 and stem in combined):
                df[stem] += 1

    scored: list[tuple[float, dict[str, Any]]] = []
    for ch, title_n, text_n in prep:
        score = 0.0
        if scenario_id and ch.get("scenario_id") == scenario_id:
            score += 6.0
        if ch.get("language") == lang:
            score += 0.5

        matched_terms = 0
        for stem, tok in q_stems:
            key = stem if len(stem) >= 5 else tok
            idf = math.log((doc_count + 1) / (df[stem] + 1)) + 1.0
            tf_body = text_n.count(key)
            tf_title = title_n.count(key)
            if tf_body > 0 or tf_title > 0:
                matched_terms += 1
                # Saturation logarithmique (BM25-like) + fort boost si présent dans le titre de la page officielle
                body_w = math.log1p(tf_body) * 1.6 if tf_body > 0 else 0.0
                title_w = 2.8 if tf_title > 0 else 0.0
                score += (body_w + title_w) * idf

        if matched_terms == 0 and not scenario_id:
            continue
        if q_stems and matched_terms > 0:
            # Bonus de couverture de la requête
            score += (matched_terms / len(q_stems)) * 2.0
        if score >= 2.5:
            scored.append((score, ch))

    scored.sort(key=lambda item: item[0], reverse=True)
    max_s = scored[0][0] if scored else 1.0
    return [_format_hit(ch, lang, score=min(0.99, sc / max(max_s, 10.0))) for sc, ch in scored[:top_k]]


def _keyword_fallback_doc(query: str, scenario_id: str | None, lang: str) -> dict[str, Any] | None:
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
        "authority": best_doc.get("source", "Documentation officielle"),
        "url": best_doc.get("url"),
        "title": best_doc.get("source", "Documentation officielle"),
        "scenario_id": best_doc.get("scenario_id"),
        "language": lang,
        "chunk_index": 0,
        "total_chunks": 1,
        "source_type": "local_fallback",
        "score": None,
    }


def retrieve_rag_context(
    query: str,
    scenario_id: str | None = None,
    lang: str = "fr",
    top_k: int = 3,
    qdrant_client: QdrantClient | None = None,
    use_vector: bool = True,
    score_threshold: float = 0.45,
) -> list[dict[str, Any]]:
    """Retourne les top_k passages sourcés (priorité aux chunks web réels indexés dans Qdrant)."""
    if use_vector:
        try:
            client = qdrant_client or QdrantClient(url=QDRANT_URL, timeout=3.0)
            if client.collection_exists(DOCS_COLLECTION):
                vector = _embed_query(query)
                # 1) Recherche filtrée par scénario si connu
                hits = []
                if scenario_id:
                    hits = client.query_points(
                        collection_name=DOCS_COLLECTION,
                        query=vector,
                        query_filter=Filter(must=[FieldCondition(key="scenario_id", match=MatchValue(value=scenario_id))]),
                        score_threshold=score_threshold,
                        limit=top_k,
                        with_payload=True,
                    ).points
                # 2) Si aucun résultat filtré, recherche globale sur tout le corpus web officiel
                if not hits:
                    hits = client.query_points(
                        collection_name=DOCS_COLLECTION,
                        query=vector,
                        score_threshold=score_threshold,
                        limit=top_k,
                        with_payload=True,
                    ).points
                if hits:
                    # Privilégie légèrement les vraies sources web en cas de scores très proches
                    ranked = sorted(
                        hits,
                        key=lambda h: (float(h.score or 0.0) + (0.04 if (h.payload or {}).get("source_type") == "web" else 0.0)),
                        reverse=True,
                    )
                    results = []
                    for h in ranked[:top_k]:
                        formatted = _format_hit(h.payload or {}, lang, score=h.score)
                        if formatted["text"]:
                            results.append(formatted)
                    if results:
                        return results
        except Exception:
            logger.warning("Recherche vectorielle Qdrant docs officiels indisponible — fallback local")

    # Fallback 1 : vrais chunks web mis en cache lors de la dernière ingestion
    cached_hits = _keyword_fallback_web_cache(query, scenario_id, lang, top_k=top_k)
    if cached_hits:
        return cached_hits

    # Fallback 2 : fiches de secours locales (guides_secours_officiels.json)
    local_doc = _keyword_fallback_doc(query, scenario_id, lang)
    return [local_doc] if local_doc else []


def search_official_guidance(
    query: str,
    scenario_id: str | None = None,
    lang: str = "fr",
    qdrant_client: QdrantClient | None = None,
    use_vector: bool = True,
) -> dict[str, Any] | None:
    """Recherche le meilleur passage sourcé (web officiel Qdrant + cache web + fallback local)."""
    hits = retrieve_rag_context(
        query=query,
        scenario_id=scenario_id,
        lang=lang,
        top_k=1,
        qdrant_client=qdrant_client,
        use_vector=use_vector,
    )
    return hits[0] if hits else None
