# KamuPusula

KamuPusula, Türkiye'deki kamu personeli ilanlarını tek yerde keşfetmek için geliştirilen Android uygulaması ve API projesidir.

## İlk sürüm kapsamı
- Kotlin + Jetpack Compose Android istemcisi
- Python + FastAPI servis katmanı
- SQLite ile yerel geliştirme veritabanı
- İlanların yönetici onayı olmadan yayımlanmaması
- Ücretsiz hesaplarda en fazla 2 favori
- Resmî kaynak bağlantısı ve son kontrol zamanı
- ÖSYM aday ilan toplama ve `/admin` üzerinden manuel onay kuyruğu

## Geliştirme
Backend: `cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt && uvicorn app.main:app --reload`

Test: `cd backend && pytest`

> Bu depo başlangıç geliştirme sürümüdür. Üretime alınmadan önce kimlik doğrulama, yönetici yetkilendirmesi, HTTPS, KVKK metinleri, hesap/veri silme akışı ve gerçek cihaz testleri tamamlanmalıdır. Demo başlıkları ve yerel geliştirme kimlik başlıkları üretimde kullanılmaz.
