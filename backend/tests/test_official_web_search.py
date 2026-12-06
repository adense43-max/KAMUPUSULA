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


def test_search_is_skipped_without_groq_key(monkeypatch):
    monkeypatch.setattr(
        official_web_search,
        "configured_providers",
        lambda: ({"groq": ""}, []),
    )
    urls, error = official_web_search.discover_official_urls({"title": "Personel alımı"})
    assert urls == []
    assert error is None
