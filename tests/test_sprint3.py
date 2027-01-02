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
    low = res["text"].lower()
    assert any(term in low for term in ("beurre", "corps gras", "eau", "15"))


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


def test_web_rag_html_cleaner_and_chunker():
    from rag.web_loader import chunk_text, extract_clean_text

    html = """
    <html>
      <head><title>Croix-Rouge Brûlure</title><script>var x = 1;</script></head>
      <body>
        <nav>Menu principal accueil dons contact</nav>
        <main>
          <h1>Conduite à tenir en cas de brûlure</h1>
          <p>En cas de brûlure thermique, il faut arroser immédiatement la zone touchée à l'eau tempérée entre 15 et 25 degrés pendant au moins 15 minutes.</p>
          <p>Ne percez jamais les cloques et n'appliquez aucun corps gras comme du beurre ou de l'huile. Appelez le 141 ou le 15 si la brûlure est étendue ou profonde.</p>
        </main>
        <footer>Politique de confidentialité et cookies — Tous droits réservés</footer>
      </body>
    </html>
    """
    title, clean = extract_clean_text(html)
    assert title == "Croix-Rouge Brûlure"
    assert "eau tempérée" in clean
    assert "var x = 1" not in clean
    assert "Menu principal" not in clean
    assert "cookies" not in clean.lower()

    long_text = "\n".join([f"Phrase officielle numéro {i} sur les gestes de premiers secours et la sécurité." for i in range(25)])
    chunks = chunk_text(long_text, chunk_size=300, chunk_overlap=80)
    assert len(chunks) >= 4
    # Vérifie le recouvrement réel entre deux chunks consécutifs
    assert any(word in chunks[1] for word in chunks[0].split()[-8:] if len(word) > 4)


def test_rag_context_uses_web_cache_fallback(tmp_path: Path, monkeypatch):
    from rag import retriever
    from rag.web_loader import save_web_chunks_cache

    cache_file = tmp_path / "web_chunks_cache.json"
    save_web_chunks_cache(
        [
            {
                "chunk_id": "web:crf_brulure:0",
                "doc_id": "crf_brulure",
                "source": "Croix-Rouge française — Brûlure",
                "authority": "Croix-Rouge française",
                "url": "https://www.croix-rouge.fr/les-gestes-de-premiers-secours/que-faire-en-cas-de-brulure",
                "title": "Brûlure",
                "scenario_id": "brulure_grave",
                "language": "fr",
                "chunk_index": 0,
                "total_chunks": 1,
                "text": "Arrosez la brûlure à l'eau tempérée pendant 15 minutes sans appliquer de glace.",
                "source_type": "web",
            }
        ],
        path=cache_file,
    )
    monkeypatch.setenv("WEB_CHUNKS_CACHE_PATH", str(cache_file))
    hits = retriever.retrieve_rag_context(
        query="eau tempérée brûlure",
        scenario_id="brulure_grave",
        lang="fr",
        use_vector=False,
    )
    assert len(hits) >= 1
    assert hits[0]["source_type"] == "web"
    assert hits[0]["url"].startswith("https://www.croix-rouge.fr/")
