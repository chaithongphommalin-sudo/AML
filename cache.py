"""Tiny on-disk cache so repeat searches in a day don't hit sources again."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

CACHE_DIR = Path(__file__).resolve().parent.parent / "cache"
TTL = 12 * 3600


def _path(key: str) -> Path:
    return CACHE_DIR / (hashlib.sha1(key.encode("utf-8")).hexdigest() + ".json")


def get(key: str):
    p = _path(key)
    if p.exists() and time.time() - p.stat().st_mtime < TTL:
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def put(key: str, value) -> None:
    CACHE_DIR.mkdir(exist_ok=True)
    _path(key).write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
