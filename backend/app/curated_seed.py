"""One-time, source-verified starter listings for the December 2026 reset.

This seed is deliberately idempotent. A marker in admin_content prevents a later
restart from resurrecting records if an administrator intentionally deletes them.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from .db import connect, USE_POSTGRES

SEED_KEY = "curated-listings-2026-12-10-v2"

KARIYER_URL = "https://kariyerkapisi.gov.tr/isealim"

LISTINGS = [
    {
        "title": "Tarım ve Orman Bakanlığı 24 Uzman Yardımcısı Alımı 2026",
        "institution": "Tarım ve Orman Bakanlığı",
        "description": (
            "Tarım ve Orman Bakanlığı merkez teşkilatında görevlendirilmek üzere "
            "7 farklı öğrenim alanında toplam 24 Tarım ve Orman Uzman Yardımcısı alınacaktır. "
            "Başvurular 14 Aralık 2026 tarihinde başlayıp 31 Aralık 2026 saat 17.00'de sona erecektir. "
            "Adayların ilgili lisans programından mezun olması, 2025 veya 2026 KPSS'den alanına göre "
            "en az 70 puan alması, son beş yıl içinde İngilizce, Rusça veya Çince YDS/e-YDS'den en az "
            "D düzeyinde sonuç sunması ve 1 Ocak 2027 itibarıyla 35 yaşını doldurmamış olması gerekir. "
            "Yazılı sınav 21 Şubat 2027 tarihinde Ankara'da yapılacaktır."
        ),
        "source_url": "https://www.tarimorman.gov.tr/Sayfalar/Detay.aspx?Liste=Duyuru&OgeId=2755",
        "pdf_url": "https://www.tarimorman.gov.tr/PERGEM/Belgeler/2026%20Tar%C4%B1m%20ve%20Orman%20Uzman%20Yrd.%20%C4%B0lan/%C4%B0lan%20Uzman%20YRD%202026-27.pdf",
        "deadline": "2026-12-31",
        "announcement_start_date": "2026-12-07",
        "application_start_date": "2026-12-14",
        "application_end_date": "2026-12-31",
        "city": "Ankara",
        "institution_type": "Bakanlık",
        "recruitment_type": "Uzman Yardımcısı / Yarışma Sınavı",
        "vacancy_count": 24,
        "application_method": KARIYER_URL,
        "positions": [
            "Ziraat Mühendisliği — 6 kişi — KPSS P3",
            "Gıda Mühendisliği — 2 kişi — KPSS P3",
            "Veteriner — 6 kişi — KPSS P3",
            "İstatistik — 4 kişi — KPSS P12",
            "Kamu Yönetimi, İktisat, Maliye, İşletme, Çalışma Ekonomisi ve Endüstri İlişkileri, Siyaset Bilimi ve Kamu Yönetimi — 3 kişi — KPSS P14/P19/P24/P29/P39",
            "Matematik — 1 kişi — KPSS P1",
            "Bilgisayar Mühendisliği — 2 kişi — KPSS P3",
        ],
        "eligibility_rules": {
            "education_levels": ["Lisans"],
            "departments": [
                "Ziraat Mühendisliği", "Gıda Mühendisliği", "Veteriner", "İstatistik",
                "Kamu Yönetimi", "İktisat", "Maliye", "İşletme",
                "Çalışma Ekonomisi ve Endüstri İlişkileri",
                "Siyaset Bilimi ve Kamu Yönetimi", "Matematik", "Bilgisayar Mühendisliği"
            ],
            "kpss_years": ["2025", "2026"],
            "kpss_min_score": 70,
            "kpss_score_types": ["P1", "P3", "P12", "P14", "P19", "P24", "P29", "P39"],
            "special_conditions": [
                "İlgili nitelik tablosunda belirtilen dört yıllık lisans programlarından mezun olmak.",
                "2025 veya 2026 KPSS'de başvurulan alan için belirtilen puan türünden en az 70 almak.",
                "Son beş yıl içinde İngilizce, Rusça veya Çince YDS/e-YDS sınavından en az D düzeyinde puan almak veya kabul edilen eşdeğer belgeye sahip olmak.",
                "1 Ocak 2027 itibarıyla 35 yaşını doldurmamış olmak; ilanda 1 Ocak 1992 ve sonrası doğumlular belirtilmiştir."
            ],
            "position_details": [
                "Ziraat Mühendisliği: 6 kişi, KPSS P3.",
                "Gıda Mühendisliği: 2 kişi, KPSS P3.",
                "Veteriner: 6 kişi, KPSS P3.",
                "İstatistik: 4 kişi, KPSS P12.",
                "Kamu Yönetimi/İktisat/Maliye/İşletme/Çalışma Ekonomisi ve Endüstri İlişkileri/Siyaset Bilimi ve Kamu Yönetimi: 3 kişi, KPSS P14, P19, P24, P29 veya P39.",
                "Matematik: 1 kişi, KPSS P1.",
                "Bilgisayar Mühendisliği: 2 kişi, KPSS P3."
            ]
        },
        "source_details": {
            "verification_level": "official_notice_and_pdf",
            "verified_fields": ["institution", "vacancy_count", "positions", "education", "kpss", "foreign_language", "age", "application_dates", "application_method", "exam_date"],
            "application_links": [{"label": "Kariyer Kapısı – Kamu İşe Alım", "url": KARIYER_URL}],
            "source_documents": [
                {"label": "Bakanlık duyurusu", "url": "https://www.tarimorman.gov.tr/Sayfalar/Detay.aspx?Liste=Duyuru&OgeId=2755"},
                {"label": "Resmî yarışma sınavı ilanı (PDF)", "url": "https://www.tarimorman.gov.tr/PERGEM/Belgeler/2026%20Tar%C4%B1m%20ve%20Orman%20Uzman%20Yrd.%20%C4%B0lan/%C4%B0lan%20Uzman%20YRD%202026-27.pdf"}
            ],
            "candidate_checklist": [
                "Mezun olduğunuz lisans programının nitelik tablosunda yer aldığını kontrol edin.",
                "Başvuracağınız alanın KPSS puan türü ve en az 70 puan şartını doğrulayın.",
                "YDS/e-YDS veya kabul edilen eşdeğer yabancı dil belgenizi hazırlayın.",
                "Bakanlığın örnek özgeçmiş formunu doldurup Kariyer Kapısı'na yükleyin.",
                "Başvurunuzu 31 Aralık 2026 saat 17.00'den önce tamamlayın."
            ]
        },
        "seo_title": "Tarım ve Orman Bakanlığı 24 Uzman Yardımcısı Alımı 2026",
        "seo_description": "Tarım ve Orman Bakanlığı 24 uzman yardımcısı alıyor. KPSS 70, lisans bölümleri, YDS şartı, başvuru tarihleri ve 2027 sınav takvimini inceleyin.",
        "seo_keywords": "Tarım ve Orman Bakanlığı personel alımı 2026, 24 uzman yardımcısı, KPSS 70, uzman yardımcısı başvuru şartları",
        "ai_readable_content": (
            "## Alım özeti\n24 Tarım ve Orman Uzman Yardımcısı alınacaktır. Başvurular 14-31 Aralık 2026 arasında Kariyer Kapısı üzerinden yapılır.\n\n"
            "## Kadro dağılımı\nZiraat Mühendisliği 6, Gıda Mühendisliği 2, Veteriner 6, İstatistik 4, sosyal bilimler grubu 3, Matematik 1 ve Bilgisayar Mühendisliği 2 kontenjandır.\n\n"
            "## Temel şartlar\nİlgili lisans programından mezuniyet, alanına göre 2025 veya 2026 KPSS'den en az 70 puan, son beş yılda İngilizce/Rusça/Çince YDS veya e-YDS'den en az D düzeyi ve 1 Ocak 2027 itibarıyla 35 yaşını doldurmamış olma şartları aranır.\n\n"
            "## Sınav\nYazılı sınav 21 Şubat 2027 tarihinde Ankara'da yapılacaktır. Yazılı ve sözlü aşamalar uygulanır."
        ),
        "editorial_article": {
            "intro": "Tarım ve Orman Bakanlığının 24 kişilik uzman yardımcısı alımı, farklı lisans alanlarından mezun adaylara merkez teşkilatında kariyer fırsatı sunuyor. Kontenjanlar ve KPSS puan türleri bölüm bazında değiştiği için başvuru öncesinde doğru alanı seçmek önem taşıyor.",
            "sections": [
                {"heading": "Alım yapılacak kadro ve görev yeri", "paragraphs": [
                    "Bakanlık merkez teşkilatında toplam 24 Tarım ve Orman Uzman Yardımcısı istihdam edilecek. Kontenjanlar ziraat mühendisliği için 6, gıda mühendisliği için 2, veterinerlik için 6, istatistik için 4, sosyal bilimler grubu için 3, matematik için 1 ve bilgisayar mühendisliği için 2 kişi olarak belirlenmiştir.",
                    "Görev yeri Ankara'daki Bakanlık merkez teşkilatıdır. Her aday nitelik tablosunda belirtilen alanlardan yalnızca birine başvurabilir; bu nedenle bölüm ve kontenjan eşleşmesi başvurudan önce kontrol edilmelidir."
                ]},
                {"heading": "Başvuru şartları ve adaylarda aranan nitelikler", "paragraphs": [
                    "Adayların ilgili dört yıllık lisans programından mezun olması ve 2025 veya 2026 KPSS'de kendi alanı için belirtilen puan türünden en az 70 alması gerekir. Puan türü bütün bölümlerde aynı değildir: örneğin ziraat, gıda, veterinerlik ve bilgisayar mühendisliği için P3; istatistik için P12; matematik için P1 kullanılır.",
                    "Buna ek olarak son beş yıl içinde İngilizce, Rusça veya Çince YDS/e-YDS sınavından en az D düzeyinde puan ya da kabul edilen eşdeğer yabancı dil belgesi istenir. Adayın 1 Ocak 2027 itibarıyla 35 yaşını doldurmamış olması gerekir."
                ]},
                {"heading": "Başvuru tarihleri ve başvuru yöntemi", "paragraphs": [
                    "Elektronik başvurular 14 Aralık 2026 saat 09.00'da başlayacak ve 31 Aralık 2026 saat 17.00'de sona erecektir. Başvuru Kariyer Kapısı Kamu İşe Alım Platformu üzerinden yapılır; posta veya şahsen müracaat kabul edilmez.",
                    "Adayların ilandaki örnek özgeçmişi doldurup platforma yüklemesi gerekir. Son başvuru saatinden sonra gönderilen başvurular kabul edilmeyeceği için belgelerin son güne bırakılmadan tamamlanması önerilir."
                ]},
                {"heading": "Adaylar için değerlendirme notu", "paragraphs": [
                    "Yazılı sınav 21 Şubat 2027 tarihinde Ankara'da test usulüyle yapılacaktır. Yazılı sınavda genel kültür ve genel yetenek yüzde 10, Bakanlığın görev alanı ve ilgili mevzuat yüzde 30, mezun olunan bölümün mesleki alan bilgisi yüzde 60 ağırlığındadır.",
                    "Yazılı sınavda en az 70 puan alan adaylar arasından her alan için kontenjanın dört katına kadar aday sözlü sınava çağrılır. Sözlü sınavda da en az 70 puan gerekir; nihai başarı puanı yazılı ve sözlü sınav puanlarının aritmetik ortalamasıdır."
                ]}
            ],
            "disclaimer": "Bu içerik resmî Bakanlık duyurusu ve sınav ilanı esas alınarak hazırlanmıştır. Başvuru öncesinde ilanın güncel PDF metnini yeniden kontrol edin."
        },
        "editorial_article_status": "ready"
    },
    {
        "title": "SGK 50 Müfettiş Yardımcısı Alımı 2026 – KPSS 80 Şartı",
        "institution": "Sosyal Güvenlik Kurumu Başkanlığı",
        "description": (
            "Sosyal Güvenlik Kurumu Başkanlığı Rehberlik ve Teftiş Başkanlığında görevlendirilmek üzere "
            "50 Müfettiş Yardımcısı alınacaktır. Başvurular 7-18 Aralık 2026 tarihleri arasında Kariyer Kapısı "
            "ve e-Devlet üzerinden yapılır. Hukuk, siyasal bilgiler, iktisat, işletme, İİBF ve ilanda sayılan "
            "diğer dört yıllık programlardan mezun adayların 2025 veya 2026 KPSS P43 ya da P48 puan türünden "
            "en az 80 alması ve en yüksek puanlı 250 aday arasında yer alması gerekir. Yazılı sınav 16-17 Ocak "
            "2027 tarihlerinde Ankara'da yapılacaktır."
        ),
        "source_url": "https://www.sgk.gov.tr/Download/DownloadFile?d=8239a229-a87e-4cb7-833f-3e114f5682f7&f=2de936f0-4793-4cb9-a5ab-68a75eb11373.pdf",
        "pdf_url": "https://www.sgk.gov.tr/Download/DownloadFile?d=8239a229-a87e-4cb7-833f-3e114f5682f7&f=2de936f0-4793-4cb9-a5ab-68a75eb11373.pdf",
        "deadline": "2026-12-18",
        "announcement_start_date": None,
        "application_start_date": "2026-12-07",
        "application_end_date": "2026-12-18",
        "city": "Ankara",
        "institution_type": "Kamu Kurumu",
        "recruitment_type": "Müfettiş Yardımcısı / Giriş Sınavı",
        "vacancy_count": 50,
        "application_method": KARIYER_URL,
        "positions": ["Müfettiş Yardımcısı — 50 kişi"],
        "eligibility_rules": {
            "education_levels": ["Lisans"],
            "departments": [
                "Hukuk", "Siyasal Bilgiler", "İktisat", "İşletme",
                "İktisadi ve İdari Bilimler", "Sosyal Hizmetler",
                "Sağlık İdaresi", "Sağlık Yönetimi", "Aktüerya",
                "Bankacılık", "Sigortacılık"
            ],
            "kpss_years": ["2025", "2026"],
            "kpss_min_score": 80,
            "kpss_score_types": ["P43", "P48"],
            "special_conditions": [
                "2025 veya 2026 KPSS'de P43 veya P48 puan türlerinden en az 80 almak.",
                "Başvuranlar arasından en yüksek puanlı 250 aday içinde yer almak; son sıradaki adayla eşit puan alanlar da sınava çağrılır.",
                "1 Ocak 2027 itibarıyla 35 yaşını doldurmamış olmak.",
                "Yurdun her yerinde ve her türlü iklim/yolculuk koşulunda görev yapmaya elverişli sağlık durumuna sahip olmak."
            ],
            "required_documents": [
                "Kariyer Kapısı üzerinden başvuru ve sınav giriş belgesi.",
                "Sınav günü geçerli fotoğraflı kimlik belgesi."
            ],
            "exam_topics": [
                "Kompozisyon (kurumca yapılması hâlinde)",
                "Kamu maliyesi",
                "Ekonomi",
                "Hukuk",
                "Muhasebe",
                "İngilizce, Fransızca veya Almanca"
            ]
        },
        "source_details": {
            "verification_level": "official_pdf",
            "verified_fields": ["institution", "vacancy_count", "education", "kpss", "age", "application_dates", "application_method", "exam_dates", "exam_topics"],
            "application_links": [{"label": "Kariyer Kapısı – Kamu İşe Alım", "url": KARIYER_URL}],
            "source_documents": [{"label": "SGK Müfettiş Yardımcılığı Giriş Sınavı Duyurusu (PDF)", "url": "https://www.sgk.gov.tr/Download/DownloadFile?d=8239a229-a87e-4cb7-833f-3e114f5682f7&f=2de936f0-4793-4cb9-a5ab-68a75eb11373.pdf"}],
            "candidate_checklist": [
                "Mezuniyet programınızın ilandaki kabul edilen bölümler arasında olduğunu doğrulayın.",
                "2025 veya 2026 KPSS P43/P48 puanınızın en az 80 olduğunu kontrol edin.",
                "Başvuranlar arasındaki sıralamada ilk 250 kişi içinde olma koşulunu dikkate alın.",
                "Başvurunuzu 18 Aralık 2026 tarihine kadar Kariyer Kapısı üzerinden tamamlayın."
            ]
        },
        "seo_title": "SGK 50 Müfettiş Yardımcısı Alımı 2026: KPSS 80",
        "seo_description": "SGK 50 müfettiş yardımcısı alıyor. KPSS P43/P48 en az 80 puan, mezuniyet şartları, 18 Aralık son başvuru ve 2027 sınav tarihleri.",
        "seo_keywords": "SGK müfettiş yardımcısı alımı 2026, 50 personel alımı, KPSS P43 P48 80, SGK sınavı",
        "ai_readable_content": (
            "## Alım özeti\nSGK Rehberlik ve Teftiş Başkanlığı için 50 Müfettiş Yardımcısı alınacaktır. Başvurular 7-18 Aralık 2026 tarihleri arasında Kariyer Kapısı/e-Devlet üzerinden yapılır.\n\n"
            "## Mezuniyet ve KPSS\nHukuk, siyasal bilgiler, iktisat, işletme, İİBF, sosyal hizmetler, sağlık idaresi/yönetimi, aktüerya, bankacılık ve sigortacılık alanlarından dört yıllık mezuniyet gerekir. 2025 veya 2026 KPSS P43/P48 puanlarından en az 80 alınmalı ve en yüksek puanlı 250 aday içinde bulunulmalıdır.\n\n"
            "## Yaş ve sağlık\n1 Ocak 2027 itibarıyla 35 yaşını doldurmamış olmak ve ülkenin her yerinde, her türlü iklim ve yolculuk koşulunda görev yapmaya elverişli sağlık durumuna sahip olmak gerekir.\n\n"
            "## Sınav\nYazılı sınav 16-17 Ocak 2027 tarihlerinde Ankara'da üç oturum hâlinde yapılacaktır; yazılı aşamayı geçenler sözlü sınava çağrılır."
        ),
        "editorial_article": {
            "intro": "SGK'nın 50 kişilik Müfettiş Yardımcılığı alımı, KPSS P43 veya P48 puanıyla kariyer meslek hedefleyen lisans mezunlarına yönelik bir giriş sınavıdır. İlanda yalnızca puan barajı değil, başvuranlar arasındaki sıralama sınırı da bulunduğundan iki koşul birlikte değerlendirilmelidir.",
            "sections": [
                {"heading": "Alım yapılacak kadro ve görev yeri", "paragraphs": [
                    "Sosyal Güvenlik Kurumu Başkanlığı Rehberlik ve Teftiş Başkanlığında 50 Müfettiş Yardımcısı istihdam edilmesi planlanmaktadır. Yazılı giriş sınavı SGK Başkanlığının Ankara Balgat adresinde yapılacaktır.",
                    "Alım, doğrudan müfettiş yardımcılığı kariyer mesleğine yöneliktir. Adayların görevin gereği olarak Türkiye'nin her yerinde ve farklı iklim/yolculuk koşullarında çalışmaya elverişli sağlık durumuna sahip olması gerekir."
                ]},
                {"heading": "Başvuru şartları ve adaylarda aranan nitelikler", "paragraphs": [
                    "Adayların hukuk, siyasal bilgiler, iktisat, işletme, iktisadi ve idari bilimler fakülteleri veya ilanda sayılan sosyal hizmetler, sağlık idaresi/yönetimi, aktüerya, bankacılık ve sigortacılık bölümlerinden en az dört yıllık mezun olması gerekir.",
                    "2025 veya 2026 KPSS sonuçlarından P43 ya da P48 puan türlerinden en az 80 puan alınmalıdır. Ayrıca başvuranlar arasından en yüksek puanlı 250 kişi içinde yer almak gerekir; son sıradaki adayla eşit puan alanlar da sınava çağrılır. 1 Ocak 2027 itibarıyla 35 yaşını doldurmamış olma şartı da aranır."
                ]},
                {"heading": "Başvuru tarihleri ve başvuru yöntemi", "paragraphs": [
                    "Başvurular 7 Aralık 2026 tarihinde başlamış olup 18 Aralık 2026 tarihinde sona erecektir. Başvuru yalnızca e-Devlet üzerindeki SGK/Kariyer Kapısı Kamu İşe Alım hizmetinden veya Kariyer Kapısı platformundan elektronik olarak yapılır.",
                    "Elektronik ortam dışında yapılan başvurular kabul edilmez. Başvuru tamamlandıktan sonra KPSS puanı ÖSYM üzerinden kontrol edilir; adayın başvuru bilgilerinin doğruluğundan kendisi sorumludur."
                ]},
                {"heading": "Adaylar için değerlendirme notu", "paragraphs": [
                    "Yazılı sınav 16 Ocak 2027 Cumartesi ve 17 Ocak 2027 Pazar günü toplam üç oturum şeklinde düzenlenecektir. Sınav konuları kamu maliyesi, ekonomi, hukuk, muhasebe ve yabancı dil başlıklarını kapsar; kompozisyon da kurumca yapılması hâlinde uygulanır.",
                    "Yazılı sınavda her konu için en az 60 ve genel ortalamada en az 70 puan gerekir. Yazılı aşamayı geçen adaylar sözlü sınava çağrılır; sözlü sınavda da her konudan en az 60 ve ortalamada en az 70 puan aranır."
                ]}
            ],
            "disclaimer": "Bu içerik SGK'nın resmî sınav duyurusu esas alınarak hazırlanmıştır. Başvuru ve sınav ayrıntılarında resmî PDF'nin güncel sürümünü esas alın."
        },
        "editorial_article_status": "ready"
    },
    {
        "title": "Rekabet Kurumu 55 Uzman Yardımcısı Alımı 2026",
        "institution": "Rekabet Kurumu Başkanlığı",
        "description": (
            "Rekabet Kurumunda görevlendirilmek üzere 55 Rekabet Uzman Yardımcısı alınacaktır. "
            "Kontenjanlar genel, iktisat, hukuk ve bilişim alanlarında sırasıyla 15, 15, 15 ve 10 kişidir. "
            "Başvurular 7-21 Aralık 2026 tarihleri arasında Kariyer Kapısı üzerinden alınır. "
            "Adayların ilgili lisans programından mezun olması, 2025 veya 2026 KPSS'de alanına uygun puan "
            "türünden en az 80 alması ve kadro grubuna göre ilk 200/300 aday arasında yer alması gerekir. "
            "Yazılı sınav 23 Ocak 2027 tarihinde Ankara'da yapılacaktır."
        ),
        "source_url": "https://www.rekabet.gov.tr/tr/Sayfa/Duyurular/sinav-duyurulari",
        "pdf_url": None,
        "deadline": "2026-12-21",
        "announcement_start_date": None,
        "application_start_date": "2026-12-07",
        "application_end_date": "2026-12-21",
        "city": "Ankara",
        "institution_type": "Kamu Kurumu",
        "recruitment_type": "Uzman Yardımcısı / Giriş Sınavı",
        "vacancy_count": 55,
        "application_method": KARIYER_URL,
        "positions": [
            "Rekabet Uzman Yardımcısı (Genel) — 15 kişi",
            "Rekabet Uzman Yardımcısı (İktisat) — 15 kişi",
            "Rekabet Uzman Yardımcısı (Hukuk) — 15 kişi",
            "Rekabet Uzman Yardımcısı (Bilişim) — 10 kişi"
        ],
        "eligibility_rules": {
            "education_levels": ["Lisans"],
            "departments": [
                "İktisat", "Siyasal Bilgiler", "İşletme", "İktisadi ve İdari Bilimler",
                "İşletme Mühendisliği", "Endüstri Mühendisliği", "Ekonometri", "İstatistik",
                "İstatistik ve Bilgisayar", "Matematik ve Bilgisayar", "Matematik Mühendisliği",
                "Hukuk", "Bilgisayar Mühendisliği", "Adli Bilişim Mühendisliği",
                "Yazılım Mühendisliği", "Yapay Zekâ Mühendisliği"
            ],
            "kpss_years": ["2025", "2026"],
            "kpss_min_score": 80,
            "kpss_score_types": ["P1", "P2", "P4", "P5", "P6", "P7", "P12", "P13", "P14", "P15", "P16", "P19", "P24", "P26", "P27", "P28", "P33", "P38", "P41"],
            "special_conditions": [
                "İlgili uzman yardımcısı alanı için ilanda sayılan dört yıllık lisans programlarından mezun olmak.",
                "2025 veya 2026 KPSS'de başvurulan gruba ait puan türlerinden en az 80 almak.",
                "Genel, iktisat ve hukuk gruplarında en yüksek puanlı 300 aday; bilişim grubunda en yüksek puanlı 200 aday içinde yer almak.",
                "Sınavın yapıldığı yılın 1 Ocak günü itibarıyla 35 yaşını doldurmamış olmak.",
                "Görevi sürekli yapmaya engel olabilecek bir hastalığı bulunmamak."
            ],
            "position_details": [
                "Genel: 15 kişi; İktisat, Siyasal Bilgiler, İşletme, İİBF, İşletme Mühendisliği veya Endüstri Mühendisliği mezunları; KPSS P19/P24/P26/P27/P28/P33/P38/P41 en az 80; ilk 300.",
                "İktisat: 15 kişi; İktisat, İşletme, Ekonometri, İstatistik, İstatistik ve Bilgisayar, Matematik ve Bilgisayar veya Matematik Mühendisliği mezunları; KPSS P1/P12/P13/P14/P15/P16 en az 80; ilk 300.",
                "Hukuk: 15 kişi; Hukuk Fakültesi mezunları; KPSS P4/P5/P6/P7 en az 80; ilk 300.",
                "Bilişim: 10 kişi; Bilgisayar Mühendisliği, Adli Bilişim Mühendisliği, Yazılım Mühendisliği veya Yapay Zekâ Mühendisliği mezunları; KPSS P1/P2 en az 80; ilk 200."
            ]
        },
        "source_details": {
            "verification_level": "official_institution_announcement",
            "verified_fields": ["institution", "vacancy_count", "position_groups", "education", "kpss", "age", "application_dates", "application_method", "exam_date"],
            "application_links": [{"label": "Kariyer Kapısı – Kamu İşe Alım", "url": KARIYER_URL}],
            "source_documents": [{"label": "Rekabet Kurumu Sınav Duyurusu", "url": "https://www.rekabet.gov.tr/tr/Sayfa/Duyurular/sinav-duyurulari"}],
            "candidate_checklist": [
                "Genel, iktisat, hukuk veya bilişim alanlarından yalnızca birini seçin.",
                "Mezuniyet bölümünüzün seçtiğiniz alanın kabul edilen programları arasında olduğunu doğrulayın.",
                "Alanınıza ait KPSS puan türü, en az 80 puan ve sıralama sınırını birlikte kontrol edin.",
                "Başvurunuzu 21 Aralık 2026 tarihine kadar Kariyer Kapısı üzerinden tamamlayın."
            ]
        },
        "seo_title": "Rekabet Kurumu 55 Uzman Yardımcısı Alımı 2026",
        "seo_description": "Rekabet Kurumu 55 uzman yardımcısı alıyor. Genel, iktisat, hukuk ve bilişim kontenjanları; KPSS 80, bölüm şartları ve başvuru takvimi.",
        "seo_keywords": "Rekabet Kurumu personel alımı 2026, 55 uzman yardımcısı, KPSS 80, rekabet uzman yardımcısı başvuru",
        "ai_readable_content": (
            "## Alım özeti\nRekabet Kurumu 55 uzman yardımcısı alacaktır: genel 15, iktisat 15, hukuk 15 ve bilişim 10 kişi. Başvurular 7-21 Aralık 2026 arasında alınır.\n\n"
            "## KPSS ve bölüm şartları\n2025 veya 2026 KPSS'den ilgili alanın puan türünde en az 80 gerekir. Genel, iktisat ve hukuk alanlarında ilk 300; bilişim alanında ilk 200 aday sınava çağrılır. Mezuniyet programları alanlara göre farklıdır.\n\n"
            "## Yaş ve sınav\nSınav yılının 1 Ocak günü itibarıyla 35 yaşını doldurmamış olmak ve görevi yapmaya engel sağlık sorunu bulunmamak gerekir. Yazılı sınav 23 Ocak 2027'de Ankara'da; ardından sözlü sınav yapılır."
        ),
        "editorial_article": {
            "intro": "Rekabet Kurumu 55 uzman yardımcısı alımını dört ayrı uzmanlık grubunda gerçekleştiriyor. Başvuruda en önemli ayrıntı, her grubun farklı mezuniyet programları ve KPSS puan türleri kullanması; adaylar yalnızca tek bir kadro grubuna başvurabiliyor.",
            "sections": [
                {"heading": "Alım yapılacak kadro ve görev yeri", "paragraphs": [
                    "Toplam 55 kontenjanın 15'i genel, 15'i iktisat, 15'i hukuk ve 10'u bilişim uzman yardımcılığı alanlarına ayrılmıştır. Görev yeri Rekabet Kurumunun Ankara Bilkent yerleşkesidir.",
                    "Genel ve iktisat alanları farklı sosyal bilimler ve mühendislik programlarını; hukuk alanı hukuk fakültesi mezunlarını; bilişim alanı ise bilgisayar, adli bilişim, yazılım ve yapay zekâ mühendisliği mezunlarını hedefler."
                ]},
                {"heading": "Başvuru şartları ve adaylarda aranan nitelikler", "paragraphs": [
                    "Adayların seçtikleri alan için kabul edilen dört yıllık lisans programından mezun olması ve 2025 veya 2026 KPSS'de ilgili puan türlerinden en az 80 alması gerekir. Genel, iktisat ve hukuk gruplarında en yüksek puanlı 300; bilişim grubunda en yüksek puanlı 200 aday sınava çağrılacaktır.",
                    "KPSS puan türleri alanlara göre ayrılır: genel için P19/P24/P26/P27/P28/P33/P38/P41; iktisat için P1/P12/P13/P14/P15/P16; hukuk için P4/P5/P6/P7; bilişim için P1/P2. Sınav yılının 1 Ocak günü itibarıyla 35 yaşını doldurmamış olmak ve görevi sürekli yapmaya engel sağlık sorunu bulunmamak da şarttır."
                ]},
                {"heading": "Başvuru tarihleri ve başvuru yöntemi", "paragraphs": [
                    "Başvurular 7 Aralık 2026 tarihinde başlamış olup 21 Aralık 2026 tarihinde sona erecektir. Başvuru e-Devlet üzerinden Rekabet Kurumu/Kariyer Kapısı Kamu İşe Alım hizmeti veya Kariyer Kapısı platformu aracılığıyla elektronik olarak yapılır.",
                    "Her aday yalnızca tek kadro grubuna başvurabilir. Başvuruda mezuniyet alanı ve KPSS puan türü seçilen uzmanlık grubuyla birebir uyuşmalıdır."
                ]},
                {"heading": "Adaylar için değerlendirme notu", "paragraphs": [
                    "Yazılı sınav 23 Ocak 2027 Cumartesi günü Ankara'da yapılacaktır. Yazılı sınavda alan bilgisi, genel kültür/genel yetenek ve İngilizce değerlendirilir; İngilizce bölümünden en az 70, ağırlıklı genel ortalamadan en az 70 puan alınması gerekir.",
                    "Yazılı sınavda başarılı olanlar arasından ilgili kadro sayısının dört katına kadar aday sözlü sınava çağrılır. Sözlü sınavda en az 70 puan alanların yazılı ve sözlü puan ortalaması başarı sıralamasını belirler."
                ]}
            ],
            "disclaimer": "Bu rehber Rekabet Kurumunun resmî sınav duyurusu esas alınarak hazırlanmıştır. Puan türleri ve bölüm eşleşmeleri başvuru öncesinde kurum duyurusundan kontrol edilmelidir."
        },
        "editorial_article_status": "ready"
    },
    {
        "title": "Savunma Sanayii Başkanlığı 26 Proje Bazlı Sözleşmeli Personel Alımı 2026",
        "institution": "Cumhurbaşkanlığı Savunma Sanayii Başkanlığı",
        "description": (
            "Cumhurbaşkanlığı Savunma Sanayii Başkanlığı bünyesindeki özel ihtisas gerektiren projelerde "
            "görevlendirilmek üzere 26 proje bazlı sözleşmeli personel alınacaktır. Başvurular 20 Kasım "
            "2026 saat 10.00'da başlamış olup 21 Aralık 2026 saat 23.59'da sona erecektir. İlgili dört yıllık "
            "lisans programından mezuniyet, son iki yıl içinde İngilizce YDS'den en az 70 puan veya kabul "
            "edilen eşdeğer belge ve özel bilgi/ihtisas alanlarından birinde en az beş yıl deneyim aranır. "
            "Son başvuru tarihinde 65 yaşını doldurmamış olmak gerekir. Giriş sınavı sözlü yapılır."
        ),
        "source_url": "https://www.ssb.gov.tr/storage/img/proje-bazli-sozlesmeli-personel-alimi-giris-sinavi-ilan-metni.pdf",
        "pdf_url": "https://www.ssb.gov.tr/storage/img/proje-bazli-sozlesmeli-personel-alimi-giris-sinavi-ilan-metni.pdf",
        "deadline": "2026-12-21",
        "announcement_start_date": None,
        "application_start_date": "2026-11-20",
        "application_end_date": "2026-12-21",
        "city": "Ankara",
        "institution_type": "Cumhurbaşkanlığı Başkanlığı",
        "recruitment_type": "Proje Bazlı Sözleşmeli Personel",
        "vacancy_count": 26,
        "application_method": KARIYER_URL,
        "positions": [
            "Proje Bazlı Sözleşmeli Personel — 26 kişi; özel bilgi ve ihtisas alanları: akıllı sistemler ve otonomi, algılayıcılar, anti-drone, aviyonik, batarya/güç elektroniği, deniz/hava/kara platformları, elektronik harp, elektro-optik, görüntü işleme, haberleşme, hava savunma, radar/mikrodalga, test/doğrulama, türbinli motorlar, uzay/uydu ve yapay zekâ/veri bilimi."
        ],
        "eligibility_rules": {
            "education_levels": ["Lisans"],
            "departments": [
                "Bilgisayar Mühendisliği", "Bilgisayar Bilimi ve Mühendisliği", "Bilişim Sistemleri Mühendisliği",
                "Bilgisayar ve Yazılım Mühendisliği", "Elektrik ve Elektronik Mühendisliği",
                "Elektrik-Elektronik Mühendisliği", "Elektrik Mühendisliği", "Elektronik Mühendisliği",
                "Elektronik ve Haberleşme Mühendisliği", "Endüstri Mühendisliği", "Fizik Mühendisliği",
                "Gemi İnşaatı Mühendisliği", "Gemi İnşaatı ve Gemi Makineleri Mühendisliği",
                "Gemi Makineleri İşletme Mühendisliği", "Gemi ve Deniz Teknolojisi Mühendisliği",
                "Havacılık Mühendisliği", "Havacılık ve Uzay Mühendisliği", "Kimya Mühendisliği",
                "Kontrol ve Otomasyon Mühendisliği", "Makine Mühendisliği", "Malzeme Bilimi ve Mühendisliği",
                "Matematik Mühendisliği", "Mekatronik Mühendisliği", "Metalurji ve Malzeme Mühendisliği",
                "Mikroelektronik Mühendisliği", "Nanoteknoloji Mühendisliği", "Optik ve Akustik Mühendisliği",
                "Sistem Mühendisliği", "Telekomünikasyon Mühendisliği", "Siber Güvenlik Mühendisliği",
                "Uçak Mühendisliği", "Uzay Mühendisliği", "Yapay Zekâ Mühendisliği", "Yazılım Mühendisliği"
            ],
            "special_conditions": [
                "İlanda sayılan dört yıllık lisans programlarından veya YÖK denkliği kabul edilen programlardan mezun olmak.",
                "Son başvuru tarihi itibarıyla 65 yaşını doldurmamış olmak.",
                "Son iki yıl içinde İngilizce YDS'den en az 70 almak veya ÖSYM tarafından kabul edilen eşdeğer uluslararası geçerliliğe sahip belge sunmak.",
                "Özel bilgi ve ihtisas alanlarından en az birinde en az 5 yıl tecrübeye sahip olmak.",
                "İngilizce eğitim veya İngilizce konuşulan ülkede lisans/lisansüstü derece gibi ilanda sayılan durumlarda yabancı dil belgesi muafiyeti uygulanabilir."
            ],
            "required_documents": [
                "Kariyer Kapısı formatında özgeçmiş.",
                "Barkodlu/karekodlu SGK tescil ve hizmet dökümü/işyeri unvan listesi.",
                "YDS veya eşdeğer yabancı dil belgesi (muafiyet yoksa).",
                "Gerekli hâllerde denklik belgesi ve %100 İngilizce eğitim/İngilizce ülkede diploma belgesi."
            ],
            "specialization_areas": [
                "Akıllı Sistemler ve Otonomi", "Algılayıcılar", "Anti-Drone Teknolojileri", "Aviyonik Sistemler",
                "Batarya/Güç Elektroniği", "Deniz Platformları ve Sistemleri", "Elektrik Makinaları",
                "Elektronik Harp", "Elektro-Optik", "Görüntü İşleme Teknolojileri",
                "Haberleşme/Komuta Kontrol Sistemleri", "Hava Platformları ve Sistemleri",
                "Hava Savunma Sistemleri", "Kara Platformları ve Sistemleri", "Radar/Mikrodalga",
                "Silah/Mühimmat/Roket/Füze Sistemleri", "Test/Doğrulama/Sertifikasyon",
                "Türbinli Motorlar", "Uzay/Uydu/Fırlatma Sistemleri", "Yapay Zekâ/Veri Bilimi"
            ]
        },
        "source_details": {
            "verification_level": "official_pdf",
            "verified_fields": ["institution", "vacancy_count", "education", "foreign_language", "experience", "age", "application_dates", "application_method", "exam_type", "required_documents"],
            "application_links": [{"label": "Kariyer Kapısı – Kamu İşe Alım", "url": KARIYER_URL}],
            "source_documents": [{"label": "Proje Bazlı Sözleşmeli Personel Alımı Giriş Sınavı İlan Metni (PDF)", "url": "https://www.ssb.gov.tr/storage/img/proje-bazli-sozlesmeli-personel-alimi-giris-sinavi-ilan-metni.pdf"}],
            "candidate_checklist": [
                "Lisans bölümünüzün ilandaki kabul edilen bölümler listesinde yer aldığını kontrol edin.",
                "İlgili ihtisas alanında en az beş yıllık deneyiminizi SGK hizmet dökümü ve özgeçmişle belgeleyin.",
                "Son iki yılda alınmış İngilizce YDS 70 veya eşdeğer belgeyi hazırlayın; muafiyet durumunuzu resmî metinden kontrol edin.",
                "Özgeçmiş ve SGK hizmet dökümünü Kariyer Kapısı'na doğru alanlardan yükleyin.",
                "Başvurunuzu 21 Aralık 2026 saat 23.59'dan önce tamamlayın."
            ]
        },
        "seo_title": "Savunma Sanayii Başkanlığı 26 Personel Alımı 2026",
        "seo_description": "Savunma Sanayii Başkanlığı 26 sözleşmeli personel alıyor. Lisans bölümleri, 5 yıl tecrübe, YDS 70 ve 21 Aralık son başvuru şartları.",
        "seo_keywords": "Savunma Sanayii Başkanlığı personel alımı 2026, 26 sözleşmeli personel, 5 yıl tecrübe, YDS 70",
        "ai_readable_content": (
            "## Alım özeti\nSavunma Sanayii Başkanlığı özel ihtisas gerektiren projelerde 26 proje bazlı sözleşmeli personel istihdam edecektir. Başvurular 20 Kasım-21 Aralık 2026 arasında Kariyer Kapısı üzerinden alınır.\n\n"
            "## Temel şartlar\nİlanda sayılan dört yıllık lisans programlarından mezuniyet, son iki yıl içinde İngilizce YDS'den en az 70 veya kabul edilen eşdeğer belge, ihtisas alanlarından birinde en az beş yıl deneyim ve son başvuru tarihinde 65 yaşını doldurmamış olma şartları aranır.\n\n"
            "## İhtisas alanları\nAkıllı sistemler, algılayıcılar, anti-drone, aviyonik, elektronik harp, elektro-optik, görüntü işleme, haberleşme, platform sistemleri, radar/mikrodalga, test/doğrulama, uzay/uydu ve yapay zekâ/veri bilimi gibi alanlar ilan kapsamındadır.\n\n"
            "## Sınav ve başvuru\nGiriş sınavı sözlü yapılır. Özgeçmiş ve SGK hizmet dökümü başta olmak üzere istenen belgeler Kariyer Kapısı'na yüklenmelidir."
        ),
        "editorial_article": {
            "intro": "Savunma Sanayii Başkanlığının 26 kişilik proje bazlı sözleşmeli personel alımı, klasik KPSS puan sıralamasıyla yapılan bir memur alımından farklıdır. İlan, belirli teknoloji ve mühendislik alanlarında uzmanlaşmış, deneyimini belgeleyebilen lisans mezunlarını hedefliyor.",
            "sections": [
                {"heading": "Alım yapılacak kadro ve görev yeri", "paragraphs": [
                    "Cumhurbaşkanlığı Savunma Sanayii Başkanlığı bünyesindeki projelerde çalıştırılmak üzere 26 proje bazlı sözleşmeli personel istihdam edilecektir. Alım, özel bilgi ve ihtisas gerektiren proje alanları için yapılmaktadır.",
                    "İhtisas başlıkları akıllı sistemler ve otonomiden algılayıcılara, elektronik harpten elektro-optiğe, platform sistemlerinden radar/mikrodalgaya, uzay/uydu teknolojilerinden yapay zekâ ve veri bilimine kadar uzanır."
                ]},
                {"heading": "Başvuru şartları ve adaylarda aranan nitelikler", "paragraphs": [
                    "Adayların ilanda belirtilen dört yıllık lisans programlarından mezun olması, son başvuru tarihi itibarıyla 65 yaşını doldurmamış olması ve ilgili özel bilgi/ihtisas alanlarından en az birinde en az beş yıl deneyim sahibi olması gerekir. Deneyim şartı başvurunun temel unsurlarındandır.",
                    "Son iki yıl içinde İngilizce YDS'den en az 70 puan veya ÖSYM tarafından kabul edilen eşdeğer belge istenir. İlanda, eğitimini tamamen İngilizce tamamlayan veya resmî dili İngilizce olan ülkelerde derece alan adaylar için belirli muafiyetler de düzenlenmiştir."
                ]},
                {"heading": "Başvuru tarihleri ve başvuru yöntemi", "paragraphs": [
                    "Başvurular 20 Kasım 2026 saat 10.00'da başlamış olup 21 Aralık 2026 saat 23.59'da sona erecektir. Başvurular yalnızca e-Devlet üzerinden Savunma Sanayii Başkanlığı/Kariyer Kapısı Kamu İşe Alım platformundan elektronik olarak alınır.",
                    "Adayların Kariyer Kapısı özgeçmiş formunu doldurması ve mesleki tecrübeyi gösteren barkodlu SGK hizmet dökümünü yüklemesi gerekir. Şahsen, kargo veya posta yoluyla başvuru kabul edilmez."
                ]},
                {"heading": "Adaylar için değerlendirme notu", "paragraphs": [
                    "Giriş sınavı sözlü sınav şeklinde yapılır. Adayın özel bilgi ve ihtisas alanına ilişkin bilgi düzeyi ile deneyimi değerlendirme puanının yüzde 70'ini; liyakat, temsil kabiliyeti ve göreve uygun davranışlar ise yüzde 30'unu oluşturur.",
                    "Sözlü sınavda 100 üzerinden en az 70 puan alanlar başarılı sayılır. İstenen belgelerin eksiksiz yüklenmesi ve deneyimin resmî kayıtlarla desteklenmesi önemlidir; belge eksikliği veya gerçeğe aykırı beyan başvurunun geçersiz sayılmasına yol açabilir."
                ]}
            ],
            "disclaimer": "Bu içerik Savunma Sanayii Başkanlığının resmî PDF ilanı esas alınarak hazırlanmıştır. Özel alan ve belge şartlarını başvuru öncesinde resmî PDF üzerinden kontrol edin."
        },
        "editorial_article_status": "ready"
    }
,
    {
            "title": "Doğa Koruma ve Millî Parklar Genel Müdürlüğü 406 Sözleşmeli Personel Alımı 2026",
            "institution": "Doğa Koruma ve Millî Parklar Genel Müdürlüğü",
            "description": "Doğa Koruma ve Millî Parklar Genel Müdürlüğü merkez ve taşra teşkilatında 4/B kapsamında toplam 406 sözleşmeli personel istihdam edecektir. Kadrolar destek personeli, orman muhafaza memuru, mühendis, koruma ve güvenlik görevlisi, veteriner hekim, biyolog, avukat, tekniker ve teknisyen unvanlarına dağılmaktadır. Başvurular 4 Aralık 2026 saat 10.00'da başlamış olup 13 Aralık 2026 saat 23.59'da Kariyer Kapısı üzerinden sona erecektir. Yerleştirme, ilgili pozisyonun KPSS puan türü ve özel nitelikleri dikkate alınarak puan sıralamasıyla yapılacaktır.",
            "source_url": "https://resmigazete.gov.tr/ilanlar/eskiilanlar/2026/12/20261204-4-16.pdf",
            "pdf_url": "https://resmigazete.gov.tr/ilanlar/eskiilanlar/2026/12/20261204-4-16.pdf",
            "deadline": "2026-12-13",
            "announcement_start_date": "2026-12-04",
            "application_start_date": "2026-12-04",
            "application_end_date": "2026-12-13",
            "city": "Türkiye geneli",
            "institution_type": "Genel Müdürlük",
            "recruitment_type": "4/B Sözleşmeli Personel",
            "vacancy_count": 406,
            "application_method": "https://kariyerkapisi.gov.tr/isealim",
            "positions": [
                    "Destek Personeli — 166 kişi",
                    "Orman Muhafaza Memuru — 86 kişi",
                    "Mühendis — 63 kişi",
                    "Koruma ve Güvenlik Görevlisi — 36 kişi",
                    "Veteriner Hekim — 25 kişi",
                    "Biyolog — 12 kişi",
                    "Avukat — 10 kişi",
                    "Tekniker — 6 kişi",
                    "Teknisyen — 2 kişi"
            ],
            "eligibility_rules": {
                    "education_levels": [
                            "Ortaöğretim",
                            "Ön lisans",
                            "Lisans"
                    ],
                    "kpss_years": [
                            "2026"
                    ],
                    "kpss_score_types": [
                            "P94",
                            "P93",
                            "P3"
                    ],
                    "kpss_min_score": null,
                    "special_conditions": [
                            "Pozisyona göre KPSS P94 en az 50 veya KPSS P93/P3 en az 70 puan şartı vardır.",
                            "Destek personeli temizlik ve şoför kadrolarında deneyim ve SGK meslek kodu şartları aranabilir.",
                            "Koruma ve güvenlik görevlisi için özel güvenlik kimlik kartı, sağlık ve boy şartları ile erkek olma koşulu bulunur.",
                            "Orman muhafaza memuru için ilgili ön lisans programı, KPSS P93 en az 70 ve erkek olma şartı vardır.",
                            "Her aday yalnızca bir pozisyon ve hizmet birimini tercih edebilir."
                    ]
            },
            "source_details": {
                    "verification_level": "official_pdf",
                    "verified_fields": [
                            "institution",
                            "vacancy_count",
                            "positions",
                            "education",
                            "kpss",
                            "special_conditions",
                            "application_dates",
                            "application_method"
                    ],
                    "application_links": [
                            {
                                    "label": "Kariyer Kapısı Kamu İşe Alım",
                                    "url": "https://kariyerkapisi.gov.tr/isealim"
                            }
                    ],
                    "source_documents": [
                            {
                                    "label": "Resmî Gazete – 4/B Sözleşmeli Personel Alım İlanı",
                                    "url": "https://resmigazete.gov.tr/ilanlar/eskiilanlar/2026/12/20261204-4-16.pdf"
                            },
                            {
                                    "label": "Tarım ve Orman Bakanlığı duyurusu",
                                    "url": "https://www.tarimorman.gov.tr/Haber/7417"
                            }
                    ]
            },
            "seo_title": "DKMP 406 Sözleşmeli Personel Alımı 2026: Kadrolar ve Başvuru",
            "seo_description": "Doğa Koruma ve Millî Parklar Genel Müdürlüğü 406 personel alıyor. KPSS puanları, kadro dağılımı ve 13 Aralık 2026 başvuru tarihi.",
            "seo_keywords": "DKMP 406 personel alımı, Doğa Koruma Milli Parklar personel alımı 2026, 4B sözleşmeli personel, KPSS P94 P93 P3",
            "ai_readable_content": "DKMP 406 sözleşmeli personel alımı: 166 destek personeli, 86 orman muhafaza memuru, 63 mühendis ve diğer unvanlar. Başvuru 4-13 Aralık 2026. Kariyer Kapısı üzerinden çevrim içi başvuru. KPSS alt puanı pozisyona göre 50 veya 70.",
            "editorial_article": {
                    "intro": "Doğa Koruma ve Millî Parklar Genel Müdürlüğünün 406 kişilik alımı, merkez ve taşra birimlerinde farklı eğitim düzeylerine hitap eden geniş bir kadro dağılımı sunuyor. İlan yalnızca lisans mezunlarına yönelik değil; lise ve ön lisans mezunları için de çeşitli pozisyonlar içeriyor. Adayların tek bir pozisyon ve hizmet birimi seçebilmesi nedeniyle başvuru öncesinde kontenjan tablosu ile özel koşulların birlikte incelenmesi önem taşıyor.",
                    "sections": [
                            {
                                    "heading": "Hangi kadrolara personel alınacak?",
                                    "paragraphs": [
                                            "Toplam 406 pozisyonun 21'i merkez, 385'i taşra teşkilatında bulunuyor. En yüksek kontenjan 166 kişiyle destek personeli kadrosunda. Bunun yanında 86 orman muhafaza memuru, 63 mühendis, 36 koruma ve güvenlik görevlisi, 25 veteriner hekim, 12 biyolog, 10 avukat, 6 tekniker ve 2 teknisyen alımı yapılacak. Görev yerleri merkez ve bölge müdürlükleri ile bağlı taşra birimlerine dağıtılmış durumda.",
                                            "Destek personeli pozisyonları temizlik, şoför ve aşçı görevlerini kapsıyor. Mühendislik kontenjanları gıda, bilgisayar, harita, inşaat, elektrik-elektronik, makine, su ürünleri, orman ve orman endüstrisi gibi alanlara ayrılmış. Tekniker kadrolarında ise av ve yaban hayatı, makine, elektrik ve harita alanları bulunuyor."
                                    ]
                            },
                            {
                                    "heading": "KPSS, öğrenim ve özel koşullar",
                                    "paragraphs": [
                                            "KPSS puan türü ve alt sınırı kadroya göre değişiyor. Ortaöğretim düzeyindeki bazı pozisyonlarda P94 en az 50; ön lisans pozisyonlarında P93 en az 70; lisans pozisyonlarında P3 en az 70 puan isteniyor. Bu nedenle tek bir genel taban puan üzerinden değerlendirme yapmak doğru değildir.",
                                            "Bazı destek personeli kadrolarında ilgili işte çalışma süresi ve karekodlu SGK hizmet dökümü aranıyor. Şoför pozisyonlarında sürücü belgesi sınıfı ve belirli görev yerlerinde SRC belgesi gerekiyor. Güvenlik görevlisi kadrosunda geçerli özel güvenlik kimlik kartı, sağlık koşulları, en az boy şartı ve erkek olma koşulu bulunuyor. Orman muhafaza memurluğunda ilgili ön lisans mezuniyeti ve erkek olma koşulu yer alıyor."
                                    ]
                            },
                            {
                                    "heading": "Başvuru takvimi ve yöntemi",
                                    "paragraphs": [
                                            "Başvurular 4 Aralık 2026 saat 10.00'da açılmıştır ve 13 Aralık 2026 saat 23.59'da sona erecektir. Başvuru yalnızca e-Devlet üzerinden Tarım ve Orman Bakanlığı Kariyer Kapısı Kamu İşe Alım hizmeti veya Kariyer Kapısı platformu aracılığıyla çevrim içi yapılır. Posta veya başka yöntemlerle yapılan başvurular kabul edilmez.",
                                            "Aday yalnızca bir pozisyon ve hizmet birimini tercih edebilir. Birden fazla başvuru yapılması hâlinde başvurular geçersiz sayılabilir. Belgelerin sisteme doğru ve eksiksiz yüklenmesi adayın sorumluluğundadır."
                                    ]
                            },
                            {
                                    "heading": "Yerleştirme ve adayların dikkat etmesi gerekenler",
                                    "paragraphs": [
                                            "İlanda yazılı veya sözlü sınav öngörülmemiş; yerleştirme ilgili 2026 KPSS puan türüne göre en yüksek puandan başlayarak yapılacaktır. Her unvan için asıl kontenjan kadar aday ve asıl sayısının beş katı yedek aday belirlenmesi öngörülüyor.",
                                            "Başvuru yapmadan önce görev yeri, mezuniyet programı, puan türü, asgari puan ve varsa deneyim/sertifika koşulları resmî PDF'deki tablolarla karşılaştırılmalıdır. Özellikle destek personeli ve güvenlik pozisyonlarının özel şartları birbirinden farklıdır. İlanın bağlayıcı metni Resmî Gazete'deki PDF'dir; süreçte yapılabilecek değişiklikler için kurumun resmî duyuruları takip edilmelidir."
                                    ]
                            }
                    ],
                    "disclaimer": "Bu içerik kurumun resmî duyurusu ve ilan belgesi esas alınarak hazırlanmıştır. Başvuru öncesinde ilanın güncel sürümünü ve özel şartları resmî kaynaktan kontrol edin."
            },
            "editorial_article_status": "ready"
    },
    {
            "title": "Bursa Teknik Üniversitesi 2 Sözleşmeli Destek Personeli Alımı 2026",
            "institution": "Bursa Teknik Üniversitesi",
            "description": "Bursa Teknik Üniversitesi, 4/B kapsamında ortaöğretim mezunu 2 kadın destek personeli alacaktır. Adayların 2026 KPSS P94 puan türünden en az 70 almış olması, son başvuru tarihi itibarıyla 35 yaşından gün almamış olması ve ilanda belirtilen hizmetli görevlerini yerine getirebilmesi gerekir. Başvurular 10 Aralık 2026'da başlayıp 28 Aralık 2026 saat 13.00'te sona erecektir. Yerleştirme yazılı veya sözlü sınav yapılmadan KPSS puan sıralamasıyla yapılacaktır.",
            "source_url": "https://personel.btu.edu.tr/tr/duyuru/detay/55471/universitemize-2-sozlesmeli-destek-personeli-alinacagina-dair-i%CC%87lan",
            "pdf_url": "https://depo.btu.edu.tr/img/duyurular/1796886161_a45871d433d8e9280c9e.pdf",
            "deadline": "2026-12-28",
            "announcement_start_date": "2026-12-10",
            "application_start_date": "2026-12-10",
            "application_end_date": "2026-12-28",
            "city": "Bursa",
            "institution_type": "Devlet Üniversitesi",
            "recruitment_type": "4/B Sözleşmeli Destek Personeli",
            "vacancy_count": 2,
            "application_method": "https://kariyerkapisi.gov.tr/isealim",
            "positions": [
                    "Destek Personeli (Hizmetli) — 2 kişi — Ortaöğretim — KPSS P94"
            ],
            "eligibility_rules": {
                    "education_levels": [
                            "Ortaöğretim"
                    ],
                    "kpss_years": [
                            "2026"
                    ],
                    "kpss_score_types": [
                            "P94"
                    ],
                    "kpss_min_score": 70,
                    "departments": [
                            "Ortaöğretim (lise ve dengi) – herhangi bir alan"
                    ],
                    "special_conditions": [
                            "İlanda kadın aday şartı vardır.",
                            "Son başvuru tarihi itibarıyla 35 yaşından gün almamış olmak.",
                            "Örgün yükseköğretim programlarında aktif/pasif öğrenci kaydı bulunan veya bu programlardan mezun olanlar başvuramaz; açık/uzaktan öğretim istisnası ilanda belirtilmiştir.",
                            "Temizlik, taşıma, servis, çevre düzenlemesi ve benzeri hizmetli görevlerini yerine getirebilmek."
                    ]
            },
            "source_details": {
                    "verification_level": "official_notice_and_pdf",
                    "verified_fields": [
                            "institution",
                            "vacancy_count",
                            "position",
                            "education",
                            "gender",
                            "kpss",
                            "age",
                            "application_dates",
                            "application_method",
                            "duties"
                    ],
                    "application_links": [
                            {
                                    "label": "Kariyer Kapısı Kamu İşe Alım",
                                    "url": "https://kariyerkapisi.gov.tr/isealim"
                            }
                    ],
                    "source_documents": [
                            {
                                    "label": "Bursa Teknik Üniversitesi resmî duyurusu",
                                    "url": "https://personel.btu.edu.tr/tr/duyuru/detay/55471/universitemize-2-sozlesmeli-destek-personeli-alinacagina-dair-i%CC%87lan"
                            },
                            {
                                    "label": "4/B ilan metni PDF",
                                    "url": "https://depo.btu.edu.tr/img/duyurular/1796886161_a45871d433d8e9280c9e.pdf"
                            }
                    ]
            },
            "seo_title": "Bursa Teknik Üniversitesi 2 Destek Personeli Alımı 2026",
            "seo_description": "Bursa Teknik Üniversitesi 2 kadın destek personeli alıyor. Lise mezuniyeti, KPSS P94 70 ve 28 Aralık 2026 son başvuru tarihi.",
            "seo_keywords": "Bursa Teknik Üniversitesi personel alımı 2026, destek personeli, KPSS P94 70, lise mezunu kamu ilanı",
            "ai_readable_content": "Bursa Teknik Üniversitesi 2 destek personeli alımı. Ortaöğretim mezunu kadın adaylar için KPSS P94 en az 70. Başvuru 10-28 Aralık 2026, Kariyer Kapısı üzerinden.",
            "editorial_article": {
                    "intro": "Bursa Teknik Üniversitesi, 10 Aralık 2026 tarihli duyurusuyla 4/B sözleşmeli statüde iki destek personeli alacağını açıkladı. İlan, ortaöğretim mezunu kadın adaylara yöneliktir ve yerleştirme KPSS puan sıralamasıyla yapılacaktır. Başvuru öncesinde adayların yalnızca genel şartları değil, görev tanımını ve öğrenim/yaş koşullarını da dikkatle incelemesi gerekir.",
                    "sections": [
                            {
                                    "heading": "Kontenjan ve pozisyonun kapsamı",
                                    "paragraphs": [
                                            "Üniversite bünyesinde iki destek personeli istihdam edilecektir. İlan edilen pozisyon yardımcı hizmetler sınıfındaki hizmetli görevlerini kapsar. Görevler; sınıf, laboratuvar, salon, çalışma odası ve ortak alanların temizliği, atıkların toplanması, tuvalet ve lavaboların temizliği, malzeme ve eşya taşınması, bahçe ve çevre düzenlemesi ile ihtiyaç duyulan birimlerde servis hizmetlerini içerebilir.",
                                            "Üniversite, personelin kendi birimlerinde veya bağlı birimlerde görevlendirilmesini öngörmektedir. Bu nedenle adayların görev tanımında sayılan temizlik, taşıma, çevre düzenlemesi ve benzeri işlerin tamamını yapmaya uygun olması beklenir."
                                    ]
                            },
                            {
                                    "heading": "Öğrenim, KPSS ve aday koşulları",
                                    "paragraphs": [
                                            "Başvuru için lise ve dengi ortaöğretim mezunu olmak yeterlidir; belirli bir lise alanı şartı belirtilmemiştir. Adayların 2026 KPSS B grubu P94 puan türünden en az 70 puan almış olması gerekir. İlanda iki kişilik kontenjan kadın adaylar için ayrılmıştır.",
                                            "Son başvuru tarihi itibarıyla 35 yaşından gün almamış olma koşulu vardır. Örgün yükseköğretim programlarında aktif veya pasif öğrenci kaydı bulunan ya da bu programlardan mezun olan adaylar başvuramaz. Açık öğretim ve uzaktan öğretim programlarında kayıtlı olanlar bakımından ilanda istisna düzenlenmiştir. Sağlık raporu, yerleşmeye hak kazanılması hâlinde istenecektir."
                                    ]
                            },
                            {
                                    "heading": "Başvuru tarihleri ve elektronik başvuru",
                                    "paragraphs": [
                                            "Başvurular 10 Aralık 2026 tarihinde başlamış olup 28 Aralık 2026 tarihinde sona erecektir. Başvurular Kariyer Kapısı Kamu İşe Alım platformundan veya e-Devlet üzerinden Bursa Teknik Üniversitesi başvuru hizmeti aracılığıyla çevrim içi yapılır. Başlangıç ve bitiş saatleri resmî PDF'deki takvime göre dikkate alınmalıdır.",
                                            "Kariyer Kapısı ekranında başvurunun tamamlandığını gösteren onay bilgisi kontrol edilmelidir. Diploma, KPSS ve kimlik verileri sistem tarafından otomatik getirilemezse adayın ilgili belgeleri yüklemesi gerekir. Şahsen veya posta yoluyla başvuru kabul edilmez."
                                    ]
                            },
                            {
                                    "heading": "Değerlendirme ve sonuçlar",
                                    "paragraphs": [
                                            "İlanda yazılı veya sözlü sınav yapılmayacağı, yerleştirmenin 2026 KPSS B grubu puan sıralamasına göre gerçekleştirileceği belirtilmiştir. Puan eşitliği hâlinde mezuniyet tarihi ve ardından doğum tarihi gibi ilanda açıklanan ölçütler uygulanacaktır.",
                                            "Sonuçların 6 Ocak 2027 tarihinde üniversitenin resmî internet sitesinde açıklanması planlanmıştır. Adayların başvuru ekranındaki bilgileri ve resmî duyuruları takip etmesi gerekir. İlanın tam görev tanımı, genel koşullar ve belge listesi üniversitenin yayımladığı PDF'de yer almaktadır."
                                    ]
                            }
                    ],
                    "disclaimer": "Bu içerik kurumun resmî duyurusu ve ilan belgesi esas alınarak hazırlanmıştır. Başvuru öncesinde ilanın güncel sürümünü ve özel şartları resmî kaynaktan kontrol edin."
            },
            "editorial_article_status": "ready"
    },
    {
            "title": "Sivas Bilim ve Teknoloji Üniversitesi 2 Sözleşmeli Teknisyen Alımı 2026",
            "institution": "Sivas Bilim ve Teknoloji Üniversitesi",
            "description": "Sivas Bilim ve Teknoloji Üniversitesi 4/B kapsamında ortaöğretim mezunu 2 teknisyen alacaktır. Her iki pozisyon Makine Teknolojisi veya Makine ve Tasarım Teknolojisi alanlarından mezuniyet gerektirir. 2026 KPSS P94 puan türünden en az 60 puan, 35 yaşını doldurmamış olma ve vardiyalı çalışmaya uygunluk şartları bulunur. İkinci pozisyonda ayrıca CNC/freze operatörlüğü alanlarında toplam en az iki yıl deneyim istenir. Başvurular 8-22 Aralık 2026 tarihleri arasında alınır.",
            "source_url": "https://personel.sivas.edu.tr/duyurular/08-12-2026-tarihli-sozlesmeli-personel-alim-ilani-c0d5410579d3542e",
            "pdf_url": "https://personel.sivas.edu.tr/uploads/announcements/attachments/c76f7deb2625725134cdfc992a16dafc.pdf",
            "deadline": "2026-12-22",
            "announcement_start_date": "2026-12-08",
            "application_start_date": "2026-12-08",
            "application_end_date": "2026-12-22",
            "city": "Sivas",
            "institution_type": "Devlet Üniversitesi",
            "recruitment_type": "4/B Sözleşmeli Personel",
            "vacancy_count": 2,
            "application_method": "https://kariyerkapisi.gov.tr/isealim",
            "positions": [
                    "Teknisyen (TS1) — 1 kişi — Makine Teknolojisi / Makine ve Tasarım Teknolojisi — KPSS P94 en az 60",
                    "Teknisyen (TS2) — 1 kişi — Makine Teknolojisi / Makine ve Tasarım Teknolojisi — KPSS P94 en az 60; CNC/freze alanında 2 yıl deneyim"
            ],
            "eligibility_rules": {
                    "education_levels": [
                            "Ortaöğretim"
                    ],
                    "kpss_years": [
                            "2026"
                    ],
                    "kpss_score_types": [
                            "P94"
                    ],
                    "kpss_min_score": 60,
                    "departments": [
                            "Makine Teknolojisi",
                            "Makine ve Tasarım Teknolojisi"
                    ],
                    "age_max": 34,
                    "special_conditions": [
                            "Her iki kadro için son başvuru tarihi itibarıyla 35 yaşını doldurmamış olmak.",
                            "TS2 için lise mezuniyetinden sonra ilgili CNC/freze operatörlüğü mesleklerinden birinde toplam en az 2 yıl deneyim ve SGK hizmet dökümü gerekir.",
                            "Vardiyalı çalışma sistemine uygun olmak.",
                            "İlanda erkek aday koşulu yer almaktadır."
                    ]
            },
            "source_details": {
                    "verification_level": "official_notice_and_pdf",
                    "verified_fields": [
                            "institution",
                            "vacancy_count",
                            "positions",
                            "education",
                            "kpss",
                            "age",
                            "experience",
                            "gender",
                            "application_dates",
                            "application_method"
                    ],
                    "application_links": [
                            {
                                    "label": "Kariyer Kapısı Kamu İşe Alım",
                                    "url": "https://kariyerkapisi.gov.tr/isealim"
                            }
                    ],
                    "source_documents": [
                            {
                                    "label": "Üniversitenin resmî duyurusu",
                                    "url": "https://personel.sivas.edu.tr/duyurular/08-12-2026-tarihli-sozlesmeli-personel-alim-ilani-c0d5410579d3542e"
                            },
                            {
                                    "label": "Sözleşmeli personel ilanı PDF",
                                    "url": "https://personel.sivas.edu.tr/uploads/announcements/attachments/c76f7deb2625725134cdfc992a16dafc.pdf"
                            }
                    ]
            },
            "seo_title": "Sivas Bilim ve Teknoloji Üniversitesi 2 Teknisyen Alımı 2026",
            "seo_description": "Sivas Bilim ve Teknoloji Üniversitesi 2 teknisyen alıyor. Makine alanı lise mezuniyeti, KPSS P94 60 ve 22 Aralık son başvuru.",
            "seo_keywords": "Sivas Bilim ve Teknoloji Üniversitesi personel alımı, teknisyen alımı 2026, KPSS P94 60, CNC teknisyen",
            "ai_readable_content": "Sivas Bilim ve Teknoloji Üniversitesi 2 sözleşmeli teknisyen alımı. Makine Teknolojisi alanı lise mezuniyeti, KPSS P94 en az 60. İkinci kadro için 2 yıl CNC/freze deneyimi. Başvuru 8-22 Aralık 2026.",
            "editorial_article": {
                    "intro": "Sivas Bilim ve Teknoloji Üniversitesi, 8 Aralık 2026 tarihli resmî duyurusuyla iki sözleşmeli teknisyen pozisyonu için başvuru almaya başladı. İlanın iki kadrosu da ortaöğretim düzeyindedir ve makine teknolojisi alanındaki mesleki eğitime odaklanır. Pozisyonlardan birinde ek deneyim koşulu bulunduğundan adayların iki ilan kodunu birbirinden ayırması önemlidir.",
                    "sections": [
                            {
                                    "heading": "Kontenjan ve pozisyon ayrıntıları",
                                    "paragraphs": [
                                            "Toplam iki teknisyen alınacaktır. TS1 kodlu pozisyon bir kişiliktir; TS2 kodlu pozisyon da bir kişiliktir. Her iki pozisyonda Makine Teknolojisi veya Makine ve Tasarım Teknolojisi alanlarından mezuniyet istenmektedir. İlan, genel lise mezuniyetinin tek başına yeterli olmadığını, belirtilen alanlardan birinin aranacağını açıkça düzenler.",
                                            "TS2 kodlu pozisyon, CNC freze ve ilgili makine operatörlüğü alanlarında mesleki tecrübe gerektirir. Adayın lise mezuniyetinden sonra belirtilen mesleklerden birinde veya birkaçında toplam en az iki yıl çalışmış olması ve bunu barkodlu SGK hizmet dökümüyle belgelemesi beklenir."
                                    ]
                            },
                            {
                                    "heading": "KPSS ve diğer başvuru şartları",
                                    "paragraphs": [
                                            "Her iki kadro için 2026 KPSS B grubu P94 puan türünden en az 60 puan alınmış olmalıdır. Son başvuru tarihi itibarıyla 35 yaşını doldurmamış olmak gerekir. İlanda erkek aday koşulu ve vardiyalı çalışma sistemine uygunluk şartı da yer almaktadır.",
                                            "Adayların örgün ön lisans veya lisans programlarında aktif ya da pasif öğrenci kaydının bulunmaması gerekir; açık öğretim ve uzaktan öğretim öğrencileri için istisna belirtilmiştir. Sağlık kurulu raporu tehlikeli işlerde çalışabilir ibaresini içerecek şekilde yerleşmeye hak kazanan adaylardan istenecektir."
                                    ]
                            },
                            {
                                    "heading": "Başvuru yöntemi ve takvim",
                                    "paragraphs": [
                                            "Başvurular 8 Aralık 2026 saat 09.00'da başlamış olup 22 Aralık 2026 saat 13.00'te sona erecektir. Başvurular e-Devlet üzerinden Sivas Bilim ve Teknoloji Üniversitesi-Kariyer Kapısı Kamu İşe Alım hizmeti veya Kariyer Kapısı platformu aracılığıyla çevrim içi yapılır.",
                                            "Her aday yalnızca bir pozisyon için başvuru yapabilir. Birden fazla pozisyona başvurulması hâlinde tüm başvurular geçersiz sayılabilir. Diploma ve KPSS bilgileri sistemden otomatik alınabilir; otomatik aktarılmayan belgeler aday tarafından yüklenmelidir."
                                    ]
                            },
                            {
                                    "heading": "Yerleştirme ve sınav süreci",
                                    "paragraphs": [
                                            "Alım, yazılı veya sözlü sınav yapılmaksızın KPSS puan sıralamasına göre gerçekleştirilecektir. İlan edilen her pozisyon için en yüksek puanlı adaylardan başlayarak asıl ve yedek listeler oluşturulacaktır. Puan eşitliğinde mezuniyet tarihi, doğum tarihi ve gerekirse kura gibi ilanda belirtilen ölçütler uygulanır.",
                                            "Başvuru yapacak adayların özellikle TS2 pozisyonunun deneyim koşulunu ve ilgili SGK meslek kodlarını resmî PDF'den kontrol etmesi gerekir. İlanın güncel sürümü ve sonuç duyuruları üniversitenin Personel Daire Başkanlığı sayfasında yayımlanır."
                                    ]
                            }
                    ],
                    "disclaimer": "Bu içerik kurumun resmî duyurusu ve ilan belgesi esas alınarak hazırlanmıştır. Başvuru öncesinde ilanın güncel sürümünü ve özel şartları resmî kaynaktan kontrol edin."
            },
            "editorial_article_status": "ready"
    },
    {
            "title": "Türkiye Bilimler Akademisi 5 TÜBA Uzmanı Alımı 2026",
            "institution": "Türkiye Bilimler Akademisi (TÜBA)",
            "description": "Türkiye Bilimler Akademisi, Ankara ve İstanbul ofislerinde görevlendirilmek üzere toplam 5 TÜBA Uzmanı alacaktır. Başvurular 4-14 Aralık 2026 tarihleri arasında Kariyer Kapısı üzerinden elektronik olarak yapılır. Adayların 657 sayılı Kanun'un genel şartlarını sağlaması, ilandaki lisans ve uzmanlık koşullarını karşılaması, son beş yıl içinde YDS'den en az C düzeyinde veya kabul edilen eşdeğer yabancı dil belgesi sunması gerekir. Değerlendirme, başvuru kodu bazında ön değerlendirme puanı ve sınav aşamalarıyla yürütülür.",
            "source_url": "https://www.tuba.gov.tr/tr/duyurular/turkiye-bilimler-akademisi-baskanligindan-personel-ilani-5",
            "pdf_url": null,
            "deadline": "2026-12-14",
            "announcement_start_date": "2026-12-01",
            "application_start_date": "2026-12-04",
            "application_end_date": "2026-12-14",
            "city": "Ankara / İstanbul",
            "institution_type": "Kamu Kurumu",
            "recruitment_type": "Uzman Personel",
            "vacancy_count": 5,
            "application_method": "https://kariyerkapisi.gov.tr/isealim",
            "positions": [
                    "TÜBA Uzmanı — toplam 5 kişi — başvuru kodları TU1A (Ankara), TU2A (Ankara/Mali Hizmetler), TU3A (İstanbul)"
            ],
            "eligibility_rules": {
                    "education_levels": [
                            "Lisans",
                            "Yüksek lisans",
                            "Doktora"
                    ],
                    "special_conditions": [
                            "657 sayılı Kanun'un genel şartları ve TÜBA Personel Yönetmeliği hükümleri aranır.",
                            "Son beş yıl içinde YDS'den en az C düzeyinde veya ÖSYM tarafından kabul edilen eşdeğer yabancı dil belgesi gerekir; YÖKDİL kabul edilmez.",
                            "Adayların ilandaki uzmanlık, deneyim ve başvuru koduna ilişkin özel koşulları sağlaması gerekir.",
                            "Her aday yalnızca bir başvuru kodu seçebilir."
                    ]
            },
            "source_details": {
                    "verification_level": "official_notice",
                    "verified_fields": [
                            "institution",
                            "vacancy_count",
                            "positions",
                            "application_dates",
                            "application_method",
                            "foreign_language",
                            "evaluation_process"
                    ],
                    "application_links": [
                            {
                                    "label": "Kariyer Kapısı Kamu İşe Alım",
                                    "url": "https://kariyerkapisi.gov.tr/isealim"
                            }
                    ],
                    "source_documents": [
                            {
                                    "label": "TÜBA resmî personel ilanı",
                                    "url": "https://www.tuba.gov.tr/tr/duyurular/turkiye-bilimler-akademisi-baskanligindan-personel-ilani-5"
                            }
                    ]
            },
            "seo_title": "TÜBA 5 Uzman Alımı 2026: Başvuru Tarihleri ve Şartlar",
            "seo_description": "Türkiye Bilimler Akademisi 5 uzman alıyor. Ankara ve İstanbul başvuru kodları, YDS C şartı ve 14 Aralık 2026 son başvuru tarihi.",
            "seo_keywords": "TÜBA uzman alımı 2026, Türkiye Bilimler Akademisi personel alımı, YDS C, Kariyer Kapısı",
            "ai_readable_content": "TÜBA 2026 yılı uzman alımı kapsamında toplam 5 uzman pozisyonu açtı. Başvurular 4-14 Aralık 2026 arasında Kariyer Kapısı'ndan alınır. YDS en az C veya eşdeğer belge ve ilandaki deneyim/uzmanlık koşulları aranır.",
            "editorial_article": {
                    "intro": "Türkiye Bilimler Akademisi, 2026 yılı için toplam beş TÜBA Uzmanı pozisyonunda personel alımı gerçekleştireceğini duyurdu. Alım Ankara merkezinin yanı sıra İstanbul çalışma ofislerini de kapsıyor. İlan, klasik bir KPSS taban puan sıralaması yerine başvuru kodlarına göre uzmanlık, eğitim, yabancı dil ve deneyim bileşenlerini içeren değerlendirme süreci öngörüyor.",
                    "sections": [
                            {
                                    "heading": "Kontenjan ve görev yerleri",
                                    "paragraphs": [
                                            "TÜBA'nın toplam beş uzman pozisyonu için başvuru alınacaktır. Adaylar TU1A koduyla Ankara, TU2A koduyla Ankara/Mali hizmetler veya TU3A koduyla İstanbul ofisi için başvuru yapabilir. Her aday yalnızca bir başvuru kodu seçebilir; birden fazla kod üzerinden başvuru yapılması geçersizliğe neden olabilir.",
                                            "TÜBA merkezinin Ankara'da bulunması ve İstanbul'da çalışma ofislerinin bulunması nedeniyle başvuru kodu, adayın çalışmayı talep ettiği yer ve alanla ilişkilidir. Kurum, ihtiyaç hâlinde personelin ofisini değiştirme veya ofis bazlı görevlendirme yapma hakkını saklı tutmaktadır."
                                    ]
                            },
                            {
                                    "heading": "Eğitim, yabancı dil ve uzmanlık koşulları",
                                    "paragraphs": [
                                            "Adayların 657 sayılı Devlet Memurları Kanunu'nun genel şartlarını ve TÜBA Personel Yönetmeliği hükümlerini sağlaması gerekir. İlanda uzman pozisyonu için lisans, yüksek lisans veya doktora düzeyindeki eğitim bilgileri ile ilgili uzmanlık alanı ve mesleki deneyime ilişkin özel şartlar düzenlenmiştir.",
                                            "Son başvuru tarihinden önceki beş yıl içinde YDS'den en az C düzeyinde puan veya ÖSYM tarafından kabul edilen eşdeğer yabancı dil belgesi istenir. İlan metninde YÖKDİL belgesinin kabul edilmediği açıkça belirtilmiştir. Adayların ilgili başvuru kodunun özel şartlarını ve deneyim kanıtlarını resmî duyurudaki ayrıntılı açıklamalarla karşılaştırması gerekir."
                                    ]
                            },
                            {
                                    "heading": "Başvuru tarihleri ve belgeler",
                                    "paragraphs": [
                                            "Başvurular 4 Aralık 2026 tarihinde başlamış olup 14 Aralık 2026 tarihinde sona erecektir. Başvuru yalnızca e-Devlet üzerinden Kariyer Kapısı Kamu İşe Alım platformundan elektronik olarak yapılır. Elden, posta, kargo veya e-posta yoluyla yapılan başvurular değerlendirmeye alınmaz.",
                                            "Özgeçmiş, mezuniyet ve transkript bilgileri, yabancı dil belgesi, SGK hizmet dökümü ve görev/deneyim belgeleri gibi ilanda sayılan dokümanlar başvuru sırasında sisteme yüklenmelidir. Eksik belge ve bilgi içeren başvuruların değerlendirmeye alınmaması mümkündür."
                                    ]
                            },
                            {
                                    "heading": "Ön değerlendirme ve sınav süreci",
                                    "paragraphs": [
                                            "TÜBA, başvuru kodları için ayrı ayrı ön değerlendirme puanı hesaplayacak ve en yüksek puanlı adaylardan başlayarak kadro sayısının dört katı kadar adayı sınava davet edecektir. Ön değerlendirme bileşenleri lisans mezuniyet ortalaması, yabancı dil ve mesleki deneyim gibi ölçütleri kapsar.",
                                            "Ön değerlendirme puanı sınava davet sıralamasında kullanılır; nihai başarı yazılı ve/veya sözlü sınav puanına göre belirlenir. Adaylar, başvuru ekranında işlemin başarıyla tamamlandığını gösteren onayı görmeli ve kurumun duyurularını takip etmelidir."
                                    ]
                            }
                    ],
                    "disclaimer": "Bu içerik kurumun resmî duyurusu ve ilan belgesi esas alınarak hazırlanmıştır. Başvuru öncesinde ilanın güncel sürümünü ve özel şartları resmî kaynaktan kontrol edin."
            },
            "editorial_article_status": "ready"
    },
    {
            "title": "Kültür ve Turizm Bakanlığı 20 Uzman Yardımcısı Alımı 2026",
            "institution": "Kültür ve Turizm Bakanlığı",
            "description": "Kültür ve Turizm Bakanlığı merkez teşkilatında 20 Kültür ve Turizm Uzman Yardımcısı istihdam edecektir. Kontenjan mimarlık, şehir ve bölge planlama, makine mühendisliği, çevre mühendisliği, iktisat/işletme, kamu yönetimi, uluslararası ilişkiler ve sanat tarihi alanlarına dağıtılmıştır. Adaylardan ilgili lisans programı mezuniyeti, 2025 veya 2026 KPSS'de ilgili puan türünden en az 80 puan ve 35 yaşını doldurmamış olma şartı aranır. Başvurular 9-23 Aralık 2026 tarihleri arasında Kariyer Kapısı üzerinden alınır.",
            "source_url": "https://www.resmigazete.gov.tr/ilanlar/eskiilanlar/2026/11/20261124-4-6.pdf",
            "pdf_url": "https://www.resmigazete.gov.tr/ilanlar/eskiilanlar/2026/11/20261124-4-6.pdf",
            "deadline": "2026-12-23",
            "announcement_start_date": "2026-11-24",
            "application_start_date": "2026-12-09",
            "application_end_date": "2026-12-23",
            "city": "Ankara",
            "institution_type": "Bakanlık",
            "recruitment_type": "Uzman Yardımcısı / Yarışma Sınavı",
            "vacancy_count": 20,
            "application_method": "https://kariyerkapisi.gov.tr/isealim",
            "positions": [
                    "Mimarlık — 3 kişi — KPSS P3 en az 80",
                    "Şehir ve Bölge Planlama — 3 kişi — KPSS P3 en az 80",
                    "Makine Mühendisliği — 3 kişi — KPSS P3 en az 80",
                    "Çevre Mühendisliği — 2 kişi — KPSS P3 en az 80",
                    "İktisat / İşletme — 3 kişi — KPSS P28 en az 80",
                    "Kamu Yönetimi / Siyaset Bilimi ve Kamu Yönetimi — 2 kişi — KPSS P29 en az 80",
                    "Uluslararası İlişkiler — 3 kişi — KPSS P34 en az 80",
                    "Sanat Tarihi — 1 kişi — KPSS P3 en az 80"
            ],
            "eligibility_rules": {
                    "education_levels": [
                            "Lisans"
                    ],
                    "kpss_years": [
                            "2025",
                            "2026"
                    ],
                    "kpss_score_types": [
                            "P3",
                            "P28",
                            "P29",
                            "P34"
                    ],
                    "kpss_min_score": 80,
                    "age_max": 34,
                    "departments": [
                            "Mimarlık",
                            "Şehir ve Bölge Planlama",
                            "Makine Mühendisliği",
                            "Çevre Mühendisliği",
                            "İktisat",
                            "İşletme",
                            "Kamu Yönetimi",
                            "Siyaset Bilimi ve Kamu Yönetimi",
                            "Uluslararası İlişkiler",
                            "Sanat Tarihi"
                    ],
                    "special_conditions": [
                            "Sınavın yapılacağı yılın 1 Ocak günü itibarıyla 35 yaşını doldurmamış olmak.",
                            "İlgili bölüm için belirtilen KPSS puan türünden en az 80 puan almak.",
                            "Sözlü yarışma sınavına katılmaya hak kazanacak adaylar, alan kontenjanının dört katı olarak puan sırasıyla belirlenir."
                    ]
            },
            "source_details": {
                    "verification_level": "official_pdf",
                    "verified_fields": [
                            "institution",
                            "vacancy_count",
                            "positions",
                            "education",
                            "kpss",
                            "age",
                            "application_dates",
                            "application_method",
                            "exam_process"
                    ],
                    "application_links": [
                            {
                                    "label": "Kariyer Kapısı Kamu İşe Alım",
                                    "url": "https://kariyerkapisi.gov.tr/isealim"
                            }
                    ],
                    "source_documents": [
                            {
                                    "label": "Resmî Gazete – Kültür ve Turizm Uzman Yardımcılığı Yarışma Sınav İlanı",
                                    "url": "https://www.resmigazete.gov.tr/ilanlar/eskiilanlar/2026/11/20261124-4-6.pdf"
                            }
                    ]
            },
            "seo_title": "Kültür ve Turizm Bakanlığı 20 Uzman Yardımcısı Alımı 2026",
            "seo_description": "Kültür ve Turizm Bakanlığı 20 uzman yardımcısı alıyor. KPSS P3/P28/P29/P34 en az 80, lisans bölümleri ve 23 Aralık son başvuru.",
            "seo_keywords": "Kültür ve Turizm Bakanlığı uzman yardımcısı alımı 2026, 20 personel, KPSS 80, KPSS P28 P29 P34",
            "ai_readable_content": "Kültür ve Turizm Bakanlığı 20 uzman yardımcısı alımı. 8 farklı bölüm grubu için KPSS 80 ve üzeri, 35 yaş şartı. Başvuru 9-23 Aralık 2026, Kariyer Kapısı.",
            "editorial_article": {
                    "intro": "Kültür ve Turizm Bakanlığı, merkez teşkilatında görevlendirilmek üzere 20 Kültür ve Turizm Uzman Yardımcısı alımı için yarışma sınavı ilanı yayımladı. İlan sekiz farklı lisans alanını kapsıyor ve her bölüm grubu için ayrı kontenjan ile KPSS puan türü belirliyor. Adayların başvuru yapmadan önce mezun oldukları programın hangi kod ve puan türü altında değerlendirildiğini kontrol etmesi gerekiyor.",
                    "sections": [
                            {
                                    "heading": "Kontenjanlar ve bölüm dağılımı",
                                    "paragraphs": [
                                            "Toplam 20 kadronun 3'ü mimarlık, 3'ü şehir ve bölge planlama, 3'ü makine mühendisliği, 2'si çevre mühendisliği, 3'ü iktisat/işletme, 2'si kamu yönetimi/siyaset bilimi ve kamu yönetimi, 3'ü uluslararası ilişkiler ve 1'i sanat tarihi mezunlarına ayrılmıştır. Görev yeri Bakanlığın merkez teşkilatıdır.",
                                            "İlan, bölüm bazında kontenjan ve puan türünü ayrı ayrı belirlediği için adaylar yalnızca genel başlığa bakarak uygunluk değerlendirmesi yapmamalıdır. Örneğin bazı bölümler P3, iktisat ve işletme P28, kamu yönetimi P29, uluslararası ilişkiler ise P34 puan türüyle değerlendirilir."
                                    ]
                            },
                            {
                                    "heading": "KPSS puanı ve yaş koşulu",
                                    "paragraphs": [
                                            "Adayların 2025 veya 2026 yılında yapılan KPSS'de başvurdukları bölüm için belirtilen puan türünden en az 80 puan almış olması gerekir. İlgili puan türü bölüm grubuna göre P3, P28, P29 veya P34 olarak düzenlenmiştir.",
                                            "Sınavın yapılacağı yılın 1 Ocak günü itibarıyla 35 yaşını doldurmamış olmak gerekir. İlanda bu koşul 1 Ocak 1992 ve daha sonra doğan adaylar şeklinde açıklanmıştır. Ayrıca 657 sayılı Devlet Memurları Kanunu'nun genel memuriyet şartları aranır."
                                    ]
                            },
                            {
                                    "heading": "Başvuru takvimi ve başvuru kanalı",
                                    "paragraphs": [
                                            "Başvurular 9 Aralık 2026 tarihinde başlamış olup 23 Aralık 2026 tarihinde sona erecektir. Başvuru, e-Devlet üzerinden Bakanlığın veya Kariyer Kapısı Kamu İşe Alım platformunun elektronik başvuru ekranından yapılır. Elden veya posta yoluyla başvuru kabul edilmez.",
                                            "Adayların mezuniyet, KPSS ve kimlik bilgilerini kontrol etmesi, sistem tarafından otomatik aktarılmayan belgeleri zamanında yüklemesi ve başvurunun tamamlandığını gösteren onay ekranını saklaması önerilir. Son gün yaşanabilecek yoğunluk nedeniyle başvurunun erken tamamlanması önemlidir."
                                    ]
                            },
                            {
                                    "heading": "Yarışma sınavı ve aday sıralaması",
                                    "paragraphs": [
                                            "Sınav sözlü yarışma sınavı şeklinde yapılacaktır. Her öğrenim dalı için KPSS puanlarına göre ayrı sıralama oluşturulur ve ilgili kontenjanın dört katı kadar aday sözlü sınava davet edilir. Son sıradaki adayla eşit puana sahip olanlar da sınava katılma hakkı kazanabilir.",
                                            "Adayların sınav konuları, sınav yeri ve diğer süreç bilgileri Bakanlığın resmî duyurularında açıklanacaktır. İlanın bağlayıcı metni Resmî Gazete'de yayımlanan PDF'dir. Mezuniyet denkliği, KPSS puan türü ve yaş şartı başvuru öncesinde bu metinden kontrol edilmelidir."
                                    ]
                            }
                    ],
                    "disclaimer": "Bu içerik kurumun resmî duyurusu ve ilan belgesi esas alınarak hazırlanmıştır. Başvuru öncesinde ilanın güncel sürümünü ve özel şartları resmî kaynaktan kontrol edin."
            },
            "editorial_article_status": "ready"
    },
    {
            "title": "Hâkimler ve Savcılar Kurulu 8 Kadrolu Personel Alımı 2026",
            "institution": "Hâkimler ve Savcılar Kurulu",
            "description": "Hâkimler ve Savcılar Kurulu Genel Sekreterliği bünyesinde 657 sayılı Kanun'un 4/A maddesi kapsamında 1 istatistikçi ve 7 veri hazırlama ve kontrol işletmeni olmak üzere 8 kadrolu personel alınacaktır. 2026 KPSS'den ilgili öğrenim düzeyine göre P3, P93 veya P94 puan türünden en az 70 puan şartı aranır. Veri hazırlama ve kontrol işletmeni için ilgili bölüm mezuniyeti veya kabul edilen bilgisayar/daktilo sertifikası seçenekleri bulunur. Başvurular 14-18 Aralık 2026 tarihleri arasında Kariyer Kapısı üzerinden yapılacaktır.",
            "source_url": "https://www.hsk.gov.tr/Eklentiler/271120261016duyuru-metnipdf.pdf",
            "pdf_url": "https://www.hsk.gov.tr/Eklentiler/271120261016duyuru-metnipdf.pdf",
            "deadline": "2026-12-18",
            "announcement_start_date": "2026-11-27",
            "application_start_date": "2026-12-14",
            "application_end_date": "2026-12-18",
            "city": "Ankara",
            "institution_type": "Bağımsız Kurul",
            "recruitment_type": "4/A Kadrolu Personel",
            "vacancy_count": 8,
            "application_method": "https://kariyerkapisi.gov.tr/isealim",
            "positions": [
                    "İstatistikçi — 1 kişi — Lisans — KPSS P3 en az 70",
                    "Veri Hazırlama ve Kontrol İşletmeni — 7 kişi — Lise / Ön lisans / Lisans — KPSS P94/P93/P3 en az 70"
            ],
            "eligibility_rules": {
                    "education_levels": [
                            "Ortaöğretim",
                            "Ön lisans",
                            "Lisans"
                    ],
                    "kpss_years": [
                            "2026"
                    ],
                    "kpss_score_types": [
                            "P3",
                            "P93",
                            "P94"
                    ],
                    "kpss_min_score": 70,
                    "age_max": 35,
                    "departments": [
                            "İstatistik",
                            "Bilgisayar bölümleri",
                            "Adalet bölümleri",
                            "Ticaret veya bilgisayar lise bölümleri"
                    ],
                    "special_conditions": [
                            "Son başvuru günü itibarıyla 36 yaşından gün almamış olmak; ilanda 1 Ocak 1991 ve sonrası doğumlular belirtilmiştir.",
                            "Veri Hazırlama ve Kontrol İşletmeni için ilgili mezuniyet veya MEB/kamu kurumu onaylı bilgisayar ya da daktilo sertifikası seçeneklerinden biri gerekir.",
                            "İstatistikçi kadrosu için ilgili lisans bölümünden mezuniyet gerekir.",
                            "Uygulamalı ve/veya sözlü sınav aşamaları vardır."
                    ]
            },
            "source_details": {
                    "verification_level": "official_pdf",
                    "verified_fields": [
                            "institution",
                            "vacancy_count",
                            "positions",
                            "education",
                            "kpss",
                            "age",
                            "certificates",
                            "application_dates",
                            "application_method",
                            "exam_process"
                    ],
                    "application_links": [
                            {
                                    "label": "Kariyer Kapısı Kamu İşe Alım",
                                    "url": "https://kariyerkapisi.gov.tr/isealim"
                            }
                    ],
                    "source_documents": [
                            {
                                    "label": "HSK 8 Kadrolu Personel Alımı Duyurusu",
                                    "url": "https://www.hsk.gov.tr/Eklentiler/271120261016duyuru-metnipdf.pdf"
                            }
                    ]
            },
            "seo_title": "HSK 8 Kadrolu Personel Alımı 2026: KPSS 70 ve Başvuru",
            "seo_description": "Hâkimler ve Savcılar Kurulu 1 istatistikçi ve 7 VHKİ alıyor. KPSS P3/P93/P94 70, başvuru 14-18 Aralık 2026.",
            "seo_keywords": "HSK personel alımı 2026, Hâkimler Savcılar Kurulu 8 personel, VHKİ, istatistikçi, KPSS 70",
            "ai_readable_content": "HSK 8 kadrolu personel alımı. 1 istatistikçi ve 7 veri hazırlama kontrol işletmeni. 2026 KPSS P3/P93/P94 en az 70. Başvuru 14-18 Aralık 2026.",
            "editorial_article": {
                    "intro": "Hâkimler ve Savcılar Kurulu, Genel Sekreterlik bünyesinde sekiz kadrolu personel istihdam etmek üzere yeni bir alım duyurusu yayımladı. İlan, bir istatistikçi ve yedi veri hazırlama ve kontrol işletmeni pozisyonundan oluşuyor. Kadrolar 657 sayılı Devlet Memurları Kanunu'nun 4/A maddesi kapsamında olup değerlendirme sürecinde KPSS puanı ve ilanda belirtilen sınav aşamaları dikkate alınacak.",
                    "sections": [
                            {
                                    "heading": "Kadro dağılımı ve görev unvanları",
                                    "paragraphs": [
                                            "Toplam sekiz kadronun biri istatistikçi, yedisi veri hazırlama ve kontrol işletmeni unvanındadır. İstatistikçi pozisyonu ilgili lisans programlarından mezun adaylara yöneliktir. VHKİ pozisyonunda ise bilgisayar, adalet, ticaret veya bilgisayar alanındaki lise/ön lisans/lisans mezuniyetleri ya da ilanda kabul edilen bilgisayar/daktilo sertifikası seçenekleri bulunmaktadır.",
                                            "VHKİ pozisyonuna başvuracak adayların mezuniyet şartını karşılamaması hâlinde MEB onaylı veya kamu kurumu ve kuruluşlarınca düzenlenmiş uygun kurs bitirme belgesine sahip olması gerekir. Sertifikanın başvuru sırasında sisteme yüklenmesi önemlidir."
                                    ]
                            },
                            {
                                    "heading": "KPSS puanı, yaş ve genel şartlar",
                                    "paragraphs": [
                                            "2026 KPSS B grubu puanı esas alınacaktır. Lisans mezunları için P3, ön lisans mezunları için P93 ve ortaöğretim mezunları için P94 puan türünden en az 70 puan istenir. İstatistikçi kadrosu için P3 puan türü ve ilgili lisans mezuniyeti şartı uygulanır.",
                                            "Adayların son başvuru günü olan 18 Aralık 2026 itibarıyla yaş koşulunu sağlaması gerekir. İlanda merkezî sınavın yapıldığı yılın 1 Ocak günü itibarıyla 36 yaşından gün almamış olma koşulu, 1 Ocak 1991 ve sonrası doğumlular olarak açıklanmıştır. 657 sayılı Kanun'un genel koşulları, güvenlik soruşturması ve diğer özel hükümler de geçerlidir."
                                    ]
                            },
                            {
                                    "heading": "Başvuru tarihleri ve yöntemi",
                                    "paragraphs": [
                                            "Başvurular 14 Aralık 2026 tarihinde başlayıp 18 Aralık 2026 tarihinde sona erecektir. Adaylar e-Devlet şifresiyle Kariyer Kapısı Kamu İşe Alım platformundan çevrim içi başvuru yapmalıdır. Kuruma şahsen, kargo veya posta yoluyla yapılan başvurular kabul edilmez.",
                                            "Mezuniyet ve KPSS bilgileri başvuru ekranına otomatik aktarılabilir. VHKİ adaylarının gerekli sertifika veya kurs belgelerini, ayrıca istenen SGK hizmet dökümü ve diğer belgeleri sisteme yüklemesi gerekir. Tamamlanmamış başvurular değerlendirmeye alınmaz."
                                    ]
                            },
                            {
                                    "heading": "Sınav ve değerlendirme süreci",
                                    "paragraphs": [
                                            "İstatistikçi kadrosu için KPSS sıralamasında kadro sayısının beş katı kadar aday sözlü sınava çağrılacaktır. VHKİ kadrosunda ise KPSS sıralamasının ardından uygulamalı klavye sınavı ve başarılı adaylar için sözlü sınav yapılır. Uygulamalı sınavda üç dakikada en az 90 kelimeyi hatasız yazma ölçütü bulunur.",
                                            "Sınav takviminde VHKİ uygulama sınavı 9 Ocak 2027, sözlü sınavlar ise 28 Ocak 2027 tarihinden itibaren planlanmıştır. Adayların başvuru ve sınav duyurularını HSK'nın resmî sitesi ile Kariyer Kapısı üzerinden takip etmesi gerekir."
                                    ]
                            }
                    ],
                    "disclaimer": "Bu içerik kurumun resmî duyurusu ve ilan belgesi esas alınarak hazırlanmıştır. Başvuru öncesinde ilanın güncel sürümünü ve özel şartları resmî kaynaktan kontrol edin."
            },
            "editorial_article_status": "ready"
    }
]


def seed_curated_listings() -> dict[str, int | bool]:
    """Insert the curated starter set once; never recreate it after an admin reset."""
    with connect() as db:
        marker = db.execute(
            "SELECT id FROM admin_content WHERE seed_key=? LIMIT 1",
            (SEED_KEY,)
        ).fetchone()
        if marker:
            return {"already_seeded": True, "inserted": 0}

        inserted = 0
        now = datetime.now(timezone.utc).isoformat()
        for item in LISTINGS:
            existing = db.execute(
                "SELECT id FROM listings WHERE source_url=? LIMIT 1",
                (item["source_url"],)
            ).fetchone()
            if existing:
                continue

            rules = item["eligibility_rules"]
            positions = item["positions"]
            details = item["source_details"]
            article = item["editorial_article"]
            if USE_POSTGRES:
                from psycopg.types.json import Jsonb
                rules_db = Jsonb(rules)
                positions_db = Jsonb(positions)
                details_db = Jsonb(details)
            else:
                rules_db = json.dumps(rules, ensure_ascii=False)
                positions_db = json.dumps(positions, ensure_ascii=False)
                details_db = json.dumps(details, ensure_ascii=False)

            article_text = json.dumps(article, ensure_ascii=False)
            article_words = len((article.get("intro", "") + " " + " ".join(
                paragraph for section in article.get("sections", [])
                for paragraph in section.get("paragraphs", [])
            )).split())

            cur = db.execute(
                """INSERT INTO listings
                (title,institution,description,source_url,last_checked_at,deadline,status,source_name,
                 eligibility_rules,city,institution_type,recruitment_type,vacancy_count,application_method,
                 pdf_url,announcement_start_date,application_start_date,application_end_date,positions,
                 ai_readable_content,seo_title,seo_description,seo_keywords,source_details,editorial_article,
                 editorial_article_status,editorial_article_word_count)
                VALUES(?,?,?,?,?,?,'approved',?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    item["title"], item["institution"], item["description"], item["source_url"], now,
                    item["deadline"], "KamuPusula editoryal araştırması", rules_db, item["city"],
                    item["institution_type"], item["recruitment_type"], item["vacancy_count"],
                    item["application_method"], item["pdf_url"], item["announcement_start_date"],
                    item["application_start_date"], item["application_end_date"], positions_db,
                    item["ai_readable_content"], item["seo_title"], item["seo_description"],
                    item["seo_keywords"], details_db, article_text, item["editorial_article_status"],
                    article_words
                )
            )
            listing_id = cur.lastrowid
            db.execute(
                """INSERT INTO listing_sources(listing_id,source_url,source_name,last_checked_at)
                VALUES(?,?,?,?)""",
                (listing_id, item["source_url"], "Resmî kurum duyurusu", now)
            )
            inserted += 1

        # Inactive marker is not exposed by the public /content endpoint.
        db.execute(
            """INSERT INTO admin_content(content_type,title,body,active,seed_key)
            VALUES(?,?,?,?,?)""",
            ("onboarding", "İçerik tohumu tamamlandı", "2026-12-10 doğrulanmış ilan başlangıç seti.", False, SEED_KEY)
        )
        return {"already_seeded": False, "inserted": inserted}
