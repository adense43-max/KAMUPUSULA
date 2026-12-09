import json
import sqlite3

from app import editorial_articles as editorial


def test_editorial_pool_has_one_hundred_distinct_focus_briefs():
    briefs = [editorial.editorial_pool_brief(slot) for slot in range(1, 101)]
    assert len(briefs) == 100
    assert len(set(briefs)) == 100
    assert editorial.ARTICLE_POOL_SIZE == 100


def test_editorial_pool_rejects_invalid_slot():
    for slot in (0, 101, -1):
        try:
            editorial.editorial_pool_brief(slot)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid editorial pool slot was accepted")


def test_pool_assignment_wraps_after_one_hundred(monkeypatch):
    monkeypatch.setattr(editorial, "ai_enabled", lambda: False)
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE listings(
        id INTEGER PRIMARY KEY,
        status TEXT NOT NULL,
        editorial_pool_slot INTEGER,
        editorial_article_status TEXT NOT NULL DEFAULT 'unassigned'
    )""")
    db.executemany(
        "INSERT INTO listings(id,status) VALUES(?, 'approved')",
        [(index,) for index in range(1, 206)],
    )
    monkeypatch.setattr(editorial, "connect", lambda: db)
    assert editorial.assign_editorial_pool_slots() == 205
    rows = db.execute(
        "SELECT editorial_pool_slot,COUNT(*) AS n FROM listings "
        "GROUP BY editorial_pool_slot"
    ).fetchall()
    counts = {int(row["editorial_pool_slot"]): int(row["n"]) for row in rows}
    assert set(counts) == set(range(1, 101))
    assert sum(counts.values()) == 205
    assert min(counts.values()) == 2
    assert max(counts.values()) == 3
    assert db.execute(
        "SELECT COUNT(*) FROM listings WHERE editorial_article_status='awaiting_ai'"
    ).fetchone()[0] == 205
    db.close()


def _sample_article():
    paragraph = (
        "Adaylar bu bölümde ilanın kendi koşullarını dikkatle incelemeli ve "
        "başvuracakları kadronun açıklamasını diğer pozisyonlardan ayrı "
        "değerlendirmelidir. Kaynakta yer alan bilgiler kişisel durumla "
        "karşılaştırılmalı, eksik görünen noktalar resmî duyurudan kontrol "
        "edilmelidir. Böylece başvuru kararı varsayıma değil açık bilgilere "
        "dayanır ve süreç daha düzenli yürütülebilir."
    )
    prefixes = [
        "Kurumun duyurusu incelendiğinde",
        "Kadro dağılımı bakımından",
        "Görev yeri bilgisi yönünden",
        "Kontenjan açıklaması değerlendirilirken",
        "Öğrenim koşulları ele alındığında",
        "KPSS şartları karşılaştırılırken",
        "Başvuru takvimi planlanırken",
        "Başvuru yöntemi kontrol edildiğinde",
    ]
    paragraphs = [prefix + " " + paragraph for prefix in prefixes]
    return {
        "intro": paragraph,
        "sections": [
            {"heading": heading, "paragraphs": paragraphs[index * 2:index * 2 + 2]}
            for index, heading in enumerate(editorial.ARTICLE_HEADINGS)
        ],
    }


def test_article_generator_enforces_fixed_template_and_word_count(monkeypatch):
    monkeypatch.setattr(editorial, "ai_enabled", lambda: True)
    monkeypatch.setattr(
        editorial,
        "generate_json",
        lambda *args, **kwargs: (_sample_article(), "gemini", None),
    )
    result, error = editorial.generate_editorial_article(
        {"title": "Örnek personel alımı", "institution": "Örnek kurum"},
        "Örnek kurum personel alımı duyurusu. Başvuru koşulları kurum sayfasındadır.",
        1,
    )
    assert error is None
    assert result is not None
    assert 360 <= result["word_count"] <= 440
    assert [section["heading"] for section in result["article"]["sections"]] == list(
        editorial.ARTICLE_HEADINGS
    )
    assert result["article"]["disclaimer"] == editorial.ARTICLE_DISCLAIMER
    json.dumps(result["article"], ensure_ascii=False)


def test_article_generator_holds_when_ai_is_disabled(monkeypatch):
    monkeypatch.setattr(editorial, "ai_enabled", lambda: False)
    result, error = editorial.generate_editorial_article({}, "", 1)
    assert result is None
    assert "kapalı" in error



def test_pdf_cards_are_excluded_from_article_source_bundle():
    listing = {
        "title": "Örnek alım",
        "institution": "Örnek kurum",
        "source_details": json.dumps({
            "facts": {"vacancy_count": 4, "pdf_url": "https://example.gov.tr/ilan.pdf"},
            "sections": [
                {"title": "Başvuru şartları", "content": ["Lisans mezunu olmak"]},
                {"title": "PDF · 6 sayfa", "content": ["PDF kartı içeriği"]},
            ],
        }, ensure_ascii=False),
    }
    bundle = editorial._source_bundle(listing, "İlan açıklaması")
    serialized = json.dumps(bundle, ensure_ascii=False)
    assert "vacancy_count" in serialized
    assert "Lisans mezunu olmak" in serialized
    assert "pdf_url" not in serialized
    assert "ilan.pdf" not in serialized
    assert "PDF kartı içeriği" not in serialized



def test_source_hash_changes_when_listing_card_facts_change():
    listing = {
        "title": "Örnek personel alımı",
        "institution": "Örnek kurum",
        "vacancy_count": 4,
        "source_details": {"facts": {"application_end_date": "2026-12-20"}},
    }
    first = editorial._editorial_source_hash(listing)
    listing["vacancy_count"] = 5
    second = editorial._editorial_source_hash(listing)
    assert first != second


def test_article_generator_rejects_repeated_paragraphs(monkeypatch):
    monkeypatch.setattr(editorial, "ai_enabled", lambda: True)
    article = _sample_article()
    article["sections"][1]["paragraphs"][0] = article["sections"][0]["paragraphs"][0]
    monkeypatch.setattr(
        editorial,
        "generate_json",
        lambda *args, **kwargs: (article, "gemini", None),
    )
    result, error = editorial.generate_editorial_article(
        {"title": "Örnek ilan"},
        "Örnek kurum için başvuru koşulları açıklanmıştır.",
        2,
    )
    assert result is None
    assert "yinelenen paragraf" in error
