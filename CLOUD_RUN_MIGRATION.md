# KamuPusula — Google Cloud Run geçişi

Bu dağıtım, web arayüzünü ve FastAPI API'sini tek Cloud Run hizmetinde çalıştırır. Supabase/PostgreSQL veritabanı taşınmaz; aynı veritabanı bağlantısı kullanılır. Render kaynakları, Cloud Run doğrulanana kadar geri dönüş noktası olarak açık tutulmalıdır.

## Taşınan bileşenler

- `web/` içindeki herkese açık site, aynı Cloud Run hizmetinden sunulur.
- `backend/app/` içindeki FastAPI API ve yönetim paneli aynı hizmette çalışır.
- Web arayüzü API'ye aynı kaynak üzerinden bağlanır.
- Veritabanı ve mevcut kayıtlar Supabase'de kalır.
- Cloud Run en az 0, en fazla 2 örnekle sınırlandırılır; otomatik ilan taraması ve harici yapay zekâ başlangıçta kapalıdır.

## Zorunlu Secret Manager sırları

Aşağıdaki sırları mevcut Render ortamındaki **aynı değerlerle** oluştur:

| Secret adı | Kaynak |
|---|---|
| `kamupusula-database-url` | Render `DATABASE_URL` (Supabase PostgreSQL bağlantı adresi) |
| `kamupusula-admin-password` | Render `KAMUPUSULA_ADMIN_PASSWORD` |
| `kamupusula-admin-token` | Render `KAMUPUSULA_ADMIN_TOKEN` |
| `kamupusula-session-secret` | Render `KAMUPUSULA_SESSION_SECRET` |
| `kariyer-ingest-token` | Render `KARIYER_INGEST_TOKEN` |
| `kariyer-kapisi-feed-url` *(isteğe bağlı)* | Render `KARIYER_KAPISI_FEED_URL` (yalnızca tanımlıysa) |

**Kritik:** `KAMUPUSULA_SESSION_SECRET` değerini değiştirme. Yönetim panelinde veritabanına şifreli kaydedilmiş sağlayıcı anahtarları bu değerden türetilen anahtarla korunuyor. Farklı bir değer kullanılırsa bu kayıtlı anahtarlar çözülemez.

`KAMU1_BOOTSTRAP_SCAN_ONCE` tek seferlik başlatma işaretidir; yeni ortama kopyalanmamalıdır. İstenirse tarama ayarı, geçiş sonrası ayrıca değerlendirilir.


İlk Docker imajı oluşturulurken SEO sayfaları, mevcut Render API'sinden alınan canlı ilanlarla bir kez üretilir. Bu nedenle ilk Cloud Run dağıtımı tamamlanana kadar eski Render API'sini açık tut. Uygulama Cloud Run'da açıldığında ana sayfa ve API aynı alan adından sunulur; oluşturulan canonical/sitemap adresleri dağıtım betiğinin ikinci aşamasında yeni Cloud Run adresine çevrilir.

## Dağıtım

1. Google Cloud projesinde faturalandırma hesabı etkin olmalı. Cloud Run ücretsiz kotası aşılırsa veya Cloud Build, Artifact Registry, günlükler ve ağ çıkışı kullanılırsa ücret oluşabilir.
2. Yukarıdaki Secret Manager kayıtlarını oluştur ve her birine mevcut Render değerini gir. Değerleri kaynak koduna veya sohbet mesajına yazma.
3. Proje kimliğiyle `GOOGLE_CLOUD_PROJECT` değişkenini ayarla ve proje kök dizininde `bash deploy-cloud-run.sh` çalıştır. Komut dağıtımdan önce açıkça `DEPLOY` onayı ister.
4. Dağıtım tamamlanınca Cloud Run URL'sinde `/health`, `/`, `/docs` ve `/admin` adreslerini doğrula.

## Trafiği taşıma ve geri dönüş

Cloud Run'da site, API, yönetim girişi, Supabase bağlantısı ve ilan detayları doğrulanmadan Render hizmetlerini silme veya askıya alma. Cloud Run URL'si kesinleşince SEO canonical/OG adreslerini ve varsa özel alan adı DNS kayıtlarını o adrese göre güncelle. Geçiş doğrulandıktan sonra Render servisleri ayrıca kapatılabilir.

## Ücretsiz kullanım ve maliyet kontrolü

Cloud Run istek bazlı ücretlendirme ve sıfıra ölçeklenme ile ücretsiz kotaya sığabilir; ücretsiz kullanım garantili değildir. Faturalandırma hesabı, bütçe uyarıları ve kullanım sınırları Google Cloud Console'da ayrıca kontrol edilmelidir. Dağıtım betiği maksimum örnek sayısını 2 ile sınırlar; bu bir harcama garantisi değildir.
