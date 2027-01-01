import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent / "app"
if not APP_DIR.exists():
    APP_DIR = Path("/code")
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from bilan import build_completion_details, ensure_started_event  # noqa: E402
from rag.retriever import load_official_docs, search_official_guidance  # noqa: E402


def test_official_docs_loaded():
    docs = load_official_docs()
    assert len(docs) >= 6
    for doc in docs:
        assert "source" in doc
        assert "fr" in doc.get("content", {})


def test_official_guidance_fallback_returns_sourced_answer(monkeypatch):
    monkeypatch.setattr(
        "rag.retriever.QdrantClient",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("Qdrant offline")),
    )
    res = search_official_guidance(
        query="est-ce que je peux mettre du beurre sur la brûlure ?",
        scenario_id="brulure_grave",
        lang="fr",
    )
    assert res is not None
    assert "source" in res
    assert "15" in res["text"] or "eau" in res["text"].lower()


def test_completion_details_timeline_and_tips():
    bilan = ensure_started_event({})
    bilan["events"]["call_started_at"] = "2027-01-01T11:05:00+00:00"
    bilan["events"]["rcp_started_at"] = "2027-01-01T11:06:00+00:00"
    state = {
        "language": "fr",
        "scenario_id": "arret_cardiaque",
        "bilan": bilan,
    }
    details = build_completion_details(state)
    assert len(details["timeline"]) >= 3
    assert any("11:05" in item["time"] for item in details["timeline"])
    assert len(details["monitoring_tips"]) >= 1
