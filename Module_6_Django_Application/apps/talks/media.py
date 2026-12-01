"""
Real TED Talk thumbnail and embed player URL resolution using TED's official oEmbed API
with persistent local JSON caching and non-blocking fallbacks.
"""

from __future__ import annotations

import json
import logging
import threading
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import requests

logger = logging.getLogger(__name__)

_CACHE_FILE = Path(__file__).resolve().parent / "ted_media_cache.json"
_CACHE_LOCK = threading.Lock()
_MEMORY_CACHE: Optional[Dict[str, Dict[str, str]]] = None


def _load_cache() -> Dict[str, Dict[str, str]]:
    global _MEMORY_CACHE
    with _CACHE_LOCK:
        if _MEMORY_CACHE is not None:
            return _MEMORY_CACHE
        if _CACHE_FILE.exists():
            try:
                with open(_CACHE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    _MEMORY_CACHE = data
                    return _MEMORY_CACHE
            except Exception as exc:
                logger.warning("Failed to read TED media cache: %s", exc)
        _MEMORY_CACHE = {}
        return _MEMORY_CACHE


def _save_cache(cache: Dict[str, Dict[str, str]]) -> None:
    with _CACHE_LOCK:
        try:
            _CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = _CACHE_FILE.with_suffix(".tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(cache, f, indent=2)
            tmp_path.replace(_CACHE_FILE)
        except Exception as exc:
            logger.warning("Failed to save TED media cache: %s", exc)


def derive_fallback_embed_url(talk_url: str) -> str:
    """Derive a best-effort TED embed URL from a canonical www.ted.com talk URL."""
    if not talk_url:
        return ""
    cleaned = str(talk_url).strip()
    if "/talks/" in cleaned:
        slug = cleaned.split("/talks/", 1)[1].split("?", 1)[0].strip("/")
        if slug:
            return f"https://embed.ted.com/talks/{slug}"
    return ""


def _extract_iframe_src(html_snippet: str) -> str:
    if not html_snippet:
        return ""
    marker = 'src="'
    idx = html_snippet.find(marker)
    if idx == -1:
        return ""
    start = idx + len(marker)
    end = html_snippet.find('"', start)
    if end == -1:
        return ""
    return html_snippet[start:end]


def fetch_ted_oembed(talk_url: str, timeout: float = 4.0) -> Optional[Dict[str, str]]:
    """Query TED's official oEmbed endpoint for canonical embed URL and HD thumbnail."""
    if not talk_url:
        return None
    oembed_url = (
        "https://www.ted.com/services/v1/oembed.json?url="
        + urllib.parse.quote(str(talk_url).strip(), safe="")
    )
    try:
        resp = requests.get(
            oembed_url,
            headers={"User-Agent": "TEDMind/1.0 (+https://www.ted.com)"},
            timeout=timeout,
        )
        if resp.status_code != 200:
            return None
        payload = resp.json()
        thumb = str(payload.get("thumbnail_url") or "").strip()
        embed_url = _extract_iframe_src(str(payload.get("html") or ""))
        if not embed_url:
            embed_url = derive_fallback_embed_url(talk_url)
        if thumb or embed_url:
            return {
                "thumbnail_url": thumb,
                "embed_url": embed_url,
            }
    except Exception as exc:
        logger.debug("TED oEmbed fetch failed for %s: %s", talk_url, exc)
    return None


def get_cached_talk_media(talk_id: int, talk_url: str = "") -> Dict[str, str]:
    """Return cached thumbnail/embed URLs synchronously without network blocking."""
    cache = _load_cache()
    key = str(talk_id)
    entry = cache.get(key)
    fallback_embed = derive_fallback_embed_url(talk_url)
    if entry:
        return {
            "thumbnail_url": entry.get("thumbnail_url", ""),
            "embed_url": entry.get("embed_url") or fallback_embed,
        }
    return {
        "thumbnail_url": "",
        "embed_url": fallback_embed,
    }


def resolve_talk_media(talk_id: int, talk_url: str = "", allow_network: bool = True) -> Dict[str, str]:
    """Return cached media or resolve from TED oEmbed if missing."""
    cache = _load_cache()
    key = str(talk_id)
    if key in cache and cache[key].get("thumbnail_url") and cache[key].get("embed_url"):
        return dict(cache[key])

    if allow_network and talk_url:
        fetched = fetch_ted_oembed(talk_url)
        if fetched:
            with _CACHE_LOCK:
                cache[key] = fetched
            _save_cache(cache)
            return fetched

    return get_cached_talk_media(talk_id, talk_url)


def resolve_talks_media_batch(
    talks: Iterable[Dict[str, Any]],
    allow_network: bool = True,
    max_workers: int = 8,
) -> Dict[int, Dict[str, str]]:
    """Concurrently resolve media for a batch of talks and persist newly cached items."""
    cache = _load_cache()
    results: Dict[int, Dict[str, str]] = {}
    missing: List[Dict[str, Any]] = []

    for talk in talks:
        tid = int(talk["talk_id"])
        key = str(tid)
        if key in cache and cache[key].get("thumbnail_url") and cache[key].get("embed_url"):
            results[tid] = dict(cache[key])
        else:
            missing.append(talk)

    if allow_network and missing:
        updated = False

        def _worker(t: Dict[str, Any]):
            tid = int(t["talk_id"])
            fetched = fetch_ted_oembed(t.get("url", ""))
            return tid, fetched, t.get("url", "")

        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            for tid, fetched, t_url in pool.map(_worker, missing):
                if fetched:
                    with _CACHE_LOCK:
                        cache[str(tid)] = fetched
                    results[tid] = fetched
                    updated = True
                else:
                    results[tid] = get_cached_talk_media(tid, t_url)

        if updated:
            _save_cache(cache)
    else:
        for t in missing:
            tid = int(t["talk_id"])
            results[tid] = get_cached_talk_media(tid, t.get("url", ""))

    return results


def attach_cached_media(talks: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """Return shallow-copied talk dicts enriched with cached thumbnail_url and embed_url."""
    if not talks:
        return []
    enriched: List[Dict[str, Any]] = []
    for talk in talks:
        tid = talk.get("talk_id")
        if tid is None:
            enriched.append(talk)
            continue
        media = get_cached_talk_media(int(tid), talk.get("url", ""))
        item = dict(talk)
        item["thumbnail_url"] = media["thumbnail_url"]
        item["embed_url"] = media["embed_url"]
        enriched.append(item)
    return enriched
