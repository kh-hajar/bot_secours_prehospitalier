import json
import logging
import os
from typing import Any

import httpx
from langgraph.graph import END, START, StateGraph
from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchValue

from bilan import build_bilan_summary, record_field_event, record_scenario_event
from fallback import classify_reply_fallback, classify_scenario_fallback
from protocols import get_step_payload, get_transitions
from rag.retriever import _embed_query, retrieve_rag_context
from schemas import ReplyClassification, ScenarioClassification, SessionState

logger = logging.getLogger(__name__)

OLLAMA_URL = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434")
QDRANT_URL = os.getenv("QDRANT_URL", "http://qdrant:6333")
LLM_MODEL = os.getenv("OLLAMA_LLM_MODEL") or os.getenv("LLM_MODEL", "qwen2.5:7b-instruct")
COLLECTION_NAME = os.getenv("QDRANT_COLLECTION", "fiches_reflexes")

_QDRANT_CLIENT: QdrantClient | None = None
_HTTP_CLIENT: httpx.Client | None = None


def get_qdrant_client() -> QdrantClient:
    global _QDRANT_CLIENT
    if _QDRANT_CLIENT is None:
        _QDRANT_CLIENT = QdrantClient(url=QDRANT_URL, timeout=3.0)
    return _QDRANT_CLIENT


def get_http_client() -> httpx.Client:
    global _HTTP_CLIENT
    if _HTTP_CLIENT is None:
        _HTTP_CLIENT = httpx.Client(timeout=httpx.Timeout(20.0, connect=2.5))
    return _HTTP_CLIENT

VALID_SCENARIOS = [
    "arret_cardiaque",
    "hemorragie_externe",
    "etouffement_obstruction",
    "inconscience_pls",
    "brulure_grave",
    "malaise_douleur_thoracique",
]

UI_MESSAGES = {
    "ask_scenario": {
        "fr": "Quel est le problème principal (arrêt cardiaque, saignement abondant, étouffement, inconscience, brûlure ou douleur thoracique) ?",
        "en": "What is the main emergency (cardiac arrest, heavy bleeding, choking, unconsciousness, burn, or chest pain)?",
        "ar": "ما هي الحالة الطارئة الرئيسية (توقف القلب، نزيف حاد، اختناق، فقدان الوعي، حرق، أو ألم في الصدر)؟",
        "darija": "شنو واقع بالضبط (توقف القلب، نزيف كثير، اختناق، فقدان الوعي، حرقة، ولا حريق فالصدر)؟",
    },
    "ask_describe": {
        "fr": "Décrivez brièvement ce qui se passe.",
        "en": "Briefly describe what is happening.",
        "ar": "صف باختصار ما يحدث.",
        "darija": "وصف ليا باختصار شنو واقع.",
    },
    "triage_clarify": {
        "fr": "Pour mieux vous orienter, précisez s'il y a d'autres signes : perte de connaissance, difficulté à parler/respirer, faiblesse d'un côté ou traumatisme ?",
        "en": "To guide you better, are there other symptoms: loss of consciousness, trouble speaking/breathing, weakness on one side, or trauma?",
        "ar": "لتوجيهك بشكل أفضل، هل هناك أعراض أخرى: فقدان الوعي، صعوبة في الكلام أو التنفس، ضعف في أحد الجانبين، أو صدمة؟",
        "darija": "باش نوجهك مزيان، واش كاين شي علامات أخرى: فقدان الوعي، صعوبة فالهضرة ولا التنفس، فشل فشي جهة، ولا ضربة؟",
    },
    "triage_no_info": {
        "fr": "Je n'ai pas de protocole spécifique pour cette situation. S'il s'agit d'une urgence vitale, choisissez l'un des 6 cas ci-dessous ou appelez le 141 / 15.",
        "en": "I do not have a specific protocol for this situation. If it is an emergency, choose one of the 6 cases below or call 141 / 15.",
        "ar": "ليس لدي بروتوكول محدد لهذه الحالة. إذا كانت حالة طارئة، اختر إحدى الحالات الست أدناه أو اتصل بـ 141 / 15.",
        "darija": "ما عنديش بروتوكول خاص بهاد الحالة. إلا كانت حالة مستعجلة، ختار وحدة من الحالات الستة لتحت ولا عيّط لـ 141 / 15.",
    },
    "protocol_done": {
        "fr": "Protocole terminé pour cette séquence. Maintenez l'aide et restez en ligne avec le 141 ou le 15.",
        "en": "Protocol completed for this sequence. Continue assisting and stay on the line with 141 or 15.",
        "ar": "انتهت خطوات هذا البروتوكول. استمر في المساعدة وابقَ على الخط مع 141 أو 15.",
        "darija": "سالاو الخطوات ديال هاد الحالة. كمل المساعدة وبقى فالخط مع 141 ولا 15.",
    },
    "ask_responders": {
        "fr": "Les secours sont-ils en route ou arrivés ?",
        "en": "Are emergency services on the way or on scene?",
        "ar": "هل الإسعاف في الطريق أو وصل؟",
        "darija": "واش الإسعاف فالطريق ولا وصلو؟",
    },
    "no_diagnosis_notice": {
        "fr": "Je ne peux pas poser de diagnostic sur la cause médicale. Appliquez d'abord le geste de secours ci-dessous et signalez-le au médecin du 141.",
        "en": "I cannot diagnose the medical cause. Follow the first-aid step below first and report it to the 141 emergency doctor.",
        "ar": "لا أستطيع تشخيص السبب الطبي. طبّق خطوة الإسعاف أدناه أولاً وأبلغ طبيب الطوارئ على 141.",
        "darija": "ما نقدرش نشخّص السبب الطبي. دير أولاً حركة الإسعاف اللي لتحت وقولها للطبيب ديال 141.",
    },
    "switch_to_pls": {
        "fr": "La personne respire normalement : passage au protocole Position Latérale de Sécurité (PLS).",
        "en": "The person is breathing normally: switching to the recovery position protocol.",
        "ar": "الشخص يتنفس بشكل طبيعي: الانتقال إلى بروتوكول وضعية الإفاقة الجانبية (PLS).",
        "darija": "الشخص كيتنفس مزيان: غادي ندوزو لبروتوكول وضعية الأمان (PLS).",
    },
    "switch_to_cardiac_arrest": {
        "fr": "Respiration absente ou anormale : bascule immédiate vers le protocole Arrêt cardiaque.",
        "en": "No normal breathing: switching immediately to the Cardiac Arrest protocol.",
        "ar": "لا يوجد تنفس طبيعي: الانتقال الفوري إلى بروتوكول توقف القلب.",
        "darija": "ما كيتنفسش مزيان: غادي ندوزو دابا لبروتوكول توقف القلب.",
    },
    "partial_obstruction": {
        "fr": "Obstruction partielle : encouragez la personne à tousser sans taper dans le dos, et surveillez sa respiration. Appelez le 141 ou le 15 si son état s'aggrave.",
        "en": "Partial obstruction: encourage the person to keep coughing without giving back blows, and monitor breathing. Call 141 or 15 if it worsens.",
        "ar": "انسداد جزئي: شجّع الشخص على السعال دون ضربه على الظهر، وراقب تنفسه. اتصل بـ 141 أو 15 إذا ساءت حالته.",
        "darija": "اختناق خفيف: خليه يكحب بلا ما تضربو فالظهر، وبقى مراقب التنفس ديالو. عيّط لـ 141 ولا 15 إلا تزيرت الحالة.",
    },
    "obstruction_cleared": {
        "fr": "L'obstruction est levée : inutile de faire les compressions abdominales. Surveillez la respiration et demandez un avis médical au 141 ou 15.",
        "en": "The airway is clear: no abdominal thrusts are needed. Monitor breathing and seek medical advice from 141 or 15.",
        "ar": "تم فتح مجرى الهواء: لا حاجة للضغطات البطنية. راقب التنفس واطلب استشارة طبية عبر 141 أو 15.",
        "darija": "تفتح مجرى التنفس: ما كاين لاش تدير الضغطات فالكرش. بقى مراقب التنفس وسول الطبيب فـ 141 ولا 15.",
    },
}


def _normalize_display_lang(lang: str) -> str:
    if lang == "darija_latin":
        return "darija"
    if lang in {"fr", "en", "ar", "darija"}:
        return lang
    return "fr"


def _call_ollama_json(prompt: str) -> dict[str, Any]:
    client = get_http_client()
    resp = client.post(
        f"{OLLAMA_URL}/api/generate",
        json={
            "model": LLM_MODEL,
            "prompt": prompt,
            "format": "json",
            "stream": False,
            "keep_alive": "15m",
            "options": {"temperature": 0.0, "num_predict": 120},
        },
    )
    resp.raise_for_status()
    raw_text = resp.json().get("response", "{}")
    return json.loads(raw_text)


def _call_ollama_text(prompt: str, max_tokens: int = 180) -> str:
    client = get_http_client()
    resp = client.post(
        f"{OLLAMA_URL}/api/generate",
        json={
            "model": LLM_MODEL,
            "prompt": prompt,
            "stream": False,
            "keep_alive": "15m",
            "options": {"temperature": 0.1, "num_predict": max_tokens},
        },
    )
    resp.raise_for_status()
    return (resp.json().get("response") or "").strip()


def _format_rag_answer(query: str, citations: list[dict[str, Any]], lang: str, use_llm: bool) -> str | None:
    """Synthétise une réponse strictement ancrée (grounded) dans les chunks web récupérés."""
    if not citations:
        return None
    top = citations[0]
    src_label = top.get("source", "Documentation officielle")

    if use_llm:
        lang_name = {"fr": "français", "en": "English", "ar": "العربية", "darija": "الدارجة المغربية"}.get(lang, "français")
        context_block = "\n\n".join(
            f"[Source {i + 1}: {c.get('source', '')} | {c.get('url', '')}]\n{c.get('text', '')}"
            for i, c in enumerate(citations[:3])
        )
        prompt = (
            f"Tu es un assistant de premiers secours STRICTEMENT ancré dans les extraits officiels ci-dessous (RAG).\n"
            f"Règles impératives :\n"
            f"- Réponds UNIQUEMENT à partir des extraits fournis, sans inventer ni poser de diagnostic médical.\n"
            f"- Réponds en {lang_name}, en 2 ou 3 phrases courtes, claires et immédiatement actionnables.\n"
            f"- Mentionne la source officielle entre parenthèses à la fin.\n\n"
            f"Extraits officiels :\n{context_block}\n\n"
            f"Question utilisateur : {query}\n\n"
            f"Réponse :"
        )
        try:
            answer = _call_ollama_text(prompt, max_tokens=180)
            if answer:
                return answer
        except Exception:
            logger.debug("Synthèse RAG via Ollama indisponible — retour direct de l'extrait officiel")

    snippet = (top.get("text") or "").strip()
    if len(snippet) > 420:
        snippet = snippet[:417].rsplit(" ", 1)[0] + "..."
    return f"{snippet} ({src_label})" if snippet else None


def _build_citation_payload(citations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "source": c.get("source"),
            "authority": c.get("authority"),
            "url": c.get("url"),
            "title": c.get("title"),
            "score": c.get("score"),
            "chunk_index": c.get("chunk_index"),
            "total_chunks": c.get("total_chunks"),
            "source_type": c.get("source_type"),
            "excerpt": (c.get("text") or "")[:240],
        }
        for c in citations
    ]


def language_node(state: SessionState) -> dict[str, Any]:
    """Nœud dédié à la détection ou au changement explicite de langue."""
    msg = (state.get("user_message") or "").strip().lower()
    explicit_map = {
        "arabe": "ar", "arabic": "ar", "بالعربية": "ar", "العربية": "ar",
        "darija": "darija", "بالدارجة": "darija", "الدارجة": "darija",
        "anglais": "en", "english": "en", "انجليزية": "en",
        "français": "fr", "francais": "fr", "french": "fr", "فرنسية": "fr",
    }
    if any(k in msg for k in ("parle en", "continue en", "switch to", "change language", "هضر ب", "تكلم ب", "كمل ب")):
        for kw, code in explicit_map.items():
            if kw in msg:
                return {"language": code}
    return {"language": _normalize_display_lang(state.get("language", "fr"))}


def classify_scenario_node(state: SessionState) -> dict[str, Any]:
    msg = state["user_message"]
    prompt = f"""Tu es un classificateur d'urgence pré-hospitalière multilingue.
Tu comprends parfaitement : Français (fr), Anglais (en), Arabe standard (ar), Darija en lettres arabes (darija), et Darija en lettres latines / Arabizi avec chiffres 3/7/9 et mélange français (darija_latin).

Exemples Arabizi / Darija :
- "kayn dem bezaf mn yedo" -> hemorragie_externe (darija_latin)
- "t7re9 b lma tayb" -> brulure_grave (darija_latin)
- "7sel lih chi haja f 7el9o may9derch ytnefes" -> etouffement_obstruction (darija_latin)
- "kayn rajl kaytkhn9 shno ndir" / "kantkhn9" / "kitkhne9" / "mkhnou9" / "ikhtina9" -> etouffement_obstruction (darija_latin)
- "ta7 o ma b9ach ki jawb" -> inconscience_pls (darija_latin)
- "9albo w9ef / ma kitnefes-ch" -> arret_cardiaque (darija_latin)
- "3endo 7ri9 f sedro" -> malaise_douleur_thoracique (darija_latin)

Choisis UN seul scenario_id parmi :
{", ".join(VALID_SCENARIOS)}, ou "inconnu".
Détecte aussi detected_language parmi : "fr", "en", "ar", "darija", "darija_latin".

Message utilisateur : "{msg}"

Réponds UNIQUEMENT avec un JSON valide :
{{"scenario_id": "...", "detected_language": "...", "confidence": 0.0}}
"""
    fallback_used = bool(state.get("fallback_used")) if state.get("needs_reclassify") else False
    try:
        parsed = ScenarioClassification.model_validate(_call_ollama_json(prompt))
    except Exception:
        logger.exception(
            "Erreur lors de la classification du scénario via Ollama (modèle=%s) — fallback mots-clés",
            LLM_MODEL,
        )
        parsed = classify_scenario_fallback(msg)
        fallback_used = True

    display_lang = _normalize_display_lang(state.get("language") or parsed.detected_language)

    # Si le LLM renvoie "inconnu" (ex. Arabizi/conjugaison darija comme "kaytkhn9", "kantkhn9", fautes de frappe),
    # on tente d'abord notre classificateur NLP déterministe par racines morphologiques.
    if parsed.scenario_id == "inconnu" and not fallback_used:
        nlp_match = classify_scenario_fallback(msg)
        if nlp_match.scenario_id != "inconnu":
            parsed = nlp_match
            logger.info(
                "LLM a renvoyé 'inconnu' pour '%s' — secouru par classificateur NLP racine -> %s",
                msg[:80],
                parsed.scenario_id,
            )

    if parsed.scenario_id == "inconnu" and not fallback_used:
        # Tentative de recherche sémantique dans Qdrant (bge-m3) avant de demander une précision
        try:
            q_client = get_qdrant_client()
            if q_client.collection_exists(COLLECTION_NAME):
                vec = _embed_query(msg)
                hits = q_client.query_points(
                    collection_name=COLLECTION_NAME,
                    query=vec,
                    limit=1,
                    with_payload=True,
                ).points
                if hits and (hits[0].score or 0.0) >= 0.45:
                    hit_scenario = (hits[0].payload or {}).get("scenario_id")
                    if hit_scenario in VALID_SCENARIOS:
                        parsed.scenario_id = hit_scenario
        except Exception:
            logger.debug("Recherche sémantique Qdrant indisponible pour le triage initial")

    if parsed.scenario_id == "inconnu":
        # RAG réel : recherche les top-3 passages dans les sources web officielles indexées dans Qdrant
        citations = retrieve_rag_context(
            query=msg,
            scenario_id=None,
            lang=display_lang,
            top_k=3,
            qdrant_client=get_qdrant_client() if not fallback_used else None,
            use_vector=not fallback_used,
        )
        rag_answer = _format_rag_answer(msg, citations, display_lang, use_llm=not fallback_used)
        if rag_answer:
            return {
                "language": display_lang,
                "scenario_id": None,
                "scenario_title": None,
                "current_step": 1,
                "current_bilan_field": None,
                "instruction_short": rag_answer,
                "check_question": UI_MESSAGES["ask_scenario"][display_lang],
                "guardrail_notice": None,
                "rag_citations": _build_citation_payload(citations),
                "is_completed": False,
                "needs_reclassify": False,
                "fallback_used": fallback_used,
            }

        ambiguous_markers = (
            "tete", "tête", "vertige", "tomb", "tombe", "malaise", "respire", "conscien",
            "headache", "dizzy", "fell", "collapsed", "rassi", "doukha", "ta7", "sakhfan",
            "صداع", "دوخة", "سقط", "أغمي", "يتنفس",
        )
        is_ambiguous = any(m in msg.lower() for m in ambiguous_markers)
        return {
            "language": display_lang,
            "scenario_id": None,
            "scenario_title": None,
            "current_step": 1,
            "current_bilan_field": None,
            "instruction_short": UI_MESSAGES["triage_clarify"][display_lang] if is_ambiguous else UI_MESSAGES["triage_no_info"][display_lang],
            "check_question": UI_MESSAGES["ask_scenario"][display_lang],
            "guardrail_notice": None,
            "rag_citations": [],
            "is_completed": False,
            "needs_reclassify": False,
            "fallback_used": fallback_used,
        }

    # Conserve les données déjà collectées (ex. previous_scenarios, gps, etc.)
    merged_bilan = dict(state.get("bilan") or {})
    merged_bilan["scenario_id"] = parsed.scenario_id
    record_scenario_event(merged_bilan)

    return {
        "language": display_lang,
        "scenario_id": parsed.scenario_id,
        "current_step": 1,
        "current_transitions": {},
        "bilan": merged_bilan,
        "guardrail_notice": None,
        "is_completed": False,
        "needs_reclassify": False,
        "fallback_used": fallback_used,
    }



def classify_reply_and_advance_node(state: SessionState) -> dict[str, Any]:
    msg = state["user_message"]
    current_step = state.get("current_step", 1)
    bilan = dict(state.get("bilan") or {})
    bilan_field = state.get("current_bilan_field") or f"step_{current_step}_reply"

    prompt = f"""Tu classes la réponse d'un témoin en urgence médicale (FR, EN, AR, Darija arabe, Darija latine / Arabizi avec 3/7/9).

Valeurs possibles pour reply_kind :
- "oui" : confirmation (ex: oui, yes, نعم, أيوه, اه, ah, iyeh, drtha, c'est fait, il respire)
- "non" : négation (ex: non, no, لا, لالا, la, walo, ma kaynch, il ne parle pas)
- "suivant" : passer à la suite (ex: suivant, next, التالي, زيد, kmmel)
- "repeter" : répéter la consigne (ex: répète, repeat, عاود, 3awed, ma fhemtch)
- "question_hors_protocole" : l'utilisateur pose une question sur la cause ou demande un avis médical au lieu de répondre (ex: "pourquoi ça lui est arrivé ?", "3lash w9a3 lo ca", "chno ssbab", "why did this happen?")
- "changer_scenario" : l'utilisateur conteste ou corrige le scénario en cours, ou signale un autre problème d'urgence principal (ex: "non c'est pas une brûlure, c'est son cœur", "je me suis trompé, il s'étouffe", "actually he's bleeding heavily", "لا ماشي حرقة راه قلبو", "la machi hadchi, rah tay7 w ma kitnefes-ch")
- "changer_langue" : l'utilisateur demande à changer de langue (ex: "parle en arabe", "continue en anglais", "هضر بالدارجة", "switch to french") — renseigne alors target_language ("fr", "en", "ar", "darija", "darija_latin")
- "autre" : autre information utile

Détecte aussi detected_language parmi : "fr", "en", "ar", "darija", "darija_latin".

Scénario en cours : "{state.get("scenario_title") or state.get("scenario_id") or ""}"
Question posée : "{state.get("check_question", "")}"
Réponse utilisateur : "{msg}"

Réponds UNIQUEMENT avec un JSON valide :
{{"reply_kind": "...", "detected_language": "...", "target_language": null, "extracted_value": "..."}}
"""
    fallback_used = False
    norm_msg = msg.strip().lower()
    if norm_msg in {"oui", "non", "repeter"}:
        parsed = ReplyClassification(
            reply_kind=norm_msg,
            detected_language=state.get("language", "fr"),
            extracted_value=norm_msg,
        )
    else:
        try:
            parsed = ReplyClassification.model_validate(_call_ollama_json(prompt))
        except Exception:
            logger.exception(
                "Erreur lors de la classification de réponse via Ollama (modèle=%s) — fallback mots-clés",
                LLM_MODEL,
            )
            parsed = classify_reply_fallback(msg)
            fallback_used = True

    display_lang = _normalize_display_lang(state.get("language") or parsed.detected_language)

    # Si l'utilisateur conteste le cas en cours ("non c'est pas une brûlure, c'est son cœur"),
    # on garde bilan/gps/session_id et on archive l'ancien scénario avant de reclassifier.
    if parsed.reply_kind == "changer_scenario":
        previous_scenarios = list(bilan.get("previous_scenarios") or [])
        if state.get("scenario_id"):
            previous_scenarios.append(
                {
                    "scenario_id": state["scenario_id"],
                    "stopped_at_step": current_step,
                }
            )
        bilan["previous_scenarios"] = previous_scenarios
        bilan.pop("scenario_id", None)
        return {
            "language": display_lang,
            "scenario_id": None,          # seul le protocole actif est libéré pour reclassification
            "scenario_title": None,
            "current_step": 1,
            "current_bilan_field": None,
            "current_transitions": {},
            "bilan": bilan,               # mémoire conservée
            "guardrail_notice": None,
            "is_completed": False,
            "needs_reclassify": True,
            "fallback_used": fallback_used,
        }

    # Si l'utilisateur pose une question comme "3lash w9a3 lo ca", on ne saute PAS l'étape !
    # On interroge le RAG sur les sources web officielles (Qdrant + cache web + fallback local).
    if parsed.reply_kind == "question_hors_protocole":
        citations = retrieve_rag_context(
            query=msg,
            scenario_id=state.get("scenario_id"),
            lang=display_lang,
            top_k=3,
            qdrant_client=get_qdrant_client() if not fallback_used else None,
            use_vector=not fallback_used,
        )
        notice = _format_rag_answer(msg, citations, display_lang, use_llm=not fallback_used) or UI_MESSAGES["no_diagnosis_notice"][display_lang]
        return {
            "language": display_lang,
            "current_step": current_step,
            "bilan": bilan,
            "guardrail_notice": notice,
            "rag_citations": _build_citation_payload(citations),
            "needs_reclassify": False,
            "fallback_used": fallback_used,
        }

    if parsed.reply_kind == "repeter":
        return {
            "language": display_lang,
            "current_step": current_step,
            "bilan": bilan,
            "guardrail_notice": None,
            "needs_reclassify": False,
            "fallback_used": fallback_used,
        }

    # Si le protocole est déjà terminé, on enregistre le suivi sans incrémenter l'étape à l'infini
    if state.get("is_completed"):
        val = parsed.reply_kind if parsed.reply_kind in {"oui", "non"} else msg
        bilan["secours_en_route"] = val
        record_field_event(bilan, "secours_en_route", val)
        return {
            "language": display_lang,
            "current_step": current_step,
            "bilan": bilan,
            "instruction_short": UI_MESSAGES["protocol_done"][display_lang],
            "check_question": UI_MESSAGES["ask_responders"][display_lang],
            "guardrail_notice": None,
            "is_completed": True,
            "needs_reclassify": False,
            "fallback_used": fallback_used,
        }

    # Enregistre la réponse dans le vrai champ médical du bilan + horodatage
    recorded_val = parsed.reply_kind if parsed.reply_kind in {"oui", "non"} else msg
    bilan[bilan_field] = recorded_val
    record_field_event(bilan, bilan_field, recorded_val)

    # Transitions conditionnelles pilotées par les données (fiches_reflexes.json / Qdrant)
    transitions = state.get("current_transitions") or get_transitions(state.get("scenario_id"), current_step)
    rule: dict[str, Any] | None = None
    if parsed.reply_kind == "oui":
        rule = transitions.get("on_yes")
    elif parsed.reply_kind == "non":
        rule = transitions.get("on_no")

    if isinstance(rule, dict):
        notice_key = rule.get("notice_key")
        if rule.get("complete"):
            return {
                "language": display_lang,
                "current_step": current_step,
                "current_transitions": {},
                "bilan": bilan,
                "instruction_short": UI_MESSAGES.get(notice_key, UI_MESSAGES["protocol_done"])[display_lang],
                "check_question": UI_MESSAGES["ask_responders"][display_lang],
                "guardrail_notice": None,
                "is_completed": True,
                "needs_reclassify": False,
                "fallback_used": fallback_used,
            }
        target_scenario = rule.get("switch_scenario")
        if target_scenario:
            previous_scenarios = list(bilan.get("previous_scenarios") or [])
            if state.get("scenario_id"):
                previous_scenarios.append(
                    {
                        "scenario_id": state["scenario_id"],
                        "stopped_at_step": current_step,
                        "reason": f"transition:{bilan_field}={parsed.reply_kind}",
                    }
                )
            bilan["previous_scenarios"] = previous_scenarios
            bilan["scenario_id"] = target_scenario
            record_scenario_event(bilan)
            return {
                "language": display_lang,
                "scenario_id": target_scenario,
                "scenario_title": None,
                "current_step": int(rule.get("step", 1)),
                "current_transitions": {},
                "bilan": bilan,
                "guardrail_notice": UI_MESSAGES[notice_key][display_lang] if notice_key in UI_MESSAGES else None,
                "is_completed": False,
                "needs_reclassify": False,
                "fallback_used": fallback_used,
            }

    return {
        "language": display_lang,
        "current_step": current_step + 1,
        "bilan": bilan,
        "guardrail_notice": None,
        "needs_reclassify": False,
        "fallback_used": fallback_used,
    }




def retrieve_step_rag_node(state: SessionState) -> dict[str, Any]:
    scenario_id = state.get("scenario_id")
    if not scenario_id:
        return {"bilan_summary": build_bilan_summary(state)}

    # Si déjà clôturé (ex. par une transition ou un suivi post-clôture), on conserve l'état final
    if state.get("is_completed"):
        return {"bilan_summary": build_bilan_summary(state)}

    lang = _normalize_display_lang(state.get("language", "fr"))
    step_order = state.get("current_step", 1)
    payload: dict[str, Any] | None = None
    qdrant_fallback = False

    try:
        client = get_qdrant_client()
        scroll_filter = Filter(
            must=[
                FieldCondition(key="scenario_id", match=MatchValue(value=scenario_id)),
                FieldCondition(key="step_order", match=MatchValue(value=step_order)),
            ]
        )
        records, _ = client.scroll(
            collection_name=COLLECTION_NAME,
            scroll_filter=scroll_filter,
            limit=1,
            with_payload=True,
        )
        if records:
            payload = records[0].payload or {}
    except Exception:
        logger.exception("Erreur Qdrant lors de la lecture de %s:%s — fallback JSON local", scenario_id, step_order)
        qdrant_fallback = True

    if not payload:
        local_payload = get_step_payload(scenario_id, step_order)
        if local_payload:
            if not qdrant_fallback:
                logger.warning("Étape %s:%s absente de Qdrant — fallback JSON local", scenario_id, step_order)
            payload = local_payload
            qdrant_fallback = True

    fallback_used = bool(state.get("fallback_used") or qdrant_fallback)

    if not payload:
        return {
            "is_completed": True,
            "current_transitions": {},
            "instruction_short": UI_MESSAGES["protocol_done"][lang],
            "check_question": UI_MESSAGES["ask_responders"][lang],
            "bilan_summary": build_bilan_summary(state),
            "fallback_used": fallback_used,
        }

    title_dict = payload.get("scenario_title", {})
    instr_dict = payload.get("instruction_short", {})
    check_dict = payload.get("check_question", {})
    transitions = payload.get("transitions") or get_transitions(scenario_id, step_order)

    scenario_title = title_dict.get(lang, title_dict.get("fr", ""))
    next_state = {**state, "scenario_title": scenario_title}

    return {
        "scenario_title": scenario_title,
        "current_bilan_field": payload.get("bilan_field"),
        "current_transitions": transitions,
        "instruction_short": instr_dict.get(lang, instr_dict.get("fr", "")),
        "check_question": check_dict.get(lang, check_dict.get("fr", "")),
        "is_completed": False,
        "bilan_summary": build_bilan_summary(next_state),
        "fallback_used": fallback_used,
    }


def route_after_entry(state: SessionState) -> str:
    # Re-route vers classify_scenario dès qu'il n'y a plus de scénario actif ou qu'une correction a été détectée
    if state.get("needs_reclassify") or not state.get("scenario_id"):
        return "classify_scenario"
    return "classify_reply"



def route_after_reply(state: SessionState) -> str:
    if state.get("needs_reclassify"):
        return "classify_scenario"
    return "rag_step"


def route_after_scenario(state: SessionState) -> str:
    if state.get("scenario_id"):
        return "rag_step"
    return END


def build_emergency_graph():
    builder = StateGraph(SessionState)

    builder.add_node("language_node", language_node)
    builder.add_node("classify_scenario", classify_scenario_node)
    builder.add_node("classify_reply", classify_reply_and_advance_node)
    builder.add_node("rag_step", retrieve_step_rag_node)

    builder.add_edge(START, "language_node")
    builder.add_conditional_edges("language_node", route_after_entry)
    builder.add_conditional_edges("classify_scenario", route_after_scenario)
    builder.add_conditional_edges("classify_reply", route_after_reply)
    builder.add_edge("rag_step", END)

    return builder.compile()