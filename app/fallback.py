import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache

from protocols import load_protocols
from schemas import ReplyClassification, ScenarioClassification

_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
_ARABIC_TOKEN_RE = re.compile(r"[\u0600-\u06FF]+")
_LATIN_TOKEN_RE = re.compile(r"[a-z0-9]+")
_ARABIC_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
_ARABIZI_DIGIT_WORD_RE = re.compile(r"\b(?:[a-z]+[3579][a-z0-9]*|[3579][a-z]+)\b")

_DARIJA_AR_MARKERS = (
    "شنو", "واش", "بزاف", "راه", "ماشي", "ديال", "فاش", "حريق", "سخفة", "حصلت", "كيتنفس",
    "كيتخنق", "كتخنق", "كنخنق", "كنختنق", "ندير", "كاين", "راجل", "عفاك", "عافاك",
    "ضارني", "ضارو", "كيضرني", "كيضرو", "دارني", "طاح", "سخفان", "حوايج", "بومبية",
)
_DARIJA_LATIN_MARKERS = (
    "kayn", "makaynch", "bezaf", "bzaf", "t7re9", "7sel", "7el9", "9alb", "kitnefes",
    "ma b9ach", "machi", "w9a3", "3lash", "3awed", "3endo", "7ri9", "sedro", "sedri",
    "tay7", "ta7", "dem", "iyeh", "walo", "kmmel", "drtha", "ma fhemtch", "wach",
    "chno", "shno", "khouya", "khti", "sakhfan", "skhef", "ghma", "3afak", "daba",
    "is3af", "tbib", "kaysil", "may9derch", "7er9a", "dyal", "dial", "rah", "raha",
    "chwiya", "safi", "ndir", "ndiro", "rajl", "rajel", "khn9", "khne9", "khnq",
    "ikhtina9", "khtinaq", "makhno9", "darni", "daro", "kayderni", "kaydero",
)
_EN_MARKERS = (
    "bleeding", "choking", "burn", "burned", "chest pain", "cardiac", "unconscious",
    "breathing", "help", "repeat", "next", "why did", "actually", "wrong",
    "suffocating", "suffocate", "pain", "chest", "fainted", "heart", "blood",
)

# ---------------------------------------------------------------------------
# 1. Normalisation multilingue, Stemming arabe/darija & Squelette Arabizi
# ---------------------------------------------------------------------------

_AR_PREFIXES = (
    "وال", "بال", "كال", "فال", "ولل", "لل", "ال",
    "كاي", "كي", "كا", "كن", "كت", "غادي", "غا", "يت", "تن", "نت",
    "ما", "و", "ف", "ب", "ل", "ك", "ت", "ي", "ن", "م",
)
_AR_SUFFIXES = ("كما", "هما", "ني", "نا", "كم", "هم", "هن", "ها", "ات", "ين", "ون", "ان", "ه", "و", "ي", "ت", "ش")

_LATIN_STOPWORDS = frozenset({
    "le", "la", "les", "un", "une", "des", "du", "de", "d", "l", "a", "au", "aux", "en", "et", "ou",
    "il", "elle", "ils", "elles", "je", "tu", "nous", "vous", "on", "me", "te", "se", "est", "sont",
    "que", "qui", "quoi", "ce", "ca", "c", "mon", "ma", "mes", "ton", "sa", "son", "ses", "dans",
    "sur", "avec", "pour", "par", "tres", "trop", "beaucoup", "the", "an", "is", "are", "was", "my",
    "his", "her", "in", "on", "to", "for", "of", "with", "what", "should", "do", "help", "me", "ai",
    "j", "suis", "pas", "plus", "ne", "n", "kayn", "kayna", "shno", "chno", "wach", "ndir", "ndiro",
    "rajl", "rajel", "mra", "weld", "bent", "wa7ed", "chi", "haja", "3afak", "daba", "b", "f", "w",
})

_AR_STOPWORDS = frozenset({
    "في", "من", "الي", "علي", "عن", "مع", "هو", "هي", "هم", "انا", "انت", "نحن", "هذا", "هذه",
    "كاين", "كاينه", "واحد", "راجل", "مرا", "شنو", "واش", "ندير", "نديرو", "عفاك", "عافاك", "دابا",
    "بزاف", "شويه", "غير", "فيه", "فيها", "ليه", "ليها", "ديال", "لي", "اللي", "راه", "راها", "يا",
})

_NEGATION_LATIN = frozenset({"ne", "pas", "plus", "sans", "no", "not", "never", "stopped", "ma", "makaynch", "machi", "walo", "bila", "bla"})
_NEGATION_AR = frozenset({"ما", "لا", "بدون", "بلا", "ليس", "مش", "ماشي", "توقف", "وقف"})

_ARABIZI_DIGRAPHS = (
    ("kh", "خ"), ("gh", "غ"), ("sh", "ش"), ("ch", "ش"),
    ("th", "ث"), ("dh", "ذ"), ("ph", "ف"), ("ou", "و"),
)
_ARABIZI_MAP = {
    "3": "ع", "7": "ح", "9": "ق", "5": "خ", "2": "ا", "8": "غ",
    "q": "ق", "k": "ك", "g": "ج", "j": "ج", "d": "د", "t": "ت",
    "r": "ر", "z": "ز", "s": "س", "f": "ف", "l": "ل", "m": "م",
    "n": "ن", "h": "ه", "w": "و", "b": "ب", "p": "ب", "v": "ف",
    "y": "ي", "c": "س", "x": "كس",
}

# Racines sémantiques canoniques (CONCEPTS, pas de phrases figées !)
_SCENARIO_AR_ROOTS: dict[str, frozenset[str]] = {
    "arret_cardiaque": frozenset({"قلب", "نبض", "توقف", "وقف", "نفس"}),
    "hemorragie_externe": frozenset({"نزف", "دم", "جرح", "سيل", "قطع"}),
    "etouffement_obstruction": frozenset({"خنق", "وحل", "حصل", "حلق", "شرق", "غص", "بلع", "سد"}),
    "inconscience_pls": frozenset({"وعي", "فقد", "غمي", "غم", "سخف", "جوب", "طاح", "طيح", "استجب"}),
    "brulure_grave": frozenset({"حرق", "عافي", "نار", "سخن", "طيب", "حمض", "ضو", "كهرب", "غلي"}),
    "malaise_douleur_thoracique": frozenset({"صدر", "وجع", "ضر", "الم", "ضيق", "جلط", "ذبح", "سخف", "وعك", "ضغط"}),
}

_SCENARIO_LATIN_STEMS: dict[str, tuple[str, ...]] = {
    "arret_cardiaque": ("cardiac", "arrest", "arret", "coeur", "heart", "pulse", "pouls", "respir", "breath", "reanim", "rcp", "cpr"),
    "hemorragie_externe": ("saign", "hemorrag", "hemorrhag", "sang", "blood", "bleed", "plaie", "wound", "coupur", "cut"),
    "etouffement_obstruction": ("etouf", "obstru", "chok", "suffoc", "strangl", "fausse route", "gorge", "throat", "aval", "swallow"),
    "inconscience_pls": ("inconscien", "unconscious", "evanou", "faint", "passed out", "pls", "connaissanc", "repond", "respond", "unrespons", "coma", "collaps"),
    "brulure_grave": ("brul", "burn", "scald", "incend", "acide", "acid", "chimiqu", "chemical", "electroc", "eau chaude", "bouillant", "hot water"),
    "malaise_douleur_thoracique": ("poitrin", "chest", "thorac", "thorax", "oppress", "infarct", "malaise", "crise cardia", "heart attack", "tightness"),
}

# Concepts Arabizi connus (racines consonantiques avec lettres latines pures sans chiffre, ex: sedri, qalb, nzif)
_ARABIZI_STRONG_HINTS = frozenset({
    "sedr", "sadr", "9alb", "qalb", "galb", "nzif", "nazif", "majrou", "jarh", "darni", "daro",
    "khn9", "khnq", "khne", "khna", "khtina", "mkhn", "makhn", "7el9", "7sel", "wa7l", "wa7el",
    "t7re", "7er9", "7or9", "m7ro", "3afya", "skhf", "sakhf", "ghma", "fa9d", "wa3y", "ta7",
    "jawb", "tnfs", "tnefs", "kaysil", "w9ef", "wqef", "7ri9", "dam", "dem", "wja3", "alam",
})


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _normalize_text(text: str) -> str:
    raw = _norm(text)
    if not raw:
        return ""
    raw = raw.replace("œ", "oe").replace("æ", "ae")
    decomposed = unicodedata.normalize("NFD", raw)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    stripped = _ARABIC_DIACRITICS_RE.sub("", stripped)
    stripped = re.sub(r"[أإآٱ]", "ا", stripped)
    stripped = stripped.replace("ة", "ه").replace("ى", "ي")
    stripped = re.sub(r"(.)\1{2,}", r"\1\1", stripped)
    return re.sub(r"\s+", " ", stripped).strip()


def _strip_arabic_root_candidates(token: str) -> set[str]:
    """Génère les radicaux probables d'un mot arabe/darija (stemmer léger + infixes)."""
    cands = {token}
    queue = [token]
    seen = {token}

    while queue:
        cur = queue.pop()
        if len(cur) <= 2:
            continue
        # Suppression des préfixes (jusqu'à 2 passes pour ex: وكيتخنق -> كيتخنق -> يتخنق -> تخنق -> خنق)
        for p in _AR_PREFIXES:
            if cur.startswith(p) and len(cur) - len(p) >= 2:
                nxt = cur[len(p):]
                if nxt not in seen:
                    seen.add(nxt)
                    cands.add(nxt)
                    if len(cands) < 28:
                        queue.append(nxt)
        # Suppression des suffixes (ex: صدري -> صدر, ضارني -> ضار, تحرقت -> تحرق)
        for s in _AR_SUFFIXES:
            if cur.endswith(s) and len(cur) - len(s) >= 2:
                nxt = cur[:-len(s)]
                if nxt not in seen:
                    seen.add(nxt)
                    cands.add(nxt)
                    if len(cands) < 28:
                        queue.append(nxt)
        # Forme VIII / افتعل (ex: اختناق -> خناق -> خنق, اختنق -> خنق)
        if len(cur) >= 4 and cur[0] == "ا" and cur[2] == "ت":
            nxt = cur[1] + cur[3:]
            if nxt not in seen:
                seen.add(nxt)
                cands.add(nxt)
                if len(cands) < 28:
                    queue.append(nxt)
        # Forme sans 'ت' infixe après 1re consonne (ex: ختنق -> خنق)
        if len(cur) in (4, 5) and cur[1] == "ت":
            nxt = cur[0] + cur[2:]
            if nxt not in seen:
                seen.add(nxt)
                cands.add(nxt)
                if len(cands) < 28:
                    queue.append(nxt)
        # Réduction des voyelles longues internes (خناق -> خنق, ضار -> ضر, فاقد -> فقد, محروق -> حرق, نزيف -> نزف, حريق -> حرق, جروح -> جرح)
        no_long = re.sub(r"[اوي]", "", cur)
        if len(no_long) >= 2 and no_long not in seen:
            seen.add(no_long)
            cands.add(no_long)

    return cands


def _looks_like_arabizi(token: str) -> bool:
    if any(ch in token for ch in ("3", "5", "7", "9")):
        return True
    return any(hint in token for hint in _ARABIZI_STRONG_HINTS)


def _arabizi_to_arabic_skeleton(token: str) -> str:
    """Convertit un token arabizi (ex: kaytkhn9, sedri, t7re9) vers son squelette consonantique arabe."""
    s = token.lower()
    for dig, ar_ch in _ARABIZI_DIGRAPHS:
        s = s.replace(dig, ar_ch)
    out = []
    for ch in s:
        if "\u0600" <= ch <= "\u06FF":
            out.append(ch)
        elif ch in _ARABIZI_MAP:
            out.append(_ARABIZI_MAP[ch])
        # voyelles courtes a/e/i/o/u ignorées pour extraire le squelette trilitère
    return "".join(out)


def _char_ngrams(text: str, n: int = 3) -> Counter[str]:
    clean = re.sub(r"\s+", " ", text).strip()
    if len(clean) < n:
        return Counter([clean]) if clean else Counter()
    return Counter(clean[i : i + n] for i in range(len(clean) - n + 1))


def _cosine_similarity(c1: Counter[str], c2: Counter[str]) -> float:
    if not c1 or not c2:
        return 0.0
    common = set(c1.keys()) & set(c2.keys())
    if not common:
        return 0.0
    dot = sum(c1[k] * c2[k] for k in common)
    n1 = math.sqrt(sum(v * v for v in c1.values()))
    n2 = math.sqrt(sum(v * v for v in c2.values()))
    return dot / (n1 * n2) if n1 and n2 else 0.0


@lru_cache(maxsize=1)
def _build_corpus_ngram_index() -> dict[str, Counter[str]]:
    """Index automatique (3-grammes de caractères) construit directement depuis fiches_reflexes.json."""
    index: dict[str, Counter[str]] = {}
    for proto in load_protocols():
        sid = proto.get("scenario_id")
        if not sid:
            continue
        chunks: list[str] = []
        title = proto.get("title") or {}
        chunks.extend(str(v) for v in title.values())
        for step in proto.get("steps") or []:
            for field in ("instruction_short", "check_question"):
                vals = step.get(field) or {}
                chunks.extend(str(v) for v in vals.values())
        # Filtre les mots-outils courts pour éviter de biaiser les 3-grammes
        normed = _normalize_text(" ".join(chunks))
        index[sid] = _char_ngrams(normed, 3)
    return index


# Pliage phonétique des consonnes emphatiques arabes (Arabizi ne distingue pas س/ص, د/ض, ت/ط, ذ/ظ)
_EMPHATIC_FOLD = str.maketrans({"ص": "س", "ض": "د", "ط": "ت", "ظ": "ذ", "أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي"})


def _fold_emphatics(s: str) -> str:
    return s.translate(_EMPHATIC_FOLD)


def _extract_meaningful_tokens(nlp_text: str, is_darija_ctx: bool = False) -> tuple[list[str], list[str], set[str], set[str]]:
    ar_tokens = [t for t in _ARABIC_TOKEN_RE.findall(nlp_text) if t not in _AR_STOPWORDS]
    lat_tokens = [t for t in _LATIN_TOKEN_RE.findall(nlp_text) if t not in _LATIN_STOPWORDS]
    ar_stems: set[str] = set()
    for tok in ar_tokens:
        ar_stems.update(_strip_arabic_root_candidates(tok))
    # Projette aussi les tokens arabizi dans le MÊME espace de racines arabes !
    arabizi_stems: set[str] = set()
    for tok in lat_tokens:
        if is_darija_ctx or _looks_like_arabizi(tok):
            skel = _arabizi_to_arabic_skeleton(tok)
            if skel:
                arabizi_stems.add(skel)
                arabizi_stems.update(_strip_arabic_root_candidates(skel))
    return ar_tokens, lat_tokens, ar_stems, arabizi_stems


def _has_negation(nlp_text: str, raw_ar_tokens: list[str], raw_lat_tokens: list[str]) -> bool:
    if any(t in _NEGATION_LATIN for t in raw_lat_tokens):
        return True
    if any(t in _NEGATION_AR for t in raw_ar_tokens):
        return True
    if re.search(r"\bma\s*(?:kay|ki|ka|b9a)", nlp_text):
        return True
    if re.search(r"ما\s*(?:ك|ب|ي|ت)|لا\s*(?:ي|ت)|بدون|بلا", nlp_text):
        return True
    return False


# ---------------------------------------------------------------------------
# 2. Détection de langue & Classification générale de scénario
# ---------------------------------------------------------------------------

def _contains_word_or_phrase(text: str, marker: str) -> bool:
    if " " in marker or _ARABIC_RE.search(marker) or any(ch.isdigit() for ch in marker):
        return marker in text
    return re.search(rf"\b{re.escape(marker)}\b", text) is not None


def detect_language_fallback(text: str) -> str:
    raw = text or ""
    low = _norm(raw)
    if _ARABIC_RE.search(raw):
        if any(m in raw for m in _DARIJA_AR_MARKERS):
            return "darija"
        return "ar"
    if (
        any(_contains_word_or_phrase(low, m) for m in _DARIJA_LATIN_MARKERS)
        or _ARABIZI_DIGIT_WORD_RE.search(low)
        or re.search(r"\b(?:ma\s+)?(?:kay|kan|kat|kit(?!ch))[a-z]{3,}\b", low)
    ):
        return "darija_latin"
    if any(_contains_word_or_phrase(low, m) for m in _EN_MARKERS):
        return "en"
    return "fr"


def classify_scenario_fallback(text: str) -> ScenarioClassification:
    nlp_text = _normalize_text(text)
    lang = detect_language_fallback(text)
    if not nlp_text:
        return ScenarioClassification(scenario_id="inconnu", detected_language=lang, confidence=0.0)

    all_ar_tokens = _ARABIC_TOKEN_RE.findall(nlp_text)
    all_lat_tokens = _LATIN_TOKEN_RE.findall(nlp_text)
    _, lat_tokens, ar_stems, arabizi_stems = _extract_meaningful_tokens(nlp_text, is_darija_ctx=(lang == "darija_latin"))
    unified_ar_stems = ar_stems | arabizi_stems
    folded_stems = {_fold_emphatics(s) for s in unified_ar_stems}
    folded_arabizi = {_fold_emphatics(s) for s in arabizi_stems}
    has_neg = _has_negation(nlp_text, all_ar_tokens, all_lat_tokens)

    # Indices contextuels globaux (pour désambiguïsation sémantique)
    has_chest = (
        "صدر" in unified_ar_stems
        or _fold_emphatics("صدر") in folded_arabizi
        or any(s in nlp_text for s in ("poitrin", "chest", "thorac", "thorax"))
    )
    has_pain = (
        bool(unified_ar_stems & {"وجع", "ضر", "الم", "ضار", "حرق", "ضغط", "ضيق"})
        or any(s in nlp_text for s in ("douleur", "mal ", "pain", "oppress", "tight", "7ri9", "darni", "daro"))
    )
    has_heart = "قلب" in unified_ar_stems or any(s in nlp_text for s in ("coeur", "heart", "cardiac", "cardia"))
    has_breathing = "نفس" in unified_ar_stems or any(s in nlp_text for s in ("respir", "breath", "tnfs", "tnefs"))
    has_stop = bool(unified_ar_stems & {"وقف", "توقف"}) or any(s in nlp_text for s in ("arret", "arrest", "stop"))
    has_choke_root = "خنق" in unified_ar_stems or any("خنق" in sk for sk in arabizi_stems)
    # Distinguer حريق (douleur / darija) vs حرق (brûlure thermique)
    is_darija_pain_word = ("حريق" in nlp_text or "7ri9" in nlp_text) and not any(
        w in nlp_text for w in ("ماء", "سخن", "ساخن", "طايب", "عافي", "نار", "حمض", "ضو", "lma", "tayb", "3afya")
    )

    scores: dict[str, float] = {sid: 0.0 for sid in _SCENARIO_AR_ROOTS}

    # A) Scoring par racines arabes & arabizi unifiées (avec pliage emphatique س/ص, د/ض, ت/ط, ذ/ظ pour arabizi)
    for sid, roots in _SCENARIO_AR_ROOTS.items():
        for root in roots:
            f_root = _fold_emphatics(root)
            matched = root in unified_ar_stems or f_root in folded_arabizi
            if not matched and len(root) == 3:
                # Couvre les squelettes arabizi préfixés/suffixés (ex: كيتخنق -> خنق, تحرقت -> حرق, صدري -> صدر)
                matched = any(f_root in sk for sk in folded_arabizi if len(sk) <= 7)
            if not matched:
                continue

            # Règles sémantiques générales (pas de phrases codées en dur !)
            if sid == "arret_cardiaque":
                if root == "نفس":
                    if has_neg and not has_choke_root:
                        scores[sid] += 3.0
                    continue
                if root in {"وقف", "توقف"}:
                    if has_heart or "نبض" in unified_ar_stems:
                        scores[sid] += 3.5
                    continue
                if root == "قلب":
                    if has_stop:
                        scores[sid] += 3.5
                    elif has_pain:
                        scores["malaise_douleur_thoracique"] += 2.5
                    continue
                if root == "نبض":
                    scores[sid] += 3.0
                    continue
            elif sid == "brulure_grave":
                if root == "حرق" and (is_darija_pain_word or has_chest):
                    continue
                if root == "ضو" and "حرق" not in unified_ar_stems:
                    continue
                if root == "سخن" and not any(w in unified_ar_stems for w in ("ماء", "حرق", "غلي")):
                    continue
                if root == "طيب" and "حرق" not in unified_ar_stems and "ماء" not in nlp_text:
                    continue
                scores[sid] += 3.0
            elif sid == "malaise_douleur_thoracique":
                if root == "صدر":
                    scores[sid] += 3.5
                elif root in {"وجع", "ضر", "ضار", "الم"}:
                    if has_chest or has_heart:
                        scores[sid] += 2.5
                    # Sinon (ex: "راسي ضارني"), ne suffit pas seul à déclencher douleur thoracique
                    continue
                elif root in {"ضغط", "ضيق"}:
                    if has_chest or has_breathing or has_heart:
                        scores[sid] += 2.0
                    continue
                elif root == "سخف":
                    scores[sid] += 1.2
                    continue
                else:
                    scores[sid] += 2.5
            elif sid == "inconscience_pls":
                if root == "جوب":
                    if has_neg:
                        scores[sid] += 3.0
                    continue
                if root == "طاح" or root == "طيح":
                    if has_neg or "وعي" in unified_ar_stems or "غمي" in unified_ar_stems:
                        scores[sid] += 2.5
                    continue
                if root == "فقد":
                    if "وعي" in unified_ar_stems:
                        scores[sid] += 3.0
                    continue
                if root == "غم":
                    # Évite faux positifs (ex: seulement si token court / arabizi / racine غمي)
                    if "غمي" not in unified_ar_stems and not any(sk.startswith("غم") and len(sk) <= 3 for sk in arabizi_stems):
                        continue
                scores[sid] += 2.8
            elif sid == "etouffement_obstruction":
                if root == "حصل":
                    if any(w in unified_ar_stems for w in ("حلق", "بلع")) or any(
                        w in nlp_text for w in ("حصلت", "حصلات", "حصل ليه", "حصل ليها", "7sel")
                    ):
                        scores[sid] += 3.0
                    continue
                if root == "سد":
                    if has_breathing or "حلق" in unified_ar_stems:
                        scores[sid] += 2.5
                    continue
                if root == "بلع":
                    if "حلق" in unified_ar_stems or has_breathing:
                        scores[sid] += 2.0
                    continue
                scores[sid] += 3.2
            elif sid == "hemorragie_externe":
                if root == "قطع" and "دم" not in unified_ar_stems and "نزف" not in unified_ar_stems:
                    continue
                if root == "سيل" and "دم" not in unified_ar_stems and "kaysil" not in nlp_text:
                    continue
                if root == "دم":
                    # Évite collision avec صدمة/خدم/قدم déjà gérée par tokenisation + vérifie mot exact
                    if not (
                        any(re.fullmatch(r"(?:و|ب|ل|ال)?دم", t) for t in all_ar_tokens)
                        or any(t in {"dem", "dam"} for t in all_lat_tokens)
                    ):
                        continue
                scores[sid] += 3.0

    # B) Scoring par stems latins (FR / EN)
    for sid, stems in _SCENARIO_LATIN_STEMS.items():
        for stem in stems:
            if " " in stem:
                matched = stem in nlp_text
            else:
                matched = any(t.startswith(stem) for t in lat_tokens)
            if not matched:
                continue

            if sid == "arret_cardiaque":
                if stem in {"respir", "breath"}:
                    if has_neg and not has_choke_root:
                        scores[sid] += 3.0
                    continue
                if stem in {"coeur", "heart"}:
                    if has_stop:
                        scores[sid] += 3.2
                    continue
                if stem == "arret":
                    if has_heart or "cardia" in nlp_text:
                        scores[sid] += 3.2
                    continue
            if sid == "inconscience_pls" and stem in {"repond", "respond"} and not has_neg:
                continue
            if sid == "hemorragie_externe" and stem == "cut" and "blood" not in nlp_text and "bleed" not in nlp_text:
                continue
            if sid == "etouffement_obstruction" and stem in {"aval", "swallow"} and "travers" not in nlp_text and "wrong" not in nlp_text and "objet" not in nlp_text and "object" not in nlp_text:
                continue
            if sid == "hemorragie_externe" and lang == "darija_latin" and stem == "cut":
                continue
            scores[sid] += 2.6

    # C) Combinaisons sémantiques transverses (ex: "douleur au coeur", "barre dans le thorax", "صدري ضارني")
    if (has_chest or has_heart) and has_pain:
        scores["malaise_douleur_thoracique"] += 2.5
    if has_heart and has_stop:
        scores["arret_cardiaque"] += 2.5
    if has_breathing and has_neg and not has_choke_root:
        scores["arret_cardiaque"] += 2.0
    if has_choke_root:
        scores["etouffement_obstruction"] += 1.5

    best_scenario = max(scores, key=scores.get)
    best_score = scores[best_scenario]

    if best_score > 0:
        confidence = min(0.95, 0.68 + 0.08 * best_score)
        return ScenarioClassification(scenario_id=best_scenario, detected_language=lang, confidence=confidence)

    # D) Fallback flou automatique (3-grammes sur le corpus fiches_reflexes.json) pour fautes de frappe
    # Ne se déclenche que si la similarité est suffisamment discriminante (évite les faux positifs).
    query_ngrams = _char_ngrams(nlp_text, 3)
    if len(query_ngrams) >= 5:
        corpus_idx = _build_corpus_ngram_index()
        sims = {sid: _cosine_similarity(query_ngrams, c_ngrams) for sid, c_ngrams in corpus_idx.items()}
        ranked = sorted(sims.items(), key=lambda kv: kv[1], reverse=True)
        if ranked and ranked[0][1] >= 0.24 and (len(ranked) == 1 or ranked[0][1] - ranked[1][1] >= 0.03):
            return ScenarioClassification(
                scenario_id=ranked[0][0],
                detected_language=lang,
                confidence=round(min(0.75, 0.50 + ranked[0][1]), 2),
            )

    return ScenarioClassification(scenario_id="inconnu", detected_language=lang, confidence=0.0)


# ---------------------------------------------------------------------------
# 3. Classification des réponses en cours de protocole
# ---------------------------------------------------------------------------

_CHANGE_SCENARIO_MARKERS = (
    "changer de scenario", "changer de scénario", "pas une ", "pas un ", "ce n'est pas",
    "je me suis trompe", "je me suis trompé", "autre probleme", "autre problème",
    "en fait non", "wrong scenario", "actually ", "not a burn", "not bleeding",
    "ماشي ", "غلطت", "machi ", "la machi",
)

_OFF_PROTOCOL_MARKERS = (
    "pourquoi", "quelle est la cause", "c'est grave", "c est grave", "diagnostic",
    "why ", "what caused", "is it serious", "لماذا", "شنو السبب", "علاش", "3lash", "chno ssbab",
)

_REPEAT_MARKERS = (
    "repeter", "répéter", "repete", "répète", "repeat", "again", "pas compris",
    "عاود", "3awed", "ma fhemtch",
)

_NEXT_MARKERS = ("suivant", "next", "continue", "التالي", "زيد", "kmmel")
_YES_MARKERS = ("oui", "yes", "ok", "d'accord", "fait", "c'est fait", "نعم", "أيوه", "اه", "iyeh", "ah", "drtha", "eh")
_NO_MARKERS = ("non", "no", "pas encore", "لا", "لالا", "walo", "ma kaynch")


def classify_reply_fallback(text: str) -> ReplyClassification:
    low = _norm(text)
    lang = detect_language_fallback(text)

    if any(m in low for m in _CHANGE_SCENARIO_MARKERS):
        return ReplyClassification(reply_kind="changer_scenario", detected_language=lang, extracted_value=text)
    if any(m in low for m in _OFF_PROTOCOL_MARKERS):
        return ReplyClassification(reply_kind="question_hors_protocole", detected_language=lang, extracted_value=text)
    if any(_contains_word_or_phrase(low, m) for m in _REPEAT_MARKERS):
        return ReplyClassification(reply_kind="repeter", detected_language=lang, extracted_value=text)
    if any(_contains_word_or_phrase(low, m) for m in _NEXT_MARKERS):
        return ReplyClassification(reply_kind="suivant", detected_language=lang, extracted_value=text)
    if any(_contains_word_or_phrase(low, m) for m in _YES_MARKERS):
        return ReplyClassification(reply_kind="oui", detected_language=lang, extracted_value="oui")
    if any(_contains_word_or_phrase(low, m) for m in _NO_MARKERS):
        return ReplyClassification(reply_kind="non", detected_language=lang, extracted_value="non")
    if low == "la" or (lang == "darija_latin" and _contains_word_or_phrase(low, "la")):
        return ReplyClassification(reply_kind="non", detected_language=lang, extracted_value="non")

    return ReplyClassification(reply_kind="autre", detected_language=lang, extracted_value=text)
