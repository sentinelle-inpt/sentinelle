"""Light NLP enrichment (owner: P4): language detection and keywords.

Uses lingua-py when installed (accurate, multilingual: fr/en/ar); otherwise a small
stop-word heuristic so the pipeline never fails because of an optional library.
"""
from __future__ import annotations

import re
from collections import Counter
from functools import lru_cache
from typing import Optional

STOP = {
    "fr": {"le", "la", "les", "des", "de", "du", "un", "une", "et", "en", "pour", "sur", "avec", "dans", "est", "au", "aux"},
    "en": {"the", "and", "for", "with", "of", "to", "in", "on", "is", "a", "an", "at", "by", "from"},
}


@lru_cache(maxsize=1)
def _lingua():
    try:
        from lingua import Language, LanguageDetectorBuilder
        return LanguageDetectorBuilder.from_languages(Language.FRENCH, Language.ENGLISH, Language.ARABIC).build()
    except Exception:
        return None


def detect_language(text: str) -> Optional[str]:
    if not text or len(text) < 3:
        return None
    det = _lingua()
    if det is not None:
        lang = det.detect_language_of(text)
        return lang.iso_code_639_1.name.lower() if lang else None
    if re.search(r"[\u0600-\u06ff]", text):
        return "ar"
    words = re.findall(r"[a-zàâçéèêëîïôûùüÿœ]+", text.lower())
    fr, en = sum(w in STOP["fr"] for w in words), sum(w in STOP["en"] for w in words)
    if fr == en == 0:
        return None
    return "fr" if fr >= en else "en"


def keywords(text: str, top: int = 5) -> list[str]:
    words = [w for w in re.findall(r"[a-zA-Zàâçéèêëîïôûùüÿœ0-9]{3,}", text.lower())
             if w not in STOP["fr"] and w not in STOP["en"]]
    return [w for w, _ in Counter(words).most_common(top)]
