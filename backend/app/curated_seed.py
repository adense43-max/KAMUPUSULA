"""One-time, source-verified starter listings for the December 2026 reset.

This seed is deliberately idempotent. A marker in admin_content prevents a later
restart from resurrecting records if an administrator intentionally deletes them.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from .db import connect, USE_POSTGRES

SEED_KEY = "curated-listings-2026-12-10-v1"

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
