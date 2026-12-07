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
    assert candidate["positions"] == []
    assert candidate["eligibility_rules"]["kpss_score_types"] == ["P3"]
    assert "minimum_kpss_score" not in candidate["eligibility_rules"]
    assert "ai_readable_content" not in candidate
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
    assert "positions" not in cleaned
    assert "private_instruction" not in cleaned
    assert cleaned["eligibility_rules"] == {}
    assert "readable_content" not in cleaned


def test_ai_extractor_failure_does_not_change_candidate():
    candidate = {"title": "Personel alımı", "city": None}
    assert enrich_candidate(candidate, lambda _: None) is False
    assert candidate == {"title": "Personel alımı", "city": None}


def test_notice_summarizer_returns_only_valid_summary(monkeypatch):
    import json
    from app import ai_parser

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    captured = {}

    class FakeResponse:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, _limit):
            result = {"summary": "İlanın özeti: Kurum belirtilen kadro için personel alımı yapacaktır. Başvuru şartları resmî PDF'de açıklanmıştır."}
            return json.dumps({"choices":[{"message":{"content":json.dumps(result, ensure_ascii=False)}}]}).encode()

    def fake_urlopen(request, timeout):
        captured["payload"] = json.loads(request.data.decode())
        return FakeResponse()

    monkeypatch.setattr(ai_parser, "urlopen", fake_urlopen)
    summary = ai_parser.summarize_notice(
        {"title":"Personel alımı","institution":"Örnek Kurum","vacancy_count":3},
        "Resmî ilan metni. " * 30
    )
    assert "Kurum" in summary
    assert captured["payload"]["response_format"] == {"type":"json_object"}
    assert "özgün" in captured["payload"]["messages"][0]["content"].lower()


def test_notice_summarizer_skips_without_api_key(monkeypatch):
    from app import ai_parser
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert ai_parser.summarize_notice({"title":"Personel alımı"}, "x" * 500) is None


def test_ai_candidate_limit_is_bounded(monkeypatch):
    monkeypatch.setenv("KAMUPUSULA_AI_MAX_CANDIDATES", "9999")
    assert max_ai_candidates() == 250
    monkeypatch.setenv("KAMUPUSULA_AI_MAX_CANDIDATES", "-5")
    assert max_ai_candidates() == 0


def test_free_rule_parser_extracts_explicit_listing_facts_and_readable_content():
    from app.ai_parser import enrich_candidate_with_rules

    candidate = {
        "title": "Örnek Kurum 12 Personel Alımı",
        "institution": "Örnek Kurum",
        "description": (
            "Görev yeri: Ankara. Kontenjan: 12. "
            "Başvuru başlangıç tarihi: 1 Aralık 2026. "
            "Son başvuru tarihi: 20 Aralık 2026. "
            "Lisans mezunu olmak. KPSS P3 puan türünden en az 70 puan. "
            "2024 KPSS yılı esas alınacaktır."
        ),
        "positions": ["Büro Personeli"],
        "eligibility_rules": {},
    }

    assert enrich_candidate_with_rules(candidate) is True
    assert candidate["city"] == "Ankara"
    assert candidate["vacancy_count"] == 12
    assert candidate["application_start_date"] == "2026-12-01"
    assert candidate["application_end_date"] == "2026-12-20"
    assert candidate["deadline"] == "2026-12-20"
    assert candidate["eligibility_rules"]["education_levels"] == ["Lisans"]
    assert candidate["eligibility_rules"]["kpss_score_types"] == ["P3"]
    assert candidate["eligibility_rules"]["minimum_kpss_score"] == 70
    assert candidate["eligibility_rules"]["kpss_year"] == 2024
    assert "ai_readable_content" not in candidate


def test_free_rule_parser_does_not_guess_city_or_overwrite_existing_facts():
    from app.ai_parser import enrich_candidate_with_rules

    candidate = {
        "title": "Ankara ve İzmir'de hizmet veren kurum personel alımı",
        "institution": "Örnek Kurum",
        "description": "KPSS P3 puan türü aranır.",
        "city": "Aydın",
        "vacancy_count": 8,
        "eligibility_rules": {"kpss_score_types": ["P93"]},
    }
    enrich_candidate_with_rules(candidate)
    assert candidate["city"] == "Aydın"
    assert candidate["vacancy_count"] == 8
    assert candidate["eligibility_rules"]["kpss_score_types"] == ["P93"]
    assert "ai_readable_content" not in candidate



def test_rule_parser_does_not_infer_gender_or_degree_from_title_or_unlabelled_text():
    from app.ai_parser import enrich_candidate_with_rules

    candidate = {
        "title": "Profesör ve Doçent Alımı",
        "description": "Erkek adaylar için farklı görev koşulları uygulanabilir.",
        "eligibility_rules": {},
    }
    enrich_candidate_with_rules(candidate)
    assert "gender" not in candidate["eligibility_rules"]
    assert "education_levels" not in candidate["eligibility_rules"]


def test_rule_parser_accepts_explicitly_labelled_gender_condition():
    from app.ai_parser import enrich_candidate_with_rules

    candidate = {
        "title": "Personel Alımı",
        "description": "Cinsiyet şartı: Kadın. Son başvuru tarihi: 7 Aralık 2026.",
        "eligibility_rules": {},
    }
    enrich_candidate_with_rules(candidate)
    assert candidate["eligibility_rules"]["gender"] == "Kadın"


def test_rule_parser_summarizes_position_specific_kpss_scores_as_alternatives():
    from app.ai_parser import enrich_candidate_with_rules

    candidate = {
        "title": "Uzman ve Destek Personeli Alımı",
        "description": "Birden fazla kadro için personel alımı yapılacaktır.",
        "positions": ["Uzman", "Destek Personeli"],
        "eligibility_rules": {
            "position_details": [
                {"position": "Uzman", "kpss_score_types": ["P3"], "kpss_min_score": "80"},
                {"position": "Destek Personeli", "kpss_score_types": ["P3"], "kpss_min_score": "70"},
            ]
        },
    }

    assert enrich_candidate_with_rules(candidate) is True
    assert candidate["eligibility_rules"]["kpss_min_score"] == "80 veya 70"


def test_rule_parser_keeps_existing_general_kpss_score_unchanged():
    from app.ai_parser import enrich_candidate_with_rules

    candidate = {
        "title": "Uzman ve Destek Personeli Alımı",
        "description": "Birden fazla kadro için personel alımı yapılacaktır.",
        "positions": ["Uzman", "Destek Personeli"],
        "eligibility_rules": {
            "kpss_min_score": "75",
            "position_details": [
                {"position": "Uzman", "kpss_min_score": "80"},
                {"position": "Destek Personeli", "kpss_min_score": "70"},
            ]
        },
    }

    enrich_candidate_with_rules(candidate)
    assert candidate["eligibility_rules"]["kpss_min_score"] == "75"


def test_rule_parser_does_not_generalize_requirements_across_multiple_positions():
    from app.ai_parser import enrich_candidate_with_rules

    candidate = {
        "title": "27 Öğretim Üyesi Alımı",
        "description": "Cinsiyet şartı: Kadın. Doktora mezunu olmak. 35-40 yaş.",
        "positions": ["Profesör", "Doçent", "Doktor Öğretim Üyesi"],
        "eligibility_rules": {},
    }
    enrich_candidate_with_rules(candidate)
    rules = candidate["eligibility_rules"]
    assert "gender" not in rules
    assert "education_levels" not in rules
    assert "minimum_age" not in rules
    assert "maximum_age" not in rules



def test_summarize_notice_detailed_reports_openai_http_error_without_exposing_key(monkeypatch):
    import io
    from urllib.error import HTTPError
    from app import ai_parser

    monkeypatch.setattr(ai_parser, "_openai_api_key", lambda: "sk-test-secret")
    def fail(*args, **kwargs):
        raise HTTPError("https://api.openai.com/v1/chat/completions", 401, "Unauthorized",
                        {}, io.BytesIO(b'{"error":{"message":"Incorrect API key provided"}}'))
    monkeypatch.setattr(ai_parser, "urlopen", fail)
    summary, error = ai_parser.summarize_notice_detailed(
        {"title": "Test"}, "x" * 200
    )
    assert summary is None
    assert error.startswith("OpenAI HTTP 401:")
    assert "sk-test-secret" not in error


def test_summarize_notice_detailed_reports_missing_key(monkeypatch):
    from app import ai_parser
    monkeypatch.setattr(ai_parser, "_openai_api_key", lambda: "")
    summary, error = ai_parser.summarize_notice_detailed({"title": "Test"}, "x" * 200)
    assert summary is None
    assert error == "API anahtarı yapılandırılmamış"
