"""Name normalisation and variant generation (English, Thai, Lao)."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

HONORIFICS = {
    # English
    "mr", "mrs", "ms", "miss", "dr", "sir", "madam", "mdm", "prof", "h.e.", "he", "dato", "datuk", "tan sri", "sheikh", "shaikh",
    # Thai
    "นาย", "นาง", "นางสาว", "น.ส.", "ด.ช.", "ด.ญ.", "คุณ", "ดร.",
    # Lao
    "ທ້າວ", "ນາງ", "ທ່ານ", "ທ່ານນາງ", "ດຣ.",
}

# Common alternative romanisations of Thai and Lao names (applied one at a time).
ROMAN_SWAPS = [
    ("ph", "p"), ("p", "ph"), ("th", "t"), ("t", "th"), ("kh", "k"), ("k", "kh"),
    ("x", "s"), ("s", "x"), ("v", "w"), ("w", "v"), ("ch", "j"), ("j", "ch"),
    ("ou", "u"), ("oo", "u"), ("u", "ou"), ("ee", "i"), ("ay", "ai"), ("ai", "ay"),
    ("aa", "a"), ("ii", "i"), ("ue", "eu"), ("eu", "ue"), ("chh", "ch"), ("nh", "n"),
]

THAI_RE = re.compile(r"[\u0E00-\u0E7F]")
LAO_RE = re.compile(r"[\u0E80-\u0EFF]")


def script_of(text: str) -> str:
    if LAO_RE.search(text):
        return "lo"
    if THAI_RE.search(text):
        return "th"
    return "en"


def strip_accents(text: str) -> str:
    # Only strip Latin combining accents; Thai/Lao vowel marks must be kept.
    out = []
    for ch in unicodedata.normalize("NFD", text):
        if unicodedata.category(ch) == "Mn" and not ("\u0E00" <= ch <= "\u0EFF"):
            continue
        out.append(ch)
    return unicodedata.normalize("NFC", "".join(out))


def normalise(text: str) -> str:
    """Lower-case, strip Latin accents and punctuation, collapse spaces."""
    text = strip_accents(text or "").lower()
    text = re.sub(r"[^\w\s\u0E00-\u0EFF]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def strip_honorifics(name: str) -> str:
    parts = (name or "").strip().split()
    while parts and parts[0].lower().rstrip(".") in {h.rstrip(".") for h in HONORIFICS}:
        parts = parts[1:]
    cleaned = " ".join(parts)
    # Thai/Lao honorifics are often written without a space before the name.
    for h in sorted(HONORIFICS, key=len, reverse=True):
        if script_of(h) != "en" and cleaned.startswith(h) and len(cleaned) > len(h) + 1:
            cleaned = cleaned[len(h):].strip()
            break
    return cleaned


@dataclass
class Person:
    given: str
    family: str = ""
    native: str = ""          # Name in Thai or Lao script, optional
    aliases: list[str] = field(default_factory=list)
    country: str = ""

    @property
    def display(self) -> str:
        base = f"{self.given} {self.family}".strip()
        return f"{base} ({self.native})" if self.native else base

    @property
    def full(self) -> str:
        return strip_honorifics(f"{self.given} {self.family}".strip())


def _spelling_variants(name: str, limit: int = 6) -> list[str]:
    """Alternative romanisations, e.g. Phommachanh -> Pommachanh."""
    low = name.lower()
    seen: list[str] = []
    for a, b in ROMAN_SWAPS:
        if a in low and not (len(a) == 1 and b.startswith(a) and b in low):
            cand = low.replace(a, b) if len(b) <= len(a) else re.sub(a + "(?!h)", b, low)
            if cand != low and cand not in seen:
                seen.append(cand)
        if len(seen) >= limit:
            break
    return seen[:limit]


def search_variants(p: Person, include_spelling: bool = True) -> list[str]:
    """Name strings used as search queries (exact-phrase searched)."""
    given = strip_honorifics(p.given).strip()
    family = p.family.strip()
    out: list[str] = []

    def add(v: str):
        v = re.sub(r"\s+", " ", v).strip()
        if v and v.lower() not in [o.lower() for o in out]:
            out.append(v)

    if family:
        add(f"{given} {family}")
        add(f"{family} {given}")
    else:
        add(given)
    if p.native:
        add(strip_honorifics(p.native))
    for a in p.aliases:
        add(strip_honorifics(a))
    if include_spelling and family and script_of(given + family) == "en":
        for v in _spelling_variants(family, limit=2):
            add(f"{given} {v.title()}")
    return out


def match_variants(p: Person) -> list[str]:
    """Broader list used for fuzzy matching inside article text."""
    given = strip_honorifics(p.given).strip()
    family = p.family.strip()
    out = set(normalise(v) for v in search_variants(p, include_spelling=True))
    if family and given:
        out.add(normalise(f"{given[0]} {family}"))          # J Smith
        for v in _spelling_variants(given, limit=3):
            out.add(normalise(f"{v} {family}"))
        for v in _spelling_variants(family, limit=4):
            out.add(normalise(f"{given} {v}"))
    return sorted(o for o in out if o)
