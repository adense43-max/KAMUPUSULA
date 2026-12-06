from app import official_web_search


def test_search_returns_only_trusted_https_urls(monkeypatch):
    monkeypatch.setattr(
        official_web_search,
        "configured_providers",
        lambda: ({"groq": "secret-test-key"}, ["groq"]),
    )
    monkeypatch.setattr(
        official_web_search,
        "_read_json_response",
        lambda request, timeout: {
            "choices": [{"message": {"content": '{"official_urls": ['
                '"https://ornek.gov.tr/duyuru/1",'
                '"https://www.ornek.edu.tr/ilan/2",'
                '"https://job-aggregator.example/ilan/3",'
                '"http://ornek.gov.tr/guvensiz"]}'}}],
        },
    )
    urls, error = official_web_search.discover_official_urls(
        {"title": "Personel alımı", "institution": "Örnek Kurum"}
    )
    assert error is None
    assert urls == [
        "https://ornek.gov.tr/duyuru/1",
        "https://www.ornek.edu.tr/ilan/2",
    ]


def test_search_uses_keyless_fallback_without_groq_key(monkeypatch):
    monkeypatch.setattr(
        official_web_search,
        "configured_providers",
        lambda: ({"groq": ""}, []),
    )
    monkeypatch.setattr(
        official_web_search,
        "_bing_candidates",
        lambda listing: ([], "Bing blocked"),
    )
    monkeypatch.setattr(
        official_web_search,
        "_google_candidates",
        lambda listing: ([], "Google blocked"),
    )
    monkeypatch.setattr(
        official_web_search,
        "_yahoo_candidates",
        lambda listing: ([], "Yahoo blocked"),
    )
    monkeypatch.setattr(
        official_web_search,
        "_duckduckgo_candidates",
        lambda listing: (["https://ornek.gov.tr/duyuru/1", "https://example.com/x"], None),
    )
    urls, error = official_web_search.discover_official_urls({"title": "Personel alımı"})
    assert urls == ["https://ornek.gov.tr/duyuru/1"]
    assert error is None


def test_groq_search_does_not_open_secondary_source_url(monkeypatch):
    captured = {}
    monkeypatch.setattr(
        official_web_search,
        "configured_providers",
        lambda: ({"groq": "secret-test-key"}, ["groq"]),
    )

    def capture_request(request, timeout):
        import json
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        return {"choices": [{"message": {"content": '{"official_urls":["https://kurum.gov.tr/duyuru"]}'}}]}

    monkeypatch.setattr(official_web_search, "_read_json_response", capture_request)
    urls, error = official_web_search.discover_official_urls({
        "title": "Personel alımı",
        "institution": "Örnek Kurum",
        "source_url": "https://memurobotu.com/ilanlar/ornek",
    })
    prompt = captured["payload"]["messages"][1]["content"]
    assert "memurobotu.com" not in prompt
    assert "Mevcut ilan bağlantısını açmaya çalışma" in prompt
    assert urls == ["https://kurum.gov.tr/duyuru"]
    assert error is None


def test_exa_search_returns_official_extracted_text(monkeypatch):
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
    assert captured["key"] == "exa-test-key"
