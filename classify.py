"""Sort a search result into AML risk categories using keyword lists."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "config"
CATEGORY_ORDER = ["sanction", "prosecution", "court_action", "allegation", "adverse_media", "other"]
OTHER_LABEL = "Other mention (no risk keywords)"


@lru_cache(maxsize=1)
def load_keywords() -> dict:
    data = json.loads((CONFIG / "keywords.json").read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def category_label(cat: str) -> str:
    if cat == "other":
        return OTHER_LABEL
    return load_keywords().get(cat, {}).get("label", cat)


def _contains(text_low: str, kw: str) -> bool:
    kw_low = kw.lower()
    if re.search(r"[\u0E00-\u0EFF]", kw_low):
        return kw_low in text_low
    return re.search(r"(?<![a-z])" + re.escape(kw_low) + r"(?![a-z])", text_low) is not None


def classify(text: str, official_site: bool = False) -> dict:
    """Return {'category', 'categories', 'keywords', 'strength'}."""
    low = (text or "").lower()
    found: dict[str, list[str]] = {}
    for cat, spec in load_keywords().items():
        for lang in ("en", "th", "lo"):
            for kw in spec.get(lang, []):
                if _contains(low, kw):
                    found.setdefault(cat, []).append(kw)
    if official_site and "sanction" not in found:
        found["sanction"] = ["(found on official / regulator site)"]
    if not found:
        return {"category": "other", "categories": [], "keywords": [], "strength": 0}
    kws = load_keywords()

    def weight(cat: str) -> float:
        w = kws.get(cat, {}).get("weight", 1)
        return w * len(set(found[cat]))

    # Primary category: the most serious one present, ties broken by weight.
    primary = sorted(found, key=lambda c: (-weight(c), CATEGORY_ORDER.index(c) if c in CATEGORY_ORDER else 99))[0]
    for c in CATEGORY_ORDER:
        if c in found and kws.get(c, {}).get("weight", 0) >= 5:
            primary = c
            break
    strength = min(1.0, sum(weight(c) for c in found) / 15)
    keywords = sorted({k for v in found.values() for k in v})
    return {"category": primary, "categories": sorted(found, key=CATEGORY_ORDER.index), "keywords": keywords, "strength": round(strength, 2)}
