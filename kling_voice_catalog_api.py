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
_cache: OrderedDict[Tuple[str, str, int], Tuple[float, list]] = OrderedDict()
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


def get_catalog(payload: dict) -> dict:
    """Side-effect-free apart from authenticated GETs and short-lived catalog cache.

    The Kling API key is neither logged nor included in JSON responses. Cached
    entries are partitioned by a digest of the key; no cross-account mixing.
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
            cached = True
        else:
            rows = None
            cached = False
    if rows is None:
        # Official Kling voice management API supports pageSize up to 1000.
        # Only the first page is needed for standard stock voice libraries.
        rows = _fetch_voices(auth, source, page_num=1, page_size=page_size)
        # Bound local memory and serialized output even for unexpected responses.
        rows = list(rows[: 2 * MAX_VOICES_PER_SOURCE])
        with _lock:
            _cache[cache_key] = (time.monotonic() + CACHE_SECONDS, rows)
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
        except Kling3APIError as exc:
            # Do not echo raw upstream error text or credentials to clients.
            status = 403 if exc.status_code in (401, 403) else 502
            return web.json_response(
                {"error": "Kling rejected the Voice Library request. "
                          "Check API key, access rights and voice entitlements.",
                 "upstream_status": exc.status_code},
                status=status, headers={"Cache-Control": "no-store"},
            )
        except Exception:
            # Never leak tokens, URLs or traceback details via an HTTP response.
            return web.json_response(
                {"error": "Unable to load Kling voices. Check the ComfyUI server logs."},
                status=502, headers={"Cache-Control": "no-store"},
            )

    _registered = True
