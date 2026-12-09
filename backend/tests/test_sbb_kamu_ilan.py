import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.sources.sbb_kamu_ilan import normalize_sbb_record


def test_normalize_sbb_record_extracts_nine_notice_fields():
    result = normalize_sbb_record({
        "title": "Büro Personeli Alım İlanı",
        "source_url": "https://kamuilan.sbb.gov.tr/ilanDetay.aspx?kod=example",
        "text": """İlan Sahibi: Aydın Büyükşehir Belediyesi
Kadro/Pozisyon: Büro Personeli
Başvuru Başlangıç Tarihi: 01.12.2026
Son Başvuru Tarihi: 15.12.2026
Görev Yeri: Aydın
KPSS P3 puan türünden en az 70 puan
Lise mezunu olmak
25-35 yaş
Bilgisayar programından mezun olmak
Toplam kontenjan: 12""",
        "pdf_url": "https://kamuilan.sbb.gov.tr/dosyalar/ilan.pdf",
        "pdf_text": "Başvuru şartları ve mezuniyet koşulları.",
    })

    assert result["title"] == "Büro Personeli Alım İlanı"
    assert result["institution"] == "Aydın Büyükşehir Belediyesi"
    assert result["positions"] == ["Büro Personeli"]
    assert result["application_start_date"] == "2026-12-01"
    assert result["application_end_date"] == "2026-12-15"
    assert result["city"] == "Aydın"
    assert result["eligibility_rules"]["kpss_score_types"] == ["P3"]
    assert result["eligibility_rules"]["kpss_min_score"] == 70
    assert "Lise / Ortaöğretim" in result["eligibility_rules"]["education_levels"]
    assert result["eligibility_rules"]["age_min"] == 25
    assert result["eligibility_rules"]["age_max"] == 35
    assert result["vacancy_count"] == 12
    assert result["pdf_url"].endswith(".pdf")


def test_rejects_non_sbb_detail_url():
    try:
        normalize_sbb_record({
            "title": "Geçersiz kaynak",
            "source_url": "https://example.com/ilanDetay.aspx?kod=1",
            "text": "İlan metni",
        })
    except ValueError as exc:
        assert "SBB" in str(exc)
    else:
        raise AssertionError("SBB dışı kaynak kabul edilmemeliydi")


def test_unknown_fields_are_not_invented():
    result = normalize_sbb_record({
        "title": "Uzman Yardımcısı Alımı",
        "source_url": "https://kamuilan.sbb.gov.tr/ilanDetay.aspx?kod=example",
        "text": "Kurum: Örnek Kamu Kurumu",
    })
    assert result["application_start_date"] is None
    assert result["application_end_date"] is None
    assert result["city"] is None
    assert result["eligibility_rules"]["age_min"] is None
    assert result["eligibility_rules"]["age_max"] is None
