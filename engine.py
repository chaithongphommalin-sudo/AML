"""Run all searches for a person, then score, classify and group the results."""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

from . import sources
from .classify import CATEGORY_ORDER, category_label, classify, load_keywords
from .matcher import SIMILAR, STRONG, match_label, name_score
from .names import Person, match_variants, normalise, script_of, search_variants

CONFIG = Path(__file__).resolve().parent.parent / "config"
ALL_SOURCES = {
    "news": "News (Google News, GDELT, news search)",
    "web": "Web search for allegations, court and prosecution",
    "official": "Official / regulator sites (local and regional sanctions)",
    "social": "Social media profiles and photos",
}


def load_sources_config() -> dict:
    return json.loads((CONFIG / "sources.json").read_text(encoding="utf-8"))


def _or(terms: list[str]) -> str:
    return " OR ".join(f'"{t}"' if " " in t else t for t in terms)


def _top_keywords(lang: str, cats: list[str], n_per_cat: int) -> list[str]:
    kws = load_keywords()
    out: list[str] = []
    for c in cats:
        for k in kws.get(c, {}).get(lang, [])[:n_per_cat]:
            if k not in out:
                out.append(k)
    return out


def _domain(url: str) -> str:
    d = urlparse(url or "").netloc.lower()
    return d[4:] if d.startswith("www.") else d


def _in_period(d: str, start: date, end: date) -> bool:
    if not d:
        return True
    try:
        x = date.fromisoformat(d[:10])
    except ValueError:
        return True
    return start <= x <= end


def build_jobs(p: Person, start: date, end: date, enabled: set[str]) -> list[tuple]:
    """List of (kind, label, callable, extra) search jobs for one person."""
    cfg = load_sources_config()
    variants = search_variants(p)
    primary = variants[0]
    native = p.native.strip() or None
    latin_names = [v for v in variants if script_of(v) == "en"]
    # Exact-phrase queries for main name + first two other Latin variants (aliases, spellings)
    phrase_names = [primary] + [v for v in latin_names[2:4]]
    jobs: list[tuple] = []

    if "news" in enabled:
        for ed in cfg.get("google_news_editions", []):
            if ed["hl"] == "th" and not native:
                continue
            nm = native if ed["hl"] == "th" else primary
            jobs.append(("news", ed["label"], sources.google_news, (f'"{nm}"', start, end, ed), {}))
        risk_en = _or(_top_keywords("en", ["adverse_media", "allegation", "prosecution", "sanction", "court_action"], 3))
        ed_us = cfg["google_news_editions"][0]
        for nm in phrase_names[1:]:
            jobs.append(("news", ed_us["label"], sources.google_news, (f'"{nm}"', start, end, ed_us), {}))
        jobs.append(("news", ed_us["label"] + " + risk words", sources.google_news, (f'"{primary}" ({risk_en})', start, end, ed_us), {}))
        jobs.append(("news", "GDELT", sources.gdelt, (f'"{primary}"', start, end), {}))
        if native:
            jobs.append(("news", "GDELT (native script)", sources.gdelt, (f'"{native}"', start, end), {}))
        jobs.append(("news", "News search", sources.news_search, (f'"{primary}"',), {}))
        jobs.append(("news", "News search + risk words", sources.news_search, (f'"{primary}" ({risk_en})',), {}))
        if native:
            jobs.append(("news", "News search (native script)", sources.news_search, (f'"{native}"',), {}))

    if "web" in enabled:
        groups = [["adverse_media", "allegation"], ["prosecution", "court_action", "sanction"]]
        for g in groups:
            kw = _or(_top_keywords("en", g, 6))
            jobs.append(("web", "Web search (English)", sources.web_search, (f'"{primary}" ({kw})', start, end), {}))
        if native:
            lang = script_of(native)
            for g in groups:
                kw = _or(_top_keywords(lang, g, 5))
                region = "th-th" if lang == "th" else "wt-wt"
                jobs.append(("web", f"Web search ({'Thai' if lang == 'th' else 'Lao'})", sources.web_search,
                             (f'"{native}" ({kw})', start, end), {"region": region}))

    if "official" in enabled:
        for group, sites in cfg.get("official_sites", {}).items():
            site_q = " OR ".join(f"site:{s}" for s in sites)
            names = f'"{primary}"' + (f' OR "{native}"' if native and group in ("Thailand", "Laos") else "")
            jobs.append(("official", f"Official sites: {group}", sources.web_search,
                         (f"({names}) ({site_q})",), {"max_results": 15, "provider": f"Official sites: {group}"}))

    if "social" in enabled:
        social_q = " OR ".join(f"site:{s}" for s in cfg.get("social_sites", []))
        jobs.append(("social", "Social media", sources.web_search, (f'"{primary}" ({social_q})',), {"max_results": 25, "provider": "Social media"}))
        if native:
            jobs.append(("social", "Social media (native script)", sources.web_search, (f'"{native}" ({social_q})',), {"max_results": 15, "provider": "Social media"}))
        jobs.append(("images", "Image search", sources.image_search, (f'"{primary}"',), {"max_results": 10}))
    return jobs


def _platform(domain: str) -> str:
    for key, name in (("facebook", "Facebook"), ("linkedin", "LinkedIn"), ("instagram", "Instagram"),
                      ("tiktok", "TikTok"), ("youtube", "YouTube"), ("twitter", "X / Twitter"), ("x.com", "X / Twitter")):
        if key in domain:
            return name
    return domain


def screen_person(p: Person, start: date, end: date, enabled: set[str] | None = None) -> dict:
    enabled = enabled or set(ALL_SOURCES)
    cfg = load_sources_config()
    official_domains = {s for sites in cfg.get("official_sites", {}).values() for s in sites}
    social_domains = set(cfg.get("social_sites", []))
    mvars = match_variants(p)
    jobs = build_jobs(p, start, end, enabled)
    errors: list[dict] = []
    raw: list[tuple[str, str, dict]] = []
    images: list[dict] = []

    def run(job):
        kind, label, fn, args, kwargs = job
        try:
            return kind, label, fn(*args, **kwargs), None
        except Exception as e:  # keep going if one source fails
            return kind, label, [], f"{type(e).__name__}: {str(e)[:160]}"

    with ThreadPoolExecutor(max_workers=4) as ex:
        for kind, label, rows, err in ex.map(run, jobs):
            if err:
                errors.append({"source": label, "error": err})
            if kind == "images":
                images.extend(rows)
            else:
                raw.extend((kind, label, r) for r in rows)

    seen: set[str] = set()
    hits: list[dict] = []
    social: list[dict] = []
    # Direct article links (which can carry a photo) first, Google News redirect links last,
    # so that when the same story appears in both, the direct one is kept.
    raw.sort(key=lambda x: ("news.google.com" in (x[2].get("url") or ""), not x[2].get("image")))
    for kind, label, r in raw:
        tkey = "t|" + normalise(r.get("title", ""))[:70]
        if len(tkey) > 20 and tkey in seen:
            continue
        seen.add(tkey)
        url = (r.get("url") or "").split("#")[0]
        key = url.rstrip("/").lower() or normalise(r.get("title", ""))
        if not key or key in seen:
            continue
        seen.add(key)
        if not _in_period(r.get("date", ""), start, end):
            continue
        text = f"{r.get('title', '')} {r.get('snippet', '')}"
        score, matched = name_score(mvars, text)
        dom = _domain(url)
        is_social = any(dom == s or dom.endswith("." + s) for s in social_domains)

        if is_social:
            if score >= SIMILAR:
                social.append({**r, "url": url, "platform": _platform(dom), "match_score": score,
                               "match": match_label(score), "matched_name": matched})
            continue

        possible = False
        if score < SIMILAR:
            # News engines matched the exact phrase in the full article, but the
            # name is not in the headline/snippet we can see. Keep as "possible".
            if kind == "news" or kind == "official":
                score, possible = 70, True
            else:
                continue
        is_official = any(dom == s or dom.endswith("." + s) for s in official_domains) and kind == "official"
        cls = classify(text, official_site=is_official)
        risk = round(score * (0.4 + 0.6 * cls["strength"])) if cls["category"] != "other" else round(score * 0.2)
        hits.append({
            **r, "url": url, "domain": dom, "found_by": label, "match_score": score,
            "match": "Possible (name not in headline)" if possible else match_label(score),
            "matched_name": matched, "category": cls["category"], "category_label": category_label(cls["category"]),
            "all_categories": [category_label(c) for c in cls["categories"]], "keywords": cls["keywords"],
            "risk_score": risk, "official_site": is_official,
        })

    hits.sort(key=lambda h: (-h["risk_score"], -h["match_score"], h.get("date") or ""), reverse=False)

    # Article photos: use the picture the source gave, else read the page's main image.
    need = [h for h in hits if not h.get("image") and h["category"] != "other"][:30]
    if need:
        with ThreadPoolExecutor(max_workers=8) as ex:
            for h, img in zip(need, ex.map(lambda h: sources.article_image(h["url"]), need)):
                h["image"] = img
    for s in social:
        if not s.get("image"):
            s["image"] = ""
    need_s = social[:10]
    if need_s:
        with ThreadPoolExecutor(max_workers=5) as ex:
            for s, img in zip(need_s, ex.map(lambda s: sources.article_image(s["url"]), need_s)):
                s["image"] = s["image"] or img
    grouped = {c: [h for h in hits if h["category"] == c] for c in CATEGORY_ORDER}
    social.sort(key=lambda s: -s["match_score"])

    serious = {"sanction", "prosecution", "court_action"}
    strong_serious = any(h["category"] in serious and h["match_score"] >= STRONG for h in hits)
    strong_adverse = any(h["category"] in {"allegation", "adverse_media"} and h["match_score"] >= STRONG for h in hits)
    any_risk = any(h["category"] != "other" for h in hits)
    if strong_serious:
        rating = "High"
    elif strong_adverse or any(h["category"] in serious and h["match_score"] >= SIMILAR for h in hits):
        rating = "Medium"
    elif any_risk:
        rating = "Low"
    else:
        rating = "No adverse hits found"

    return {
        "person": asdict(p), "display": p.display, "rating": rating,
        "period": {"from": start.isoformat(), "to": end.isoformat()},
        "searched_names": search_variants(p), "sources_used": sorted(enabled),
        "counts": {c: len(v) for c, v in grouped.items()},
        "categories": [{"key": c, "label": category_label(c), "hits": grouped[c]} for c in CATEGORY_ORDER],
        "social": social[:20], "images": images[:10], "errors": errors,
        "queries_run": len(jobs),
    }


def screen_batch(people: list[Person], start: date, end: date, enabled: set[str] | None = None) -> dict:
    results = [screen_person(p, start, end, enabled) for p in people[:10]]
    return {
        "run_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "period": {"from": start.isoformat(), "to": end.isoformat()},
        "results": results,
    }
