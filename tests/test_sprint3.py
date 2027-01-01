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


def test_qdrant_empty_result_falls_back_to_local_json(monkeypatch):
    import graph

    class _EmptyQdrant:
        def scroll(self, **kwargs):
            return ([], None)

    monkeypatch.setattr(graph, "get_qdrant_client", lambda: _EmptyQdrant())
    state = {
        "session_id": "test-qdrant-empty",
        "language": "fr",
        "scenario_id": "arret_cardiaque",
        "current_step": 1,
        "bilan": ensure_started_event({}),
        "gps": {},
        "is_completed": False,
        "fallback_used": False,
    }
    res = graph.retrieve_step_rag_node(state)
    assert res["is_completed"] is False
    assert res["fallback_used"] is True
    assert res["current_bilan_field"] == "appel_lance"
    assert "141" in res["instruction_short"]


def test_french_article_la_not_classified_as_no():
    from fallback import classify_reply_fallback

    assert classify_reply_fallback("la personne respire").reply_kind != "non"
    assert classify_reply_fallback("la").reply_kind == "non"
    assert classify_reply_fallback("la walo ma b9ach").reply_kind == "non"


def test_nlp_choking_conjugations_multilingual():
    from fallback import classify_scenario_fallback

    samples = [
        "kayn rajl kaytkhn9 shno ndir",
        "kantkhn9 3afak",
        "kitkhne9 b lmakla",
        "kayt5n9",
        "mkhnou9 ma ky9derch ytnefes",
        "ikhtina9",
        "كاين راجل كيتخنق شنو ندير",
        "كنختنق عفاك",
        "مخنوق",
        "اختناق",
        "il s'étouffe avec un morceau",
        "etouffement grave",
        "he is choking on food",
    ]
    for sample in samples:
        res = classify_scenario_fallback(sample)
        assert res.scenario_id == "etouffement_obstruction", f"Échec NLP pour: {sample} -> {res.scenario_id}"

    # Non-régression faux positifs (ex. 'dem' dans 'demande' ou 'دم' dans 'صدمه')
    assert classify_scenario_fallback("je demande de l'aide").scenario_id == "inconnu"
    assert classify_scenario_fallback("عنده صدمة نفسية").scenario_id == "inconnu"


def test_llm_inconnu_rescued_by_nlp_root_classifier(monkeypatch):
    import graph

    monkeypatch.setattr(
        graph,
        "_call_ollama_json",
        lambda _prompt: {"scenario_id": "inconnu", "detected_language": "darija_latin", "confidence": 0.2},
    )
    state = {
        "session_id": "test-nlp-rescue",
        "user_message": "kayn rajl kaytkhn9 shno ndir",
        "language": "darija",
        "gps": {},
        "scenario_id": None,
        "bilan": ensure_started_event({}),
        "needs_reclassify": False,
        "fallback_used": False,
    }
    res = graph.classify_scenario_node(state)
    assert res["scenario_id"] == "etouffement_obstruction"


def test_general_arabic_and_arabizi_nlp_morphology():
    from fallback import classify_scenario_fallback

    assert classify_scenario_fallback("صدري ضارني").scenario_id == "malaise_douleur_thoracique"
    assert classify_scenario_fallback("صدرو كيضرو بزاف").scenario_id == "malaise_douleur_thoracique"
    assert classify_scenario_fallback("sedri darni").scenario_id == "malaise_douleur_thoracique"
    assert classify_scenario_fallback("douleur au coeur").scenario_id == "malaise_douleur_thoracique"
    assert classify_scenario_fallback("ma kaytnefes ch").scenario_id == "arret_cardiaque"
    assert classify_scenario_fallback("ghma 3lih").scenario_id == "inconscience_pls"
    assert classify_scenario_fallback("تحرقت بالماء الساخن").scenario_id == "brulure_grave"
    assert classify_scenario_fallback("m7rou9a").scenario_id == "brulure_grave"
    assert classify_scenario_fallback("راسي ضارني").scenario_id == "inconnu"
    assert classify_scenario_fallback("هو كيتنفس مزيان").scenario_id == "inconnu"
