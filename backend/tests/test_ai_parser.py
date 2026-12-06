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
    assert candidate["eligibility_rules"]["minimum_kpss_score"] == 70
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
