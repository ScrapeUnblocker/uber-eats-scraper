"""Read the data Uber Eats embeds in its server-rendered pages.

Every page carries two JSON scripts: ``__REACT_QUERY_STATE__`` (the API answers the
page was rendered from: ``getStoreV1``, ``getMenuItemV1``, navigation links) and
``__REDUX_STATE__`` (city, category and dish listings under ``seoFeed``). Inside
them Uber Eats escapes quotes and angle brackets as JSON unicode escapes and
backslashes and percent signs as ``%5C`` and ``%25``; :func:`unescape` undoes that
in one pass so both kinds of escape are decoded exactly once.
"""

from __future__ import annotations

import json
import re
from typing import Any

REACT_QUERY = "__REACT_QUERY_STATE__"
REDUX = "__REDUX_STATE__"

_BACKSLASH = chr(92)
_ESCAPE = re.compile(re.escape(_BACKSLASH) + r"u([0-9a-fA-F]{4})|%(25|5C)")


def _replace(match: re.Match[str]) -> str:
    if match.group(1):
        return chr(int(match.group(1), 16))
    return "%" if match.group(2) == "25" else _BACKSLASH


def unescape(raw: str) -> str:
    """The JSON text inside an Uber Eats state script."""
    return _ESCAPE.sub(_replace, raw)


def escape(text: str) -> str:
    """The inverse of :func:`unescape` (used to build test pages)."""
    out = text.replace("%", "%25").replace(_BACKSLASH, "%5C")
    for ch in '"<>&':
        out = out.replace(ch, f"{_BACKSLASH}u{ord(ch):04X}")
    return out


def script_json(html: str, script_id: str) -> Any:
    """The decoded JSON of the ``<script id=script_id>`` tag, or ``None`` if the page has none."""
    pattern = r'<script[^>]*\bid="' + re.escape(script_id) + r'"[^>]*>\s*(.*?)\s*</script>'
    m = re.search(pattern, html, re.S)
    if not m:
        return None
    try:
        return json.loads(unescape(m.group(1)))
    except json.JSONDecodeError as exc:
        raise ValueError(f"unreadable {script_id} ({exc})") from None


def queries(html: str) -> dict[str, Any]:
    """React Query answers by name, e.g. ``{"getStoreV1": {...}, "getMenuItemV1": {...}}``."""
    state = script_json(html, REACT_QUERY)
    if not isinstance(state, dict):
        raise ValueError("no Uber Eats page data (the page is not a rendered ubereats.com page)")
    out: dict[str, Any] = {}
    for query in state.get("queries") or []:
        key = query.get("queryKey") or []
        data = (query.get("state") or {}).get("data")
        if key and isinstance(key[0], str) and key[0] not in out and data is not None:
            out[key[0]] = data
    return out


def seo_feed(html: str) -> tuple[str, list[dict[str, Any]]]:
    """``(path, elements)`` of the listing a city, category, dish or chain page renders."""
    state = script_json(html, REDUX)
    feed = (state or {}).get("seoFeed") or {}
    for path, value in feed.items():
        elements = ((value or {}).get("data") or {}).get("elements")
        if isinstance(elements, list):
            return path, elements
    raise ValueError("no listing data on the page (not a city, category, dish or chain page)")
