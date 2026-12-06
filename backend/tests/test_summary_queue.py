from app.summary_queue import _clean_facts, _safe_https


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
