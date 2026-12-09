# KamuPusula

KamuPusula, Türkiye'deki kamu personel alımlarını keşfetmeye ve adayların ilan şartlarını anlamasına yardımcı olan Android uygulaması, web sitesi ve API projesidir.

## Üretim mimarisi
- Web: Render üzerinde sunulan, statik HTML üreten SEO odaklı yayın sitesi.
- API: Python + FastAPI.
- Veritabanı: Render/Supabase PostgreSQL; yerel geliştirmede SQLite.
- Ana resmî ilan kaynağı: https://kariyerkapisi.gov.tr/isealim\n- İkincil keşif ve içerik zenginleştirme kaynağı: https://www.kamu1.net/kategori/kamu-alimlari (yönetici tarafından başlatılır; otomatik yayın yapmaz).\n- Kamu1 detay sayfalarındaki yapılandırılmış bilgilerden özgün, kısa ilan özeti üretilir; bağlantılı, metin tabanlı PDF'ler sınırlandırılmış şekilde okunur. Taranmış PDF'ler OCR gerektirir ve OCR yapılmış gibi gösterilmez.
- İlanlar otomatik olarak yönetici inceleme kuyruğuna alınır; yönetici onayı olmadan yayımlanmaz.
- İlan detayları, pozisyonlar, kontenjanlar, başvuru tarihleri ve resmî bağlantılar herkese açık Kariyer Kapısı servislerinden okunur.
- e-Devlet girişi, aday hesabı, özel başvuru verisi veya kimlik bilgileri toplanmaz.

## AdSense ve yayın kalitesi
- Otomatik ilan verisi ile editoryal rehberler birbirinden ayrılır.
- Yeterli özgün içeriğe sahip olmayan veya birbirini tekrar eden rehberler noindex,follow olur ve site haritasına eklenmez.
- İnce rehberlerde, ilan detaylarında, yasal sayfalarda ve yardımcı araçlarda reklam gösterimi kapalıdır.
- Kaynak, düzeltme ve iletişim ilkeleri yayımlanır.
- AdSense onayı garanti değildir; başvuru öncesi Google'ın gerçek ret gerekçesi ve Search Console durumu ayrıca kontrol edilmelidir.

## Geliştirme

Backend:
~~~bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
~~~

Backend testleri:
~~~bash
cd backend
pytest -q
~~~

Web derlemesi:
~~~bash
python web/build.py
~~~

## Önemli sınırlar
KamuPusula resmî kurum değildir; başvuru veya atama garantisi vermez. Başvuru işlemleri yalnızca Kariyer Kapısı/e-Devlet veya ilgili kurumun resmî başvuru kanalında tamamlanır. İlan şartları ve tarihler için her zaman resmî duyurunun güncel sürümü esas alınır.
