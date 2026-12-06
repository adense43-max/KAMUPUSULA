from app import official_web_search


def test_filter_official_urls_rejects_aggregators_and_insecure_urls():
    urls = official_web_search._filter_official_urls([
        "https://kurum.gov.tr/duyuru/1",
        "https://universite.edu.tr/ilan/2",
        "https://ilan.example/3",
        "http://kurum.gov.tr/4",
        "https://kurum.gov.tr.evil.example/5",
    ])
    assert urls == ["https://kurum.gov.tr/duyuru/1", "https://universite.edu.tr/ilan/2"]


def test_official_url_discovery_uses_exa_and_never_calls_groq_browser_search(monkeypatch):
    monkeypatch.setattr(
        official_web_search, "discover_official_sources",
        lambda listing, timeout=45: ([{"url": "https://kurum.gov.tr/duyuru", "text": "resmî metin"}], None),
    )
    def unexpected(*args, **kwargs):
        raise AssertionError("fallback search should not run when Exa finds official pages")
    monkeypatch.setattr(official_web_search, "_bing_rss_candidates", unexpected)
    urls, error = official_web_search.discover_official_urls({"title": "Personel alımı"})
    assert error is None
    assert urls == ["https://kurum.gov.tr/duyuru"]


def test_exa_search_returns_only_official_extracted_text(monkeypatch):
    captured = {}
    monkeypatch.setattr(
        "app.secret_store.get_provider_api_key",
        lambda provider: "exa-test-key" if provider == "exa" else "",
    )
    def fake_response(request, timeout):
        import json
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["key"] = request.get_header("X-api-key")
        return {"results": [
            {"url": "https://kurum.gov.tr/duyuru/personel", "title": "Personel alımı",
             "text": "Başvurular 10 Aralık tarihinde başlayacaktır."},
            {"url": "https://aggregator.example/ilan", "title": "Kopya",
             "text": "Bu kaynak kabul edilmemeli."},
        ]}
    monkeypatch.setattr(official_web_search, "_read_json_response", fake_response)
    sources, error = official_web_search.discover_official_sources(
        {"title": "Personel alımı", "institution": "Örnek Kurum"}
    )
    assert error is None
    assert len(sources) == 1
    assert sources[0]["url"] == "https://kurum.gov.tr/duyuru/personel"
    assert "10 Aralık" in sources[0]["text"]
    assert captured["payload"]["contents"]["text"]["maxCharacters"] == 12000
    assert captured["payload"]["includeDomains"] == ["*.gov.tr", "*.edu.tr", "*.bel.tr", "*.k12.tr"]
    assert "site:gov.tr" not in captured["payload"]["query"]
    assert captured["key"] == "exa-test-key"
