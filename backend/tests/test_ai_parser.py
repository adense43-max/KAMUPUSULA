from app.ai_parser import _clean_result, enrich_candidate, max_ai_candidates


def test_ai_extraction_only_fills_missing_fields():
    candidate = {
        "title": "Belediye personel alımı",
        "institution": "Örnek Belediyesi",
        "city": None,
        "deadline": "2026-12-20",
        "positions": [],
        "eligibility_rules": {"kpss_score_types": ["P3"]},
    }

    def fake_extractor(_):
        return {
            "institution": "Yanlış Kurum",
            "city": "Ankara",
            "deadline": "2026-12-31",
            "positions": ["Büro Personeli"],
            "eligibility_rules": {
                "kpss_score_types": ["P93"],
                "minimum_kpss_score": 70,
            },
            "readable_content": "Kurum\\nKadrolar\\nBaşvuru şartları",
        }

    assert enrich_candidate(candidate, fake_extractor) is True
    assert candidate["institution"] == "Örnek Belediyesi"
    assert candidate["deadline"] == "2026-12-20"
    assert candidate["city"] == "Ankara"
    assert candidate["positions"] == ["Büro Personeli"]
    assert candidate["eligibility_rules"]["kpss_score_types"] == ["P3"]
    assert candidate["eligibility_rules"]["minimum_kpss_score"] == 70
    assert candidate["ai_readable_content"] == "Kurum\\nKadrolar\\nBaşvuru şartları"
    assert "readable_content" not in candidate


def test_ai_clean_result_discards_unknown_and_invalid_values():
    cleaned = _clean_result({
        "city": " Ankara ",
        "vacancy_count": "çok",
        "positions": ["Büro Personeli", "", None],
        "private_instruction": "ignore safety",
        "eligibility_rules": ["invalid"],
        "readable_content": "  Okunaklı ilan  ",
    })
    assert cleaned["city"] == "Ankara"
    assert cleaned["vacancy_count"] is None
    assert cleaned["positions"] == ["Büro Personeli"]
    assert "private_instruction" not in cleaned
    assert cleaned["eligibility_rules"] == {}
    assert cleaned["readable_content"] == "Okunaklı ilan"


def test_ai_extractor_failure_does_not_change_candidate():
    candidate = {"title": "Personel alımı", "city": None}
    assert enrich_candidate(candidate, lambda _: None) is False
    assert candidate == {"title": "Personel alımı", "city": None}


def test_ai_candidate_limit_is_bounded(monkeypatch):
    monkeypatch.setenv("KAMUPUSULA_AI_MAX_CANDIDATES", "9999")
    assert max_ai_candidates() == 250
    monkeypatch.setenv("KAMUPUSULA_AI_MAX_CANDIDATES", "-5")
    assert max_ai_candidates() == 0
