"""Phase 3, engine side: safe rules, drift, imports, stored keys, looking before collecting."""
import io

import httpx
import pytest
from pydantic import ValidationError

from data_engine.acquisition.connectors.api_connector import ApiConnector
from data_engine.acquisition.connectors.file_connector import FileConnector, read_table
from data_engine.acquisition.discovery import probe, sitemap_links
from data_engine.acquisition.extraction import PageRules, Profile, RuleField, drift, simplify_html, try_rules, visual_change
from data_engine.common.storage import LocalStorage

HTML = "<ul><li class=p><b>A</b><i data-v='10'>10 MAD</i></li><li class=p><b>B</b></li></ul><script>steal()</script>"


def rules(base="li.p", **fields):
    return PageRules(base_selector=base, fields=[RuleField(name=k, **v) for k, v in fields.items()])


def test_rules_read_text_and_attributes():
    out = try_rules(rules(name={"selector": "b"}, price={"selector": "i", "type": "attribute", "attribute": "data-v"}), HTML, ("name",))
    assert out.usable and out.rows == [{"name": "A", "price": "10"}, {"name": "B", "price": None}] and out.filled == 0.75


@pytest.mark.parametrize("bad", [{"type": "computed", "expression": "__import__('os')"}, {"type": "text", "transform": "x"}, {"type": "attribute"}])
def test_rules_accept_nothing_but_plain_selectors(bad):
    with pytest.raises(ValidationError):
        RuleField(name="x", **bad)


def test_unusable_rules_say_why():
    assert "no item" in try_rules(rules("div.none", name={"selector": "b"}), HTML).problems[0]
    assert "invalid selector" in try_rules(rules("li[[", name={"selector": "b"}), HTML).problems[0]
    assert "is empty" in try_rules(rules(name={"selector": "u"}), HTML, ("name",)).problems[0]
    assert "steal" not in simplify_html(HTML)


def test_drift_is_a_broken_layout_not_a_smaller_shop():
    full = Profile.of([{"n": "a", "p": 1}] * 10)
    assert drift(full, Profile.of([])) and drift(full, Profile.of([{"n": "a", "p": None}] * 10))
    assert drift(full, Profile.of([{"n": "a", "p": 1}] * 3)) is None and drift(None, full) is None
    assert Profile.of([{"a": 1}, {"a": 2}]) == Profile.of([{"a": 2}, {"a": 1}])       # order does not matter


def test_visual_change():
    from PIL import Image

    def png(colour, h=100):
        out = io.BytesIO()
        Image.new("RGB", (100, h), colour).save(out, "PNG")
        return out.getvalue()
    assert visual_change(png("white"), png("white")) == 0 and visual_change(png("white"), png("black")) == 1
    assert visual_change(b"broken", png("white")) is None


def test_tables_from_csv_and_excel():
    import openpyxl
    book = openpyxl.Workbook()
    book.active.append(["Name", "Price "])
    book.active.append(["A", 10])
    data = io.BytesIO()
    book.save(data)
    assert read_table(data.getvalue(), "x.xlsx") == [{"name": "A", "price": 10}]
    assert read_table("Name;Prix\nThéière;1 299,00\n;\n".encode("cp1252"), "x.csv") == [{"name": "Théière", "prix": "1 299,00"}]
    with pytest.raises(ValueError, match="not a readable Excel"):
        read_table(b"no", "x.xlsx")


async def _fetch_other(tmp_path):
    store = LocalStorage(tmp_path)
    store.put("imports/theirs/a.csv", b"name\nsecret")
    return [await FileConnector(store, "imports/mine/").fetch(u) for u in ("imports/theirs/a.csv", "imports/mine/../theirs/a.csv")]


def test_a_file_of_another_project_is_refused(tmp_path):
    import asyncio
    assert all(not r.ok and not r.items for r in asyncio.run(_fetch_other(tmp_path)))


def test_stored_keys_go_to_their_host_only_and_are_never_kept(monkeypatch):
    import asyncio
    seen = []

    def answer(request):
        seen.append(request)
        return httpx.Response(200, json={"echo": request.url.params.get("key"), "items": [{"n": request.url.params.get("key")}]})
    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **k: real(transport=httpx.MockTransport(answer)))
    api = ApiConnector(None, {"yt": ("api.example.com", "s3cret-value")})
    schema = {"params": {"key": "${credential.yt}"}, "items_path": "items"}
    ok = asyncio.run(api.fetch("https://api.example.com/v1", extraction_schema=schema))
    assert ok.ok and seen[0].url.params["key"] == "s3cret-value"
    assert "s3cret" not in ok.html and ok.items == [{"n": "[key]"}]
    for url, why in (("https://evil.example/v1", "may not be sent"), ("http://api.example.com/v1", "https")):
        r = asyncio.run(api.fetch(url, extraction_schema=schema))
        assert not r.ok and why in r.error
    assert len(seen) == 1
    assert "does not exist" in asyncio.run(api.fetch("https://api.example.com", extraction_schema={"params": {"k": "${credential.no}"}})).error


def test_probe_reports_robots_reachability_and_kind(demo_site, monkeypatch):
    monkeypatch.setenv("SSRF_ALLOW_HOSTS", "127.0.0.1")
    found = {p.url.removeprefix(demo_site): p for p in probe([f"{demo_site}/{x}" for x in ("novatel.html", "news.xml", "private/x.html", "missing.html")]
                                                             + ["http://169.254.169.254/latest"])}
    assert found["/novatel.html"].usable and found["/novatel.html"].kind == "page" and found["/novatel.html"].title
    assert found["/news.xml"].kind == "feed"
    assert found["/private/x.html"].robots == "blocked" and found["/private/x.html"].status_code is None
    assert not found["/missing.html"].reachable and found["/missing.html"].status_code == 404
    assert found["http://169.254.169.254/latest"].robots == "unsafe"


def test_sitemaps_are_read_safely():
    assert sitemap_links("<urlset><url><loc> https://a.example/x </loc></url></urlset>") == ["https://a.example/x"]
    assert sitemap_links('<!DOCTYPE x [<!ENTITY a "b">]><urlset><loc>&a;</loc></urlset>') == []
