"""Chargeur Web + Nettoyeur HTML + Chunking récursif avec overlap pour le pipeline RAG."""

from datetime import datetime, timezone
from html.parser import HTMLParser
import json
import logging
import os
from pathlib import Path
import re
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_SKIP_TAGS = frozenset({"script", "style", "noscript", "svg", "nav", "header", "footer", "aside", "form", "button", "iframe", "select", "option"})
_BLOCK_TAGS = frozenset({"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "br", "tr", "div", "section", "article", "blockquote", "dd", "dt"})
_BOILERPLATE_RE = re.compile(
    r"(?:cookies?|politique de confidentialit|mentions l[ée]gales|newsletter|s['’]inscrire|"
    r"faire un don|je fais un don|accepter tout|tout refuser|rechercher sur le site|"
    r"skip to (?:main )?content|all rights reserved|privacy policy|cookie settings|subscribe|"
    r"partager sur|suivez-nous|menu principal|fil d['’]ariane|retour en haut)",
    re.IGNORECASE,
)


def resolve_sources_path() -> Path:
    env_path = os.getenv("WEB_SOURCES_PATH")
    if env_path:
        return Path(env_path)
    docker_path = Path("/code/data/docs/sources_web.json")
    if docker_path.exists():
        return docker_path
    return Path(__file__).resolve().parent.parent.parent / "data" / "docs" / "sources_web.json"


def resolve_web_cache_path() -> Path:
    env_path = os.getenv("WEB_CHUNKS_CACHE_PATH")
    if env_path:
        return Path(env_path)
    db_dir = Path(os.getenv("SQLITE_PATH", "/code/db/secours.db")).parent
    return db_dir / "web_chunks_cache.json"


class _CleanHTMLTextExtractor(HTMLParser):
    """Extracteur HTML léger sans dépendance externe (privilégie <main>/<article>)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._in_title = False
        self._in_main = 0
        self._title_parts: list[str] = []
        self._all_parts: list[str] = []
        self._main_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = True
        if t in _SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        if t in ("main", "article"):
            self._in_main += 1
        if t in _BLOCK_TAGS:
            self._push("\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = False
        if t in _SKIP_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if self._skip_depth > 0:
            return
        if t in _BLOCK_TAGS:
            self._push("\n")
        if t in ("main", "article"):
            self._in_main = max(0, self._in_main - 1)

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_parts.append(data)
        if self._skip_depth > 0:
            return
        self._push(data)

    def _push(self, text: str) -> None:
        self._all_parts.append(text)
        if self._in_main > 0:
            self._main_parts.append(text)

    @property
    def title(self) -> str:
        return re.sub(r"\s+", " ", "".join(self._title_parts)).strip()

    @property
    def clean_text(self) -> str:
        raw_main = "".join(self._main_parts)
        raw_all = "".join(self._all_parts)
        raw = raw_main if len(raw_main.strip()) >= 400 else raw_all
        lines: list[str] = []
        seen: set[str] = set()
        for line in raw.splitlines():
            norm_line = re.sub(r"\s+", " ", line).strip()
            if len(norm_line) < 25:
                continue
            if _BOILERPLATE_RE.search(norm_line) and len(norm_line) < 160:
                continue
            sig = norm_line.lower()
            if sig in seen:
                continue
            seen.add(sig)
            lines.append(norm_line)
        return "\n".join(lines)


def extract_clean_text(html: str) -> tuple[str, str]:
    """Retourne (titre, texte_nettoyé) à partir d'une page HTML."""
    parser = _CleanHTMLTextExtractor()
    parser.feed(html or "")
    parser.close()
    return parser.title, parser.clean_text


def _split_into_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?؛।])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def chunk_text(text: str, chunk_size: int = 750, chunk_overlap: int = 150) -> list[str]:
    """Chunking récursif respectant les paragraphes/phrases avec recouvrement (overlap)."""
    if not text or not text.strip():
        return []
    if chunk_overlap >= chunk_size:
        chunk_overlap = max(0, chunk_size // 4)

    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    units: list[str] = []
    for para in paragraphs:
        if len(para) <= chunk_size:
            units.append(para)
        else:
            for sent in _split_into_sentences(para):
                if len(sent) <= chunk_size:
                    units.append(sent)
                else:
                    # Découpe de secours sur les mots si une phrase dépasse chunk_size
                    words = sent.split()
                    buf: list[str] = []
                    cur_len = 0
                    for w in words:
                        if cur_len + len(w) + 1 > chunk_size and buf:
                            units.append(" ".join(buf))
                            buf = [w]
                            cur_len = len(w)
                        else:
                            buf.append(w)
                            cur_len += len(w) + 1
                    if buf:
                        units.append(" ".join(buf))

    chunks: list[str] = []
    current = ""
    for unit in units:
        sep = "\n" if current else ""
        if len(current) + len(sep) + len(unit) <= chunk_size:
            current = f"{current}{sep}{unit}"
        else:
            if current:
                chunks.append(current.strip())
            if chunk_overlap > 0 and current:
                tail = current[-chunk_overlap:].lstrip()
                # Recaler proprement sur le début d'un mot pour éviter de couper un mot
                space_idx = tail.find(" ")
                if 0 < space_idx < len(tail) // 2:
                    tail = tail[space_idx + 1 :]
                candidate = f"{tail}\n{unit}".strip()
                current = candidate if len(candidate) <= chunk_size + chunk_overlap else unit
            else:
                current = unit

    if current.strip():
        chunks.append(current.strip())

    # Évite un dernier micro-chunk redondant
    if len(chunks) > 1 and len(chunks[-1]) < 120:
        prev = chunks.pop()
        chunks[-1] = f"{chunks[-1]}\n{prev}"

    return chunks


def load_sources_config() -> dict[str, Any]:
    path = resolve_sources_path()
    if not path.exists():
        return {"chunking": {}, "sources": []}
    return json.loads(path.read_text(encoding="utf-8"))


def fetch_page_html(client: httpx.Client, url: str) -> str:
    resp = client.get(url)
    resp.raise_for_status()
    return resp.text


def load_and_chunk_web_sources(
    sources_config: dict[str, Any] | None = None,
    timeout: float = 15.0,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Télécharge, nettoie et découpe toutes les sources web officielles.

    Retourne (chunks, rapport_par_source).
    """
    cfg = sources_config or load_sources_config()
    chunk_cfg = cfg.get("chunking") or {}
    chunk_size = int(chunk_cfg.get("chunk_size", 750))
    chunk_overlap = int(chunk_cfg.get("chunk_overlap", 150))
    max_chunks = int(chunk_cfg.get("max_chunks_per_source", 14))
    sources = cfg.get("sources") or []

    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; SecoursIA-RAG/1.0; +https://github.com/kh-hajar/bot_secours_prehospitalier)",
        "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
    }

    all_chunks: list[dict[str, Any]] = []
    report: list[dict[str, Any]] = []

    with httpx.Client(timeout=timeout, follow_redirects=True, headers=headers) as client:
        for src in sources:
            url = src["url"]
            sid = src["source_id"]
            try:
                html = fetch_page_html(client, url)
                title, clean = extract_clean_text(html)
                raw_chunks = chunk_text(clean, chunk_size=chunk_size, chunk_overlap=chunk_overlap)[:max_chunks]
                for idx, chunk in enumerate(raw_chunks):
                    all_chunks.append(
                        {
                            "chunk_id": f"web:{sid}:{idx}",
                            "doc_id": sid,
                            "source": src["source_name"],
                            "authority": src.get("authority", src["source_name"]),
                            "url": url,
                            "title": title or src["source_name"],
                            "scenario_id": src.get("scenario_id"),
                            "language": src.get("language", "fr"),
                            "chunk_index": idx,
                            "total_chunks": len(raw_chunks),
                            "text": chunk,
                            "source_type": "web",
                            "fetched_at": fetched_at,
                        }
                    )
                report.append(
                    {
                        "source_id": sid,
                        "url": url,
                        "status": "ok",
                        "chars": len(clean),
                        "chunks": len(raw_chunks),
                        "title": title,
                    }
                )
            except Exception as exc:
                logger.warning("Échec du chargement RAG web pour %s (%s): %s", sid, url, exc)
                report.append({"source_id": sid, "url": url, "status": "error", "error": str(exc), "chunks": 0})

    return all_chunks, report


def save_web_chunks_cache(chunks: list[dict[str, Any]], path: Path | None = None) -> Path:
    target = path or resolve_web_cache_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"chunks": chunks}, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def load_web_chunks_cache(path: Path | None = None) -> list[dict[str, Any]]:
    target = path or resolve_web_cache_path()
    if not target.exists():
        return []
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return data.get("chunks", [])
    except Exception:
        return []
