from uuid import uuid4

import pytest

from sentinelle_contracts import ExtractedRecord, ProjectConfig, UnsafeURLError, validate_url


def test_record_hash_is_stable():
    kw = dict(execution_id=uuid4(), project_id=uuid4(), config_version=1, source_id=uuid4(),
              source_url="https://x.test", raw_storage_key="k")
    a = ExtractedRecord(fields={"price": "10", "name": "A"}, **kw)
    b = ExtractedRecord(fields={"name": "A", "price": "10"}, **kw)
    assert a.content_hash == b.content_hash


def test_default_config_has_competitor_comparison():
    assert ProjectConfig().analysis.modules[0].value == "competitor_comparison"


@pytest.mark.parametrize("url", [
    "http://169.254.169.254/latest/meta-data/",   # cloud metadata
    "http://127.0.0.1/admin",                     # loopback
    "http://10.0.0.5/",                           # private network
    "ftp://example.com/file",                     # bad scheme
    "http://user:pass@example.com/",              # credentials
    "http://example.com:8080/",                   # odd port
])
def test_unsafe_urls_are_refused(url):
    with pytest.raises(UnsafeURLError):
        validate_url(url)


def test_demo_allow_list(monkeypatch):
    monkeypatch.setenv("SSRF_ALLOW_HOSTS", "demo-sites")
    assert validate_url("http://demo-sites/novatel.html", resolve=False)


@pytest.mark.parametrize("url", [
    "http://100.64.0.1/",                         # carrier-grade NAT: not "private" for Python
    "http://[::ffff:127.0.0.1]/",                 # IPv4 loopback written as IPv6
    "http://[64:ff9b::7f00:1]/",                  # loopback through NAT64
    "http://[::1]/", "http://0.0.0.0/", "http://2130706433/",
    "http://example.com:99999/",
])
def test_disguised_addresses_are_refused(url):
    with pytest.raises(UnsafeURLError):
        validate_url(url)
