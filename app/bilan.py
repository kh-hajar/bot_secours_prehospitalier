from datetime import datetime, timezone
from typing import Any

from protocols import get_protocol

FIELD_LABELS: dict[str, dict[str, str]] = {
    "appel_lance": {"fr": "Appel secours (141/15)", "en": "Emergency call (141/15)", "ar": "الاتصال بالإسعاف", "darija": "عيّطنا للإسعاف"},
    "conscience": {"fr": "Conscience / réaction", "en": "Consciousness", "ar": "الوعي والاستجابة", "darija": "الوعي"},
    "respiration": {"fr": "Respiration normale", "en": "Normal breathing", "ar": "التنفس الطبيعي", "darija": "التنفس"},
    "rcp_demarree": {"fr": "Compressions thoraciques (RCP)", "en": "Chest compressions (CPR)", "ar": "الضغطات الصدرية (RCP)", "darija": "الضغط على الصدر"},
    "compression_active": {"fr": "Compression sur la plaie", "en": "Direct pressure", "ar": "الضغط على الجرح", "darija": "الضغط على الجرحة"},
    "saignement_controle": {"fr": "Saignement diminué/contrôlé", "en": "Bleeding controlled", "ar": "تحسن النزيف", "darija": "النزيف نقص"},
    "peut_parler_ou_tousser": {"fr": "Peut parler ou tousser", "en": "Can speak or cough", "ar": "يستطيع الكلام/السعال", "darija": "كيقدر يهضر/يكحب"},
    "objet_expulse": {"fr": "Obstruction levée", "en": "Obstruction cleared", "ar": "زال الانسداد", "darija": "خرجات الحاجة"},
    "compressions_effectuees": {"fr": "Compressions effectuées", "en": "Thrusts performed", "ar": "الضغطات البطنية/الصدرية", "darija": "الضغطات تدارت"},
    "pls_realisee": {"fr": "Position latérale (PLS)", "en": "Recovery position", "ar": "وضعية الإفاقة (PLS)", "darija": "وضعية الأمان (PLS)"},
    "refroidissement_eau": {"fr": "Refroidissement à l'eau", "en": "Water cooling", "ar": "التبريد بالماء", "darija": "التبريد بالماء"},
    "vetements_retires": {"fr": "Zone protégée sans produit", "en": "Area protected", "ar": "حماية المنطقة المحروقة", "darija": "البلاصة محمية"},
    "position_repos": {"fr": "Position de repos", "en": "Resting position", "ar": "وضعية الراحة", "darija": "وضعية الراحة"},
    "secours_en_route": {"fr": "Secours en route / arrivés", "en": "Responders on the way", "ar": "الإسعاف في الطريق", "darija": "الإسعاف فالطريق"},
}

SUMMARY_HEADERS: dict[str, dict[str, str]] = {
    "fr": {
        "title": "BILAN SECOURISTE (141 / 15)",
        "scenario": "Situation",
        "priority": "Priorité",
        "location": "Localisation",
        "landmark": "Repère",
        "started": "Début",
        "call_time": "Appel lancé",
        "rcp_time": "RCP démarrée",
        "previous": "Scénarios précédents",
        "none": "Aucune information collectée pour le moment.",
    },
    "en": {
        "title": "FIRST-AID SUMMARY (141 / 15)",
        "scenario": "Situation",
        "priority": "Priority",
        "location": "Location",
        "landmark": "Landmark",
        "started": "Started",
        "call_time": "Call made",
        "rcp_time": "CPR started",
        "previous": "Previous scenarios",
        "none": "No information collected yet.",
    },
    "ar": {
        "title": "ملخص الإسعاف (141 / 15)",
        "scenario": "الحالة",
        "priority": "الأولوية",
        "location": "الموقع",
        "landmark": "علامة مميزة",
        "started": "البداية",
        "call_time": "وقت الاتصال",
        "rcp_time": "بداية الإنعاش",
        "previous": "الحالات السابقة",
        "none": "لم تُجمع أي معلومات بعد.",
    },
    "darija": {
        "title": "ملخص الإسعاف (141 / 15)",
        "scenario": "الحالة",
        "priority": "الأولوية",
        "location": "البلاصة",
        "landmark": "علامة قريبة",
        "started": "وقت البداية",
        "call_time": "وقت الاتصال",
        "rcp_time": "بداية الضغط على الصدر",
        "previous": "الحالات اللي دازو",
        "none": "مازال ما تجمعو حتى معلومات.",
    },
}

EVENT_FIELD_MAP = {
    "appel_lance": "call_started_at",
    "rcp_demarree": "rcp_started_at",
    "refroidissement_eau": "cooling_started_at",
    "pls_realisee": "pls_started_at",
}

IGNORED_SUMMARY_KEYS = {"scenario_id", "previous_scenarios", "events"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _format_hhmm(iso_ts: str | None) -> str | None:
    if not iso_ts:
        return None
    try:
        dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
        return dt.strftime("%H:%M UTC")
    except ValueError:
        return iso_ts


def ensure_started_event(bilan: dict[str, Any]) -> dict[str, Any]:
    events = dict(bilan.get("events") or {})
    now = _now_iso()
    events.setdefault("started_at", now)
    events["updated_at"] = now
    bilan["events"] = events
    return bilan


def record_scenario_event(bilan: dict[str, Any]) -> dict[str, Any]:
    ensure_started_event(bilan)
    bilan["events"]["scenario_started_at"] = _now_iso()
    return bilan


def record_field_event(bilan: dict[str, Any], field_name: str, value: Any) -> dict[str, Any]:
    ensure_started_event(bilan)
    event_key = EVENT_FIELD_MAP.get(field_name)
    if event_key and value == "oui":
        bilan["events"].setdefault(event_key, _now_iso())
    return bilan


def _display_lang(lang: str | None) -> str:
    if lang == "darija_latin":
        return "darija"
    if lang in SUMMARY_HEADERS:
        return lang
    return "fr"


def build_bilan_summary(state: dict[str, Any]) -> str:
    lang = _display_lang(state.get("language"))
    headers = SUMMARY_HEADERS[lang]
    bilan = state.get("bilan") or {}
    gps = state.get("gps") or {}
    events = bilan.get("events") or {}

    lines = [headers["title"]]

    scenario_id = state.get("scenario_id") or bilan.get("scenario_id")
    proto = get_protocol(scenario_id)
    scenario_title = state.get("scenario_title")
    if not scenario_title and proto:
        title_dict = proto.get("title", {})
        scenario_title = title_dict.get(lang, title_dict.get("fr", scenario_id))

    if scenario_title:
        lines.append(f"- {headers['scenario']}: {scenario_title}")
    if proto and proto.get("priorite"):
        lines.append(f"- {headers['priority']}: {proto['priorite']}")

    lat = gps.get("latitude")
    lon = gps.get("longitude")
    if lat is not None and lon is not None:
        acc = gps.get("accuracy_m")
        acc_str = f" (±{acc}m)" if acc is not None else ""
        lines.append(f"- {headers['location']}: {lat}, {lon}{acc_str}")
    if gps.get("landmark"):
        lines.append(f"- {headers['landmark']}: {gps['landmark']}")

    if events.get("started_at"):
        lines.append(f"- {headers['started']}: {_format_hhmm(events['started_at'])}")
    if events.get("call_started_at"):
        lines.append(f"- {headers['call_time']}: {_format_hhmm(events['call_started_at'])}")
    if events.get("rcp_started_at"):
        lines.append(f"- {headers['rcp_time']}: {_format_hhmm(events['rcp_started_at'])}")

    collected_lines: list[str] = []
    for key, val in bilan.items():
        if key in IGNORED_SUMMARY_KEYS or val in (None, ""):
            continue
        label = FIELD_LABELS.get(key, {}).get(lang, FIELD_LABELS.get(key, {}).get("fr", key))
        collected_lines.append(f"- {label}: {val}")

    prev = bilan.get("previous_scenarios") or []
    if prev:
        prev_str = ", ".join(
            f"{p.get('scenario_id')} (step {p.get('stopped_at_step')})"
            if lang == "en"
            else f"{p.get('scenario_id')} (étape {p.get('stopped_at_step')})"
            for p in prev
            if isinstance(p, dict)
        )
        if prev_str:
            collected_lines.append(f"- {headers['previous']}: {prev_str}")

    if collected_lines:
        lines.extend(collected_lines)
    elif not scenario_title:
        lines.append(headers["none"])

    return "\n".join(lines)


EVENT_LABELS: dict[str, dict[str, str]] = {
    "started_at": {"fr": "Session démarrée", "en": "Session started", "ar": "بدء الجلسة", "darija": "بدات الجلسة"},
    "scenario_started_at": {"fr": "Protocole activé", "en": "Protocol started", "ar": "تفعيل البروتوكول", "darija": "بدا البروتوكول"},
    "call_started_at": {"fr": "Appel 141 / 15 lancé", "en": "141 / 15 call placed", "ar": "الاتصال بـ 141 / 15", "darija": "عيّطنا لـ 141 / 15"},
    "rcp_started_at": {"fr": "Compressions RCP démarrées", "en": "CPR compressions started", "ar": "بدء الضغطات الصدرية", "darija": "بدا الضغط على الصدر"},
    "cooling_started_at": {"fr": "Refroidissement à l'eau démarré", "en": "Water cooling started", "ar": "بدء التبريد بالماء", "darija": "بدا التبريد بالماء"},
    "pls_started_at": {"fr": "Mise en PLS effectuée", "en": "Placed in recovery position", "ar": "وضع المصاب في PLS", "darija": "تحط فوضعية الأمان (PLS)"},
}

MONITORING_TIPS: dict[str, dict[str, list[str]]] = {
    "arret_cardiaque": {
        "fr": ["Poursuivez les compressions sans interruption jusqu'à l'arrivée du SAMU.", "Suivez les instructions vocales du DAE s'il est disponible."],
        "en": ["Continue chest compressions without interruption until EMS arrives.", "Follow AED voice prompts if available."],
        "ar": ["استمر في الضغطات الصدرية دون توقف حتى وصول الإسعاف.", "اتبع تعليمات جهاز إزالة الرجفان إن وجد."],
        "darija": ["كمّل الضغط على الصدر بلا ما تحبس حتى يوصل الإسعاف.", "تبع هضرة جهاز DAE إلا كان موجود."],
    },
    "hemorragie_externe": {
        "fr": ["Maintenez la pression continue sur la plaie sans retirer le linge.", "Couvrez la victime pour éviter qu'elle ne se refroidisse."],
        "en": ["Keep continuous pressure on the wound without removing the cloth.", "Keep the person warm while waiting."],
        "ar": ["حافظ على الضغط المستمر دون إزالة القماش.", "حافظ على دفء المصاب أثناء الانتظار."],
        "darija": ["بقى ضاغط على الجرحة بلا ما تحيد الثوب.", "غطي الشخص باش ما يبردش."],
    },
    "etouffement_obstruction": {
        "fr": ["Surveillez la respiration et la reprise d'une toux normale.", "Consultez un médecin (141/15) même si l'objet est sorti."],
        "en": ["Monitor breathing and normal coughing.", "Seek medical assessment (141/15) even if the object came out."],
        "ar": ["راقب التنفس والسعال الطبيعي.", "استشر طبيباً (141/15) حتى بعد خروج الجسم العالق."],
        "darija": ["بقى مراقب التنفس ديالو.", "سول الطبيب (141/15) واخا خرجات ديك الحاجة."],
    },
    "inconscience_pls": {
        "fr": ["Vérifiez la respiration toutes les minutes.", "Ne donnez rien à boire ni à manger."],
        "en": ["Check breathing every minute.", "Do not give food or drink."],
        "ar": ["تحقق من التنفس كل دقيقة.", "لا تعطه أي طعام أو شراب."],
        "darija": ["راقب التنفس كل دقيقة.", "ما تعطيه لا ما ياكل لا ما يشرب."],
    },
    "brulure_grave": {
        "fr": ["Poursuivez le refroidissement à l'eau tempérée (15 min au total).", "Ne percez aucune cloque et n'appliquez aucun corps gras."],
        "en": ["Continue lukewarm water cooling (15 min total).", "Do not pop blisters or apply creams."],
        "ar": ["واصل التبريد بالماء الفاتر لمدة 15 دقيقة.", "لا تثقب الفقاعات ولا تضع أي كريمات."],
        "darija": ["كمّل التبريد بالماء دافي لمدة 15 دقيقة.", "ما تثقبش النبالات وما تدهن بوالو."],
    },
    "malaise_douleur_thoracique": {
        "fr": ["Gardez la personne au repos strict sans aucun effort.", "Ne donnez rien à boire ni à manger sans avis du 141."],
        "en": ["Keep the person at strict rest with no effort.", "Give no food or drink without 141 medical advice."],
        "ar": ["أبقِ الشخص في راحة تامة دون أي مجهود.", "لا تعطه طعاماً أو شراباً دون إذن 141."],
        "darija": ["خلي الشخص مرتاح بلا حتى مجهود.", "ما تعطيه لا ماكل لا شراب بلا إذن 141."],
    },
}


def build_completion_details(state: dict[str, Any]) -> dict[str, Any]:
    lang = _display_lang(state.get("language"))
    bilan = state.get("bilan") or {}
    events = bilan.get("events") or {}

    timeline: list[dict[str, str]] = []
    for key in ("started_at", "scenario_started_at", "call_started_at", "rcp_started_at", "cooling_started_at", "pls_started_at"):
        ts = events.get(key)
        if ts:
            timeline.append(
                {
                    "time": _format_hhmm(ts) or ts,
                    "label": EVENT_LABELS.get(key, {}).get(lang, EVENT_LABELS.get(key, {}).get("fr", key)),
                }
            )

    scenario_id = state.get("scenario_id") or bilan.get("scenario_id")
    tips_pack = MONITORING_TIPS.get(scenario_id or "", {})
    monitoring_tips = tips_pack.get(lang, tips_pack.get("fr", []))

    return {
        "timeline": timeline,
        "monitoring_tips": monitoring_tips,
    }
