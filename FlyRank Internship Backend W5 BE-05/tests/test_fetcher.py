from pathlib import Path

import fetcher

PAGE_URL = "https://books.toscrape.com/catalogue/page-1.html"
HTML = '<html><meta charset="utf-8"><p class="price_color">£51.77</p></html>'


class FakeResponse:
    """Mimic Requests: no header charset means ISO-8859-1 unless we override it."""

    status_code = 200
    content = HTML.encode("utf-8")
    encoding = None

    @property
    def text(self) -> str:
        return self.content.decode(self.encoding or "ISO-8859-1")


def test_fetch_declares_utf8_and_sends_identifying_headers(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(fetcher, "CACHE_DIR", tmp_path)
    calls = []

    def fake_get(url: str, **kwargs):
        calls.append((url, kwargs))
        return FakeResponse()

    monkeypatch.setattr(fetcher.requests, "get", fake_get)
    result = fetcher.fetch(PAGE_URL)

    assert result.html == HTML
    assert "£51.77" in result.html
    assert not result.from_cache
    assert calls[0][0] == PAGE_URL
    assert calls[0][1]["headers"]["User-Agent"].startswith("FlyRankInternship-A9/")
    assert calls[0][1]["timeout"] == fetcher.TIMEOUT_SECONDS

    cached = fetcher.fetch(PAGE_URL)
    assert cached.from_cache
    assert cached.html == HTML
    assert len(calls) == 1  # the second read never touched the network
