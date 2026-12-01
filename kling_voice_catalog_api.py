"""Read-only Kling voice catalog endpoint for ComfyUI's frontend.

Automatically lists official stock and account custom voices without Queue.
Calls the Kling API server-side; never creates a paid task or generates video.
HTTP POST (not GET) avoids placing the optional user API key in a URL.
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import time
from collections import OrderedDict
from threading import Lock
from typing import Dict, Tuple

try:
    from .kling_voice_nodes import SOURCES, _fetch_voices
    from .kling3_full import Kling3APIError
except ImportError:
    from kling_voice_nodes import SOURCES, _fetch_voices
    from kling3_full import Kling3APIError

ROUTE = "/kling_direct/voices/catalog"
CACHE_SECONDS = 120
MAX_CACHE_ITEMS = 64
MAX_VOICES_PER_SOURCE = 1000
KLING_PAGE_SIZE = 30  # Conservative default; large 1000-item GETs can be rejected.
_cache: OrderedDict[Tuple[str, str, int], Tuple[float, list, list]] = OrderedDict()
_lock = Lock()
_registered = False


def _parse_catalog_request(payload: dict) -> tuple[dict, str, int, str, bool]:
    """Strictly permit read-only voice listing; no caller-provided base URL."""
    if not isinstance(payload, dict):
        raise ValueError("Invalid voice catalog request.")
    source = payload.get("source", SOURCES[0])
    if not isinstance(source, str) or source not in SOURCES:
        raise ValueError("Choose Kling stock voices, My custom voices or All voices.")
    page_size = payload.get("page_size", MAX_VOICES_PER_SOURCE)
    if type(page_size) is not int or not 1 <= page_size <= MAX_VOICES_PER_SOURCE:
        raise ValueError("page_size must be between 1 and 1000.")
    value = payload.get("api_key", "")
    if not isinstance(value, str) or len(value) > 1024:
        raise ValueError("Invalid API key format.")
    key = value.strip() or os.environ.get("KLING_API_KEY", "").strip()
    if not key:
        raise PermissionError(
            "No Kling API key available. Connect a Kling API Key node with an API key, "
            "or configure KLING_API_KEY on the ComfyUI server."
        )
    needle = payload.get("name_filter", "")
    if not isinstance(needle, str) or len(needle) > 128:
        raise ValueError("name_filter must be 128 characters or less.")
    refresh = payload.get("refresh", False)
    if type(refresh) is not bool:
        raise ValueError("refresh must be true or false.")
    # Only official Singapore endpoint: never accept arbitrary base_url from web clients.
    return {"api_key": key}, source, page_size, needle.strip().casefold(), refresh


def _issue(source, exc):
    """Expose only safe status/code metadata; never upstream error body or API key."""
    http = getattr(exc, "status_code", None)
    code = getattr(exc, "code", None)
    return {
        "source": source,
        "http_status": http if isinstance(http, int) else None,
        "service_code": code if isinstance(code, int) else None,
    }


def _issue_text(issue):
    source = "Stock voices" if issue["source"] == "stock" else "Custom voices"
    http = issue.get("http_status")
    code = issue.get("service_code")
    details = []
    if http is not None:
        details.append(f"HTTP {http}")
    if code is not None:
        details.append(f"code {code}")
    suffix = " (" + ", ".join(details) + ")" if details else ""
    hint = ""
    if http == 401:
        hint = " Invalid API key or authentication."
    elif http == 403 or code == 1103:
        hint = " Voice API access may be restricted for this key."
    elif http == 400 or code in (1200, 1201):
        hint = " Kling rejected the listing parameters."
    elif http == 404 or code in (1202, 1203):
        hint = " Voice listing endpoint not available."
    elif http == 429:
        hint = " Rate limit or resource restriction."
    return f"{source}{suffix}.{hint}"


class VoiceCatalogLookupError(RuntimeError):
    def __init__(self, issues):
        self.issues = list(issues)
        super().__init__("; ".join(_issue_text(item) for item in self.issues))


def _read_catalog(auth, source, max_voices):
    """Query each voice source separately so 'All voices' is partially usable.

    Use small paginated GET requests rather than a single pageSize=1000 GET.
    Stop after the last partial page, duplicate results or max_voices entries.
    """
    sources = []
    if source in (SOURCES[0], SOURCES[2]):
        sources.append(("stock", SOURCES[0]))
    if source in (SOURCES[1], SOURCES[2]):
        sources.append(("custom", SOURCES[1]))
    rows, issues, succeeded = [], [], 0
    for kind, selected_source in sources:
        seen = set()
        page_num = 1
        while len(seen) < max_voices:
            chunk_size = min(KLING_PAGE_SIZE, max_voices - len(seen))
            try:
                page_rows = _fetch_voices(
                    auth, selected_source, page_num=page_num, page_size=chunk_size
                )
            except Kling3APIError as exc:
                issues.append(_issue(kind, exc))
                break
            succeeded += 1
            added = 0
            for row in page_rows:
                voice_id = str(row.get("voice_id") or "")
                if not voice_id or voice_id in seen:
                    continue
                seen.add(voice_id)
                rows.append(row)
                added += 1
            if len(page_rows) < chunk_size or added == 0:
                break
            page_num += 1
    if not succeeded and issues:
        raise VoiceCatalogLookupError(issues)
    return rows, issues


def get_catalog(payload: dict) -> dict:
    """Get read-only catalog with account-keyed caching and partial errors.

    The Kling API key is never logged or returned. One inaccessible endpoint
    cannot prevent the other voice library from being shown.
    """
    auth, source, page_size, filter_term, refresh = _parse_catalog_request(payload)
    digest = hashlib.sha256(auth["api_key"].encode("utf-8")).hexdigest()
    cache_key = (digest, source, page_size)
    now = time.monotonic()
    with _lock:
        item = _cache.get(cache_key)
        if item and item[0] > now and not refresh:
            _cache.move_to_end(cache_key)
            rows = list(item[1])
            issues = list(item[2])
            cached = True
        else:
            rows, issues = None, [], False
            cached = False
    if rows is None:
        rows, issues = _read_catalog(auth, source, max_voices=page_size)
        # Cache partially successful lists briefly so missing permission
        # can be rechecked soon; fully successful lists retain 120s TTL.
        ttl = 30 if issues else CACHE_SECONDS
        with _lock:
            _cache[cache_key] = (time.monotonic() + ttl, rows, issues)
            _cache.move_to_end(cache_key)
            while len(_cache) > MAX_CACHE_ITEMS:
                _cache.popitem(last=False)
    if filter_term:
        rows = [r for r in rows if filter_term in str(r["voice_name"]).casefold()]
    return {
        "voices": rows,
        "count": len(rows),
        "cached": cached,
        "source": source,
        "warnings": issues,
        "partial": bool(issues),
    }

def register_routes():
    """Called from __init__.py when ComfyUI's PromptServer exists."""
    global _registered
    if _registered:
        return
    try:
        from aiohttp import web
        from server import PromptServer
    except ImportError:
        # Running unit tests without a ComfyUI server.
        return
    server = getattr(PromptServer, "instance", None)
    if server is None:
        return

    @server.routes.post(ROUTE)
    async def kling_voice_catalog_http(request):
        if request.content_type != "application/json":
            return web.json_response({"error": "Only JSON requests are supported."}, status=415,
                                     headers={"Cache-Control": "no-store"})
        if request.content_length is not None and request.content_length > 4096:
            return web.json_response({"error": "Request too large."}, status=413,
                                     headers={"Cache-Control": "no-store"})
        try:
            payload = await request.json()
            # Existing Kling client uses blocking requests; run in a thread to
            # avoid freezing ComfyUI's aiohttp server and UI.
            result = await asyncio.to_thread(get_catalog, payload)
            return web.json_response(result, headers={"Cache-Control": "no-store"})
        except PermissionError as exc:
            return web.json_response({"error": str(exc)}, status=401,
                                     headers={"Cache-Control": "no-store"})
        except ValueError as exc:
            return web.json_response({"error": str(exc)}, status=400,
                                     headers={"Cache-Control": "no-store"})
        except VoiceCatalogLookupError as exc:
            # Show endpoint and Kling's HTTP/service code, never the API key
            # or upstream message (which could contain private request data).
            status = 403 if any(i.get("http_status") in (401, 403) for i in exc.issues) else 502
            return web.json_response(
                {"error": "Kling Voice Library: " + str(exc),
                 "warnings": exc.issues},
                status=status, headers={"Cache-Control": "no-store"},
            )
        except Kling3APIError as exc:
            issue = _issue("stock/custom", exc)
            return web.json_response(
                {"error": "Kling Voice Library: " + _issue_text(issue),
                 "warnings": [issue]},
                status=403 if exc.status_code in (401, 403) else 502,
                headers={"Cache-Control": "no-store"},
            )
        except Exception:
            # Never leak tokens, URLs or traceback details via an HTTP response.
            return web.json_response(
                {"error": "Unable to load Kling voices. Check the ComfyUI server logs."},
                status=502, headers={"Cache-Control": "no-store"},
            )

    _registered = True
