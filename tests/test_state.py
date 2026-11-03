from __future__ import annotations

import json

import pytest
from conftest import page

from uber_eats_scraper.state import escape, queries, script_json, seo_feed, unescape

BACKSLASH = chr(92)


def test_escape_round_trip_keeps_quotes_percent_and_backslashes():
    data = {
        "liked": "86%",
        "html": '<span class="x">A & B</span>',
        "metaJson": json.dumps({"url": "https:" + BACKSLASH + "u002F" + BACKSLASH + "u002Fx"}),
        "path": "C:" + BACKSLASH + "menu",
    }
    raw = escape(json.dumps(data))
    assert '"' not in raw and "<" not in raw and "%5C" in raw and "%25" in raw
    assert json.loads(unescape(raw)) == data


def test_unescape_decodes_each_escape_once():
    # "%255C" is an escaped "%5C" text, not an escaped backslash.
    assert unescape("%255C") == "%5C"
    assert unescape(BACKSLASH + "u0022%25" + BACKSLASH + "u003C") == '"%<'


def test_script_json_reads_both_state_scripts():
    html = page({"getUserV1": {"isLoggedIn": False}}, redux={"seoFeed": {}})
    assert script_json(html, "__REDUX_STATE__") == {"seoFeed": {}}
    assert queries(html) == {"getUserV1": {"isLoggedIn": False}}
    assert script_json("<html></html>", "__REDUX_STATE__") is None


def test_queries_and_seo_feed_raise_value_error_on_other_pages():
    with pytest.raises(ValueError):
        queries("<html><body>Access denied</body></html>")
    with pytest.raises(ValueError):
        seo_feed(page({"getUserV1": {}}, redux={"seoFeed": {}}))


def test_unreadable_state_is_a_value_error():
    html = '<script id="__REDUX_STATE__" type="application/json">{broken</script>'
    with pytest.raises(ValueError):
        script_json(html, "__REDUX_STATE__")
