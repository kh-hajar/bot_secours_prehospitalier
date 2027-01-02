import json
import os
import sys
import uuid
from pathlib import Path

import httpx
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

try:
    from rag.web_loader import (
        load_and_chunk_web_sources,
        load_sources_config,
        save_web_chunks_cache,
    )
except ImportError:
    from web_loader import (  # type: ignore[no-redef]
        load_and_chunk_web_sources,
        load_sources_config,
        save_web_chunks_cache,
    )

# Configuration & chemins

OLLAMA_URL = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434")
QDRANT_URL = os.getenv("QDRANT_URL", "http://qdrant:6333")
EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL") or os.getenv("EMBEDDING_MODEL", "bge-m3")
COLLECTION_NAME = os.getenv("QDRANT_COLLECTION", "fiches_reflexes")
DOCS_COLLECTION = os.getenv("QDRANT_DOCS_COLLECTION", "docs_officiels_secours")

default_path = Path("/code/data/protocols/fiches_reflexes.json")
if not default_path.exists():
    default_path = Path(__file__).resolve().parent.parent.parent / "data" / "protocols" / "fiches_reflexes.json"
PROTOCOLS_PATH = Path(os.getenv("PROTOCOLS_PATH", str(default_path)))

default_docs_path = Path("/code/data/docs/guides_secours_officiels.json")
if not default_docs_path.exists():
    default_docs_path = Path(__file__).resolve().parent.parent.parent / "data" / "docs" / "guides_secours_officiels.json"
DOCS_PATH = Path(os.getenv("OFFICIAL_DOCS_PATH", str(default_docs_path)))


def get_embedding(client: httpx.Client, text: str) -> list[float]:
    resp = client.post(
        f"{OLLAMA_URL}/api/embeddings",
        json={"model": EMBED_MODEL, "prompt": text},
        timeout=60.0,
    )
    resp.raise_for_status()
    return resp.json()["embedding"]


def _ensure_collection(qdrant: QdrantClient, name: str, vector_size: int) -> None:
    if not qdrant.collection_exists(name):
        qdrant.create_collection(
            collection_name=name,
            vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
        )


def ingest_protocols() -> int:
    raw = json.loads(PROTOCOLS_PATH.read_text(encoding="utf-8"))
    protocols = raw.get("protocols", [])

    qdrant = QdrantClient(url=QDRANT_URL)
    points: list[PointStruct] = []
    vector_size: int | None = None

    with httpx.Client() as http:
        for proto in protocols:
            scenario_id = proto["scenario_id"]
            title_dict = proto["title"]
            priorite = proto.get("priorite", "vitale_immediate")
            champs_bilan = proto.get("champs_bilan", [])

            for step in proto.get("steps", []):
                step_order = int(step["step_order"])
                instr_dict = step["instruction_short"]
                check_dict = step["check_question"]
                bilan_field = step["bilan_field"]

                text_to_embed = (
                    f"{title_dict['fr']} | {title_dict['en']} | {title_dict['ar']} | {title_dict['darija']} - "
                    f"Step {step_order}: {instr_dict['fr']} | {instr_dict['en']} | {instr_dict['ar']} | {instr_dict['darija']}"
                )
                vector = get_embedding(http, text_to_embed)
                if vector_size is None:
                    vector_size = len(vector)

                point_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{scenario_id}:{step_order}"))
                points.append(
                    PointStruct(
                        id=point_id,
                        vector=vector,
                        payload={
                            "scenario_id": scenario_id,
                            "scenario_title": title_dict,
                            "priorite": priorite,
                            "champs_bilan": champs_bilan,
                            "step_order": step_order,
                            "instruction_short": instr_dict,
                            "check_question": check_dict,
                            "bilan_field": bilan_field,
                            "transitions": step.get("transitions", {}),
                        },
                    )
                )

    if not points or vector_size is None:
        raise ValueError("Aucune étape à indexer.")

    _ensure_collection(qdrant, COLLECTION_NAME, vector_size)
    qdrant.upsert(collection_name=COLLECTION_NAME, points=points)
    return len(points)


def ingest_web_sources(dry_run: bool = False, batch_size: int = 24) -> int:
    """Télécharge les sites officiels, nettoie le HTML, découpe en chunks avec overlap,
    met en cache les chunks et indexe leurs embeddings bge-m3 dans Qdrant.
    """
    cfg = load_sources_config()
    chunks, report = load_and_chunk_web_sources(cfg)
    ok_sources = sum(1 for r in report if r["status"] == "ok")
    print(f"Scraping web officiel : {ok_sources}/{len(report)} sources OK, {len(chunks)} chunks produits.")
    for r in report:
        print(f"  [{r['status']}] {r['source_id']} -> {r['chunks']} chunks ({r['url']})")

    if not chunks:
        print("Aucun chunk web récupéré.")
        return 0

    cache_path = save_web_chunks_cache(chunks)
    print(f"Cache local des chunks web sauvegardé dans : {cache_path}")

    if dry_run:
        return len(chunks)

    qdrant = QdrantClient(url=QDRANT_URL)
    points: list[PointStruct] = []
    vector_size: int | None = None

    with httpx.Client() as http:
        for i, ch in enumerate(chunks, start=1):
            text_to_embed = f"{ch['source']} | {ch['title']}\n{ch['text']}"
            vector = get_embedding(http, text_to_embed)
            if vector_size is None:
                vector_size = len(vector)

            point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, ch["chunk_id"]))
            lang = ch.get("language", "fr")
            points.append(
                PointStruct(
                    id=point_id,
                    vector=vector,
                    payload={
                        "doc_id": ch["doc_id"],
                        "chunk_id": ch["chunk_id"],
                        "source": ch["source"],
                        "authority": ch["authority"],
                        "url": ch["url"],
                        "title": ch["title"],
                        "scenario_id": ch.get("scenario_id"),
                        "language": lang,
                        "chunk_index": ch["chunk_index"],
                        "total_chunks": ch["total_chunks"],
                        "text": ch["text"],
                        "content": {lang: ch["text"], "fr": ch["text"]} if lang == "fr" else {lang: ch["text"]},
                        "source_type": "web",
                        "fetched_at": ch["fetched_at"],
                    },
                )
            )
            if i % 20 == 0 or i == len(chunks):
                print(f"  Embeddings web générés : {i}/{len(chunks)}")

    if not points or vector_size is None:
        return 0

    _ensure_collection(qdrant, DOCS_COLLECTION, vector_size)
    for start in range(0, len(points), batch_size):
        qdrant.upsert(collection_name=DOCS_COLLECTION, points=points[start : start + batch_size])
    return len(points)


def ingest_official_docs() -> int:
    """Indexe le JSON local guides_secours_officiels.json en secours hors-ligne."""
    if not DOCS_PATH.exists():
        return 0

    raw = json.loads(DOCS_PATH.read_text(encoding="utf-8"))
    docs = raw.get("documents", [])
    qdrant = QdrantClient(url=QDRANT_URL)
    points: list[PointStruct] = []
    vector_size: int | None = None

    with httpx.Client() as http:
        for doc in docs:
            content = doc.get("content", {})
            text_to_embed = (
                f"{doc.get('source', '')} | {' '.join(doc.get('keywords', []))} | "
                f"{content.get('fr', '')} | {content.get('en', '')} | "
                f"{content.get('ar', '')} | {content.get('darija', '')}"
            )
            vector = get_embedding(http, text_to_embed)
            if vector_size is None:
                vector_size = len(vector)

            point_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"doc:{doc['doc_id']}"))
            points.append(
                PointStruct(
                    id=point_id,
                    vector=vector,
                    payload={
                        "doc_id": doc["doc_id"],
                        "source": doc.get("source", ""),
                        "url": doc.get("url"),
                        "scenario_id": doc.get("scenario_id"),
                        "keywords": doc.get("keywords", []),
                        "text": content.get("fr", ""),
                        "content": content,
                        "source_type": "local_fallback",
                    },
                )
            )

    if not points or vector_size is None:
        return 0

    _ensure_collection(qdrant, DOCS_COLLECTION, vector_size)
    qdrant.upsert(collection_name=DOCS_COLLECTION, points=points)
    return len(points)


if __name__ == "__main__":
    args = set(sys.argv[1:])
    if "--dry-run" in args:
        web_count = ingest_web_sources(dry_run=True)
        print(f"Dry-run terminé : {web_count} chunks web prêts pour embedding.")
        raise SystemExit(0)

    if "--web-only" in args:
        web_count = ingest_web_sources(dry_run=False)
        print(f"Indexation RAG web terminée : {web_count} chunks chargés dans '{DOCS_COLLECTION}'.")
        raise SystemExit(0)

    if "--fallback-json" in args:
        docs_count = ingest_official_docs()
        print(f"Indexation JSON secours terminée : {docs_count} fiches chargées dans '{DOCS_COLLECTION}'.")
        raise SystemExit(0)

    count = ingest_protocols()
    print(f"Indexation multilingue terminée : {count} étapes chargées dans '{COLLECTION_NAME}'.")
    try:
        web_count = ingest_web_sources(dry_run=False)
        print(f"Indexation RAG web terminée : {web_count} chunks officiels chargés dans '{DOCS_COLLECTION}'.")
    except Exception as exc:
        print(f"Avertissement RAG web ({exc}) — poursuite avec le JSON de secours.")
    docs_count = ingest_official_docs()
    print(f"Indexation JSON secours terminée : {docs_count} fiches chargées dans '{DOCS_COLLECTION}'.")
