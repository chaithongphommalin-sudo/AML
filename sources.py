"""Free data sources. Each function returns a list of result dicts:
{title, url, snippet, date, source, provider, image}
Errors are raised to the caller, which records them and carries on.
"""
from __future__ import annotations

import html
import re
import threading
import time
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus, urlparse

import feedparser
import requests

from . import cache

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
TIMEOUT = 20

_gdelt_lock = threading.Lock()
_gdelt_last = [0.0]
_ddg_lock = threading.Lock()
_ddg_last = [0.0]


def _strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def _domain(url: str) -> str:
    try:
        d = urlparse(url).netloc.lower()
        return d[4:] if d.startswith("www.") else d
    except Exception:
        return ""


def _cached(key: str, fn):
    hit = cache.get(key)
    if hit is not None:
        return hit
    val = fn()
    cache.put(key, val)
    return val


# ---------------------------------------------------------------- Google News
def google_news(query: str, start: date, end: date, edition: dict) -> list[dict]:
    q = f"{query} after:{start.isoformat()} before:{end.isoformat()}"
    url = (f"https://news.google.com/rss/search?q={quote_plus(q)}"
           f"&hl={edition['hl']}&gl={edition['gl']}&ceid={edition['ceid']}")

    def fetch():
        r = requests.get(url, headers={"User-Agent": UA}, timeout=TIMEOUT)
        r.raise_for_status()
        feed = feedparser.parse(r.content)
        out = []
        for e in feed.entries[:60]:
            d = ""
            if getattr(e, "published", None):
                try:
                    d = parsedate_to_datetime(e.published).date().isoformat()
                except Exception:
                    pass
            src = getattr(getattr(e, "source", None), "title", "") or ""
            title = _strip_html(e.get("title", ""))
            if src and title.endswith(" - " + src):
                title = title[: -len(src) - 3]
            out.append({
                "title": title, "url": e.get("link", ""), "snippet": _strip_html(e.get("summary", "")),
                "date": d, "source": src or "Google News", "provider": edition["label"], "image": "",
            })
        return out

    return _cached("gn|" + url, fetch)


# ---------------------------------------------------------------- GDELT
def gdelt(query: str, start: date, end: date) -> list[dict]:
    start = max(start, date(2017, 1, 2))
    if end < start:
        return []
    params = {
        "query": query, "mode": "artlist", "format": "json", "maxrecords": "75", "sort": "datedesc",
        "startdatetime": start.strftime("%Y%m%d000000"), "enddatetime": end.strftime("%Y%m%d235959"),
    }
    key = "gdelt|" + "|".join(f"{k}={v}" for k, v in sorted(params.items()))

    def fetch():
        with _gdelt_lock:  # GDELT asks for at most one request every 5 seconds
            wait = 5.5 - (time.time() - _gdelt_last[0])
            if wait > 0:
                time.sleep(wait)
            for attempt in range(2):
                r = requests.get("https://api.gdeltproject.org/api/v2/doc/doc", params=params,
                                 headers={"User-Agent": UA}, timeout=TIMEOUT)
                _gdelt_last[0] = time.time()
                if r.status_code != 429:
                    break
                time.sleep(8)
        r.raise_for_status()
        if not r.text.strip().startswith("{"):
            msg = r.text.strip()[:120]
            if "limit requests" in msg.lower():
                raise RuntimeError("GDELT rate limit, try again in a minute")
            return []  # e.g. "phrase too short" or no results
        out = []
        for a in r.json().get("articles", []):
            d = a.get("seendate", "")
            d = f"{d[0:4]}-{d[4:6]}-{d[6:8]}" if len(d) >= 8 else ""
            out.append({
                "title": a.get("title", ""), "url": a.get("url", ""), "snippet": "",
                "date": d, "source": a.get("domain", ""), "provider": f"GDELT ({a.get('language', '')})",
                "image": a.get("socialimage", ""),
            })
        return out

    return _cached(key, fetch)


# ---------------------------------------------------------------- DuckDuckGo (via ddgs)
def _ddg_call(kind: str, query: str, **kw):
    from ddgs import DDGS  # imported lazily so the app starts even if ddgs breaks

    with _ddg_lock:  # be polite; heavy use gets rate-limited
        wait = 1.5 - (time.time() - _ddg_last[0])
        if wait > 0:
            time.sleep(wait)
        try:
            with DDGS(timeout=TIMEOUT) as d:
                return getattr(d, kind)(query, **kw) or []
        finally:
            _ddg_last[0] = time.time()


def web_search(query: str, start: date | None = None, end: date | None = None,
               region: str = "wt-wt", max_results: int = 20, provider: str = "Web search") -> list[dict]:
    kw = {"region": region, "max_results": max_results}
    if start and end:
        kw["timelimit"] = f"{start.isoformat()}..{end.isoformat()}"
        kw["backend"] = "duckduckgo"
    else:
        kw["backend"] = "auto"
    key = f"ddgtext|{query}|{sorted(kw.items())}"

    def fetch():
        try:
            rows = _ddg_call("text", query, **kw)
        except Exception:
            if "timelimit" not in kw:
                raise
            kw2 = {k: v for k, v in kw.items() if k != "timelimit"}
            kw2["backend"] = "auto"
            rows = _ddg_call("text", query, **kw2)
        return [{
            "title": r.get("title", ""), "url": r.get("href", ""), "snippet": r.get("body", ""),
            "date": "", "source": _domain(r.get("href", "")), "provider": provider, "image": "",
        } for r in rows]

    return _cached(key, fetch)


def news_search(query: str, region: str = "wt-wt", max_results: int = 30) -> list[dict]:
    key = f"ddgnews|{query}|{region}|{max_results}"

    def fetch():
        rows = _ddg_call("news", query, region=region, max_results=max_results)
        out = []
        for r in rows:
            d = str(r.get("date", ""))[:10]
            out.append({
                "title": r.get("title", ""), "url": r.get("url", ""), "snippet": r.get("body", ""),
                "date": d if re.match(r"\d{4}-\d{2}-\d{2}", d) else "", "source": r.get("source", ""),
                "provider": "News search", "image": r.get("image", ""),
            })
        return out

    return _cached(key, fetch)


def image_search(query: str, max_results: int = 8) -> list[dict]:
    key = f"ddgimg|{query}|{max_results}"

    def fetch():
        rows = _ddg_call("images", query, max_results=max_results, region="wt-wt", safesearch="moderate")
        return [{
            "title": r.get("title", ""), "url": r.get("url", ""), "image": r.get("image", ""),
            "thumbnail": r.get("thumbnail", "") or r.get("image", ""), "source": r.get("source", "") or _domain(r.get("url", "")),
        } for r in rows]

    return _cached(key, fetch)


# ---------------------------------------------------------------- Article photo
_IMG_RE = [
    re.compile(r'<meta[^>]+(?:property|name)=["\'](?:og:image(?::secure_url)?|twitter:image(?::src)?)["\'][^>]*content=["\']([^"\']+)', re.I),
    re.compile(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]*(?:property|name)=["\'](?:og:image|twitter:image)["\']', re.I),
    re.compile(r'<link[^>]+rel=["\']image_src["\'][^>]*href=["\']([^"\']+)', re.I),
]


def article_image(url: str) -> str:
    """Main picture of a web page (its og:image), or '' if none."""
    if not url.startswith("http") or "news.google.com" in url:
        return ""

    def fetch():
        try:
            with requests.get(url, headers={"User-Agent": UA, "Accept-Language": "en,th;q=0.8,lo;q=0.7"},
                              timeout=8, stream=True, allow_redirects=True) as r:
                if r.status_code >= 400 or "html" not in r.headers.get("Content-Type", "html"):
                    return ""
                head = b""
                for chunk in r.iter_content(16384):
                    head += chunk
                    if len(head) > 300_000 or b"</head>" in head.lower():
                        break
                text = head.decode(r.encoding or "utf-8", errors="ignore")
                final = r.url
        except Exception:
            return ""
        for rx in _IMG_RE:
            m = rx.search(text)
            if m:
                from urllib.parse import urljoin
                img = urljoin(final, html.unescape(m.group(1).strip()))
                return img if img.startswith("http") else ""
        return ""

    return _cached("ogimg|" + url, fetch)
