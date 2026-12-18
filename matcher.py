"""Fuzzy name matching against article text."""
from __future__ import annotations

import re

from rapidfuzz import fuzz

from .names import normalise, script_of

STRONG = 90     # score >= STRONG  -> "Strong match"
SIMILAR = 78    # score >= SIMILAR -> "Similar name"


def name_score(variants: list[str], text: str) -> tuple[int, str]:
    """Best fuzzy score (0-100) of any name variant appearing in text."""
    norm = normalise(text)
    if not norm:
        return 0, ""
    best, best_v = 0, ""
    for v in variants:
        if not v:
            continue
        has_initial = any(len(t) == 1 for t in v.split())
        if script_of(v) == "en":
            if re.search(r"(?<!\w)" + re.escape(v) + r"(?!\w)", norm):
                if has_initial:
                    # "S. Phommachanh" may be someone else: treat as similar, not certain.
                    if 85 > best:
                        best, best_v = 85, v
                    continue
                return 100, v
            if has_initial:
                continue
        elif v.replace(" ", "") in norm.replace(" ", ""):
            return 100, v
        if script_of(v) != "en":
            # Thai/Lao are written without spaces between words.
            s = fuzz.partial_ratio(v.replace(" ", ""), norm.replace(" ", ""))
        else:
            s = fuzz.partial_ratio(v, norm)
            # Guard against short names matching parts of longer words:
            # require every name token to fuzzily appear as a token.
            toks = norm.split()
            vt = v.split()
            if s >= SIMILAR and toks and vt:
                per_tok = min(max(fuzz.ratio(t, w) for w in toks) for t in vt if len(t) > 1) if any(len(t) > 1 for t in vt) else s
                s = min(s, per_tok)
        if s > best:
            best, best_v = int(round(s)), v
    return best, best_v


def match_label(score: int) -> str:
    if score >= STRONG:
        return "Strong match"
    if score >= SIMILAR:
        return "Similar name"
    return "Weak"
