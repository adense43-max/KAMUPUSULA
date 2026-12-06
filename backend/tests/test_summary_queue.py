from app.summary_queue import _clean_facts, _normalise_request_url, _safe_https


def test_official_source_urls_require_https_institutional_domain():
    assert _safe_https("https://www.example.gov.tr/duyuru")
    assert _safe_https("https://universite.edu.tr/ilan")
    assert not _safe_https("http://example.gov.tr/ilan")
    assert not _safe_https("https://example.com/ilan")
    assert not _safe_https("https://example.gov.tr.evil.com/ilan")


def test_ai_facts_accept_only_verified_application_links():
    facts = _clean_facts({
        "summary": "Bu ilan için resmî kurum sayfalarından doğrulanan başvuru koşulları, kadro bilgileri ve tarihleri açıklayan yeterli uzunlukta örnek özet metnidir.",
        "institution": "Örnek Üniversite",
        "city": "Ankara",
        "deadline": "2026-12-20",
        "vacancy_count": 5,
        "positions": ["Mühendis", "Tekniker"],
        "application_method": "https://basvuru.example.com/form",
        "eligibility_rules": {"kpss_score_types": ["P3"], "invented_field": "ignore"},
    }, ["https://basvuru.example.com/form"])
    assert facts["institution"] == "Örnek Üniversite"
    assert facts["vacancy_count"] == 5
    assert facts["application_method"] == "https://basvuru.example.com/form"
    assert facts["eligibility_rules"] == {"kpss_score_types": ["P3"]}


def test_unverified_application_url_is_discarded():
    facts = _clean_facts({
        "summary": "Bu ilan için resmî kurum sayfalarından doğrulanan başvuru koşulları, kadro bilgileri ve tarihleri açıklayan yeterli uzunlukta örnek özet metnidir.",
        "application_method": "https://attacker.example/collect",
    }, [])
    assert facts["application_method"] is None

def test_seo_metadata_is_normalized_and_bounded():
    facts = _clean_facts({
        "summary": "Bu ilan için resmî kurum sayfalarından doğrulanan başvuru koşulları, kadro bilgileri ve tarihleri açıklayan yeterli uzunlukta örnek özet metnidir.",
        "seo_title": "Mühendis Alımı Başvurusu 2026 | Örnek Üniversite",
        "seo_description": "Örnek Üniversite mühendis alımı ilanında kontenjan, KPSS şartları ve başvuru tarihlerini resmî duyuruya göre inceleyin.",
        "seo_keywords": ["mühendis alımı", "üniversite personel alımı", "KPSS mühendis ilanı", "mühendis alımı"],
    }, [])
    assert facts["seo_title"] == "Mühendis Alımı Başvurusu 2026 | Örnek Üniversite"
    assert facts["seo_description"].startswith("Örnek Üniversite")
    assert facts["seo_keywords"] == "mühendis alımı, üniversite personel alımı, KPSS mühendis ilanı"


def test_invalid_seo_metadata_is_not_saved():
    facts = _clean_facts({
        "summary": "Bu ilan için resmî kurum sayfalarından doğrulanan başvuru koşulları, kadro bilgileri ve tarihleri açıklayan yeterli uzunlukta örnek özet metnidir.",
        "seo_title": "Kısa",
        "seo_description": "Çok kısa",
        "seo_keywords": "   ",
    }, [])
    assert facts["seo_title"] is None
    assert facts["seo_description"] is None
    assert facts["seo_keywords"] is None



def test_evidence_validation_discards_fields_without_verbatim_official_quote():
    official = "https://kurum.gov.tr/duyuru/personel-alimi"
    text = "[RESMÎ KURUM SAYFASI: "+official+"]\nBaşvurular 10 Aralık 2026 tarihinde başlayacak ve 20 Aralık 2026 tarihinde sona erecektir. Ankara'da 5 büro personeli alınacaktır."
    facts = _clean_facts({
        "summary": "Kurum, Ankara ilinde beş büro personeli alımı yapacağını duyurmuştur. Başvurular belirtilen tarihler arasında kabul edilecek ve adayların resmî duyuruyu incelemesi gerekecektir.",
        "institution": "Örnek Kurum",
        "city": "Ankara",
        "vacancy_count": "5",
        "deadline": "2026-12-20",
        "evidence": [
            {"field": "city", "quote": "Ankara'da 5 büro personeli alınacaktır.", "source_url": official},
            {"field": "vacancy_count", "quote": "Ankara'da 5 büro personeli alınacaktır.", "source_url": official},
            {"field": "deadline", "quote": "20 Aralık 2026 tarihinde sona erecektir.", "source_url": official},
            {"field": "institution", "quote": "Örnek Kurum", "source_url": official},
            {"field": "summary", "quote": "Başvurular 10 Aralık 2026 tarihinde başlayacak ve 20 Aralık 2026 tarihinde sona erecektir.", "source_url": official},
            {"field": "summary", "quote": "Ankara'da 5 büro personeli alınacaktır.", "source_url": official},
        ],
    }, [], [official], text)
    assert facts["city"] == "Ankara"
    assert facts["vacancy_count"] == 5
    assert facts["deadline"] == "2026-12-20"
    assert facts["institution"] is None
    assert len(facts["evidence"]) == 5


def test_position_quotas_can_fill_total_only_when_every_position_has_count():
    facts = _clean_facts({
        "summary": "Bu ilanda iki ayrı pozisyon için kontenjan bilgileri açıkça belirtilmiştir. Her pozisyonun şartları ayrı değerlendirilmelidir. Başvuru öncesinde resmî duyurudaki tüm koşullar kontrol edilmelidir.",
        "eligibility_rules": {
            "position_details": [
                {"position": "Büro Personeli", "vacancy_count": "3", "education_levels": ["Lisans"], "departments": [], "kpss_score_types": ["P3"], "kpss_min_score": "60", "special_conditions": []},
                {"position": "Destek Personeli", "vacancy_count": "2", "education_levels": ["Lise"], "departments": [], "kpss_score_types": [], "kpss_min_score": "", "special_conditions": []},
            ]
        },
    }, [])
    assert facts["vacancy_count"] == 5
    assert facts["positions"] == ["Büro Personeli", "Destek Personeli"]



def test_normalise_request_url_percent_encodes_non_ascii_path_and_query():
    url = _normalise_request_url("https://www.ilan.gov.tr/duyuru/başvuru\u00a0şartları?q=öğretmen")
    assert "ba%C5%9Fvuru%C2%A0%C5%9Fartlar%C4%B1" in url
    assert "q=%C3%B6%C4%9Fretmen" in url


def test_evidence_quote_must_belong_to_the_attributed_official_page():
    first = "https://birinci.gov.tr/duyuru"
    second = "https://ikinci.gov.tr/duyuru"
    text = (
        "[RESMÎ KURUM SAYFASI: " + first + "]\n"
        "Ankara'da beş büro personeli alınacaktır.\n"
        "[RESMÎ KURUM SAYFASI: " + second + "]\n"
        "Başvurular 20 Aralık 2026 tarihinde sona erecektir."
    )
    facts = _clean_facts({
        "summary": "Kurum personel alımına ilişkin duyurusunda kadro ve başvuru takvimini açıklamıştır. Adayların başvuru öncesinde resmî sayfadaki koşulları dikkatle incelemesi gerekir.",
        "city": "Ankara",
        "deadline": "2026-12-20",
        "evidence": [
            {"field": "city", "quote": "Ankara'da beş büro personeli alınacaktır.", "source_url": first},
            {"field": "deadline", "quote": "Başvurular 20 Aralık 2026 tarihinde sona erecektir.", "source_url": first},
            {"field": "summary", "quote": "Ankara'da beş büro personeli alınacaktır.", "source_url": first},
            {"field": "summary", "quote": "Başvurular 20 Aralık 2026 tarihinde sona erecektir.", "source_url": second},
        ],
    }, [], [first, second], text)
    assert facts["city"] == "Ankara"
    assert facts["deadline"] is None


def test_local_fallback_summary_uses_only_source_text_and_finishes_without_ai():
    from app.summary_queue import _local_fallback_facts

    official = "https://kurum.gov.tr/duyuru/personel-alimi"
    text = (
        "[RESMÎ KURUM SAYFASI: " + official + "]\n"
        "Başvurular 10 Aralık 2026 tarihinde başlayacaktır. "
        "Adayların başvuru sırasında KPSS P3 puan türü ile en az 70 puan almış olması gerekir.\n"
        "Başvuru belgeleri arasında diploma örneği ve kimlik fotokopisi bulunmalıdır."
    )
    facts = _local_fallback_facts(
        {"title": "Büro Personeli Alımı", "institution": "Örnek Kurum",
         "description": "Özet üretilemedi.", "eligibility_rules": {}},
        text,
        [official],
    )
    assert "10 Aralık 2026" in facts["summary"]
    assert "KPSS P3" in facts["summary"]
    assert "## KPSS şartı" in facts["summary"]
    assert "## Başvuru takvimi" in facts["summary"]
    assert facts["seo_title"]
    assert facts["seo_description"]
    assert facts["evidence"]
    assert any(item["field"] == "summary" for item in facts["evidence"])
    assert all(item["source_url"] == official for item in facts["evidence"])
    assert facts["vacancy_count"] is None
    assert facts["eligibility_rules"]["kpss_required"] is True
    assert facts["eligibility_rules"]["kpss_score_types"] == ["P3"]
    assert facts["eligibility_rules"]["kpss_min_score"] == 70
    assert official in {item["source_url"] for item in facts["evidence"]}


def test_local_fallback_refuses_unattributed_source_text():
    import pytest
    from app.summary_queue import _local_fallback_facts

    with pytest.raises(ValueError, match="kanıt olarak gösterilebilecek"):
        _local_fallback_facts(
            {"title": "Personel Alımı"},
            "Başvurular 10 Aralık 2026 tarihinde başlayacaktır. Adayların KPSS P3 puanı olmalıdır.",
            ["https://kurum.gov.tr/duyuru"],
        )



def test_verified_source_facts_replace_stale_card_values(monkeypatch):
    import json
    import re
    import app.summary_queue as queue

    calls = []

    class FakeDB:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, sql, args=()):
            calls.append((sql, args))
            return self

    monkeypatch.setattr(queue, "connect", lambda: FakeDB())
    monkeypatch.setattr(queue, "USE_POSTGRES", False)

    old_listing = {
        "institution": "Yanlış Kurum",
        "institution_type": "Yanlış tür",
        "city": "İstanbul",
        "recruitment_type": "Yanlış kadro",
        "announcement_start_date": "2026-01-01",
        "application_start_date": "2026-01-02",
        "application_end_date": "2026-01-03",
        "deadline": "2026-01-03",
        "vacancy_count": 9,
        "application_method": "https://old.example/",
        "positions": '["Yanlış pozisyon"]',
        "eligibility_rules": '{"kpss_score_types":["P3"],"departments":["Yanlış bölüm"]}',
    }
    facts = {
        "structured_verified": True,
        "institution": "Doğru Kurum",
        "institution_type": "Kalkınma Ajansı",
        "city": "Rize / TR90 Bölgesi",
        "recruitment_type": "Uzman Personel",
        "announcement_start_date": "2026-11-23",
        "application_start_date": "2026-11-23",
        "application_end_date": "2026-12-06",
        "deadline": "2026-12-06",
        "vacancy_count": 1,
        "application_method": "https://kariyerkapisi.gov.tr/",
        "positions": ["Uzman Personel"],
        "eligibility_rules": {"kpss_score_types": ["P12", "P14", "P24", "P29", "P34"],
                              "kpss_min_score": 80, "departments": ["İktisat", "İşletme"]},
        "evidence": [{"field": "city", "quote": "Rize'de görev yapacaktır.", "source_url": "https://doka.org.tr/ilan"}],
        "summary": "Kaynak metinden doğrulanmış ayrıntılı ilan özeti.",
        "seo_title": "Doğru Kurum Uzman Personel Alımı",
        "seo_description": "Doğru Kurum uzman personel alımı başvuru koşulları ve tarihleri.",
        "seo_keywords": "uzman personel, KPSS",
    }

    queue._merge_and_save(1844, old_listing, facts, ["https://doka.org.tr/ilan"])

    update_sql, update_args = calls[0]
    columns = re.search(r"SET (.+) WHERE id=", update_sql).group(1).split(", ")
    saved = dict(zip(columns, update_args))
    assert saved["institution"] == "Doğru Kurum"
    assert saved["city"] == "Rize / TR90 Bölgesi"
    assert saved["deadline"] == "2026-12-06"
    assert saved["vacancy_count"] == 1
    assert json.loads(saved["positions"]) == ["Uzman Personel"]
    rules = json.loads(saved["eligibility_rules"])
    assert rules["kpss_score_types"] == ["P12", "P14", "P24", "P29", "P34"]
    assert rules["departments"] == ["İktisat", "İşletme"]



def test_local_fallback_extracts_doka_style_card_fields_without_ai():
    from app.summary_queue import _local_fallback_facts

    official = "https://doka.org.tr/duyuru/personel-alimi"
    text = (
        "[RESMÎ KURUM SAYFASI: " + official + "]\n"
        "Rize Yatırım Destek Ofisi'nde görevlendirilecek, ancak TR90 Bölgesi'ndeki herhangi bir ilde çalışmayı kabul etmiş sayılacak.\n"
        "1 Uzman Personel alınacaktır.\n"
        "4 yıllık lisans mezunu olmak gerekir.\n"
        "Başvurular 23/11/2026 ile 06/12/2026 saat 23:59 arasında alınacaktır.\n"
        "Kabul edilen bölümler İktisat, Ekonomi, İşletme, Kamu Yönetimi, Uluslararası İlişkiler, İstatistik ve Siyaset Bilimidir.\n"
        "KPSS P12, P14, P24, P29 veya P34 puan türlerinden en az 80 puan alınmalıdır.\n"
        "Son beş yıl içinde YDS veya e-YDS İngilizce sınavından en az C düzeyi belge istenir."
    )
    facts = _local_fallback_facts(
        {"title": "Doğu Karadeniz Kalkınma Ajansı DOKA Personel Alımı", "institution": "Doğu Karadeniz Kalkınma Ajansı"},
        text,
        [official],
    )

    assert facts["city"] == "Rize / TR90 Bölgesi"
    assert facts["positions"] == ["Uzman Personel"]
    assert facts["vacancy_count"] == 1
    assert facts["application_start_date"] == "2026-11-23"
    assert facts["application_end_date"] == "2026-12-06"
    assert facts["deadline"] == "2026-12-06"
    assert facts["eligibility_rules"]["kpss_score_types"] == ["P12", "P14", "P24", "P29", "P34"]
    assert facts["eligibility_rules"]["kpss_min_score"] == 80
    assert any("İktisat" in value and "İşletme" in value for value in facts["eligibility_rules"]["departments"])
    assert facts["eligibility_rules"]["education_levels"] == ["Lisans"]
    assert facts["eligibility_rules"]["language_requirements"]
    assert any(item["field"] == "city" and item["source_url"] == official for item in facts["evidence"])
