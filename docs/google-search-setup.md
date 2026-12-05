# KamuPusula – Google Search kurulumu

## Otomatik iş ilanı bildirimi

GitHub Actions içindeki **Google Job Posting Indexing API** iş akışı her gün çalışır ve ayrıca elle başlatılabilir. Yalnızca sayfada geçerli `JobPosting` JSON-LD bulunan ilan detaylarını bildirir; içerik özeti değiştiğinde `URL_UPDATED`, sayfa kaldırıldığında veya JobPosting işaretlemesi kalktığında `URL_DELETED` gönderir. Tek çalışmada 180 bildirim sınırı uygulanır.

Etkinleştirmek için:

1. Google Cloud Console'da bir proje açıp **Indexing API** hizmetini etkinleştirin.
2. Bir servis hesabı oluşturup JSON anahtarını indirin.
3. KamuPusula'nın Search Console URL-prefix mülküne (`https://kamupusula.onrender.com/`) bu servis hesabının e-posta adresini **Owner** olarak ekleyin.
4. GitHub deposunda Settings → Secrets and variables → Actions → New repository secret yolundan `GOOGLE_INDEXING_SERVICE_ACCOUNT_JSON` adını kullanarak JSON dosyasının tüm içeriğini secret olarak ekleyin. Anahtarı sohbete, kaynak koda veya Render loglarına koymayın.
5. GitHub → Actions → Google Job Posting Indexing API → Run workflow ile ilk çalıştırmayı başlatın.

Bu API yalnızca Google'ın desteklediği `JobPosting` ve canlı yayın video sayfaları içindir; genel sayfaları indeksletmek için kullanılamaz. Bildirim Google'ın tarama planlamasını sağlar, indekslenme garantisi vermez. Günlük kota ve spam denetimleri geçerlidir.

## Search Console

1. Search Console'da **URL prefix** mülkü olarak `https://kamupusula.onrender.com/` ekleyin.
2. HTML tag doğrulamasında mevcut meta kodunu kullanın. Kaynak koddaki doğrulama kodu korunmuştur; değiştirmeyin.
3. Doğrulama tamamlanınca Sitemaps bölümünden `https://kamupusula.onrender.com/sitemap.xml` gönderin.
4. URL Inspection ile ana sayfayı ve birkaç canlı ilan detayını kontrol edin. Page indexing, HTTPS, Manual actions ve Core Web Vitals raporlarını izleyin.
5. AI performance raporları mülk için kullanılabilir olduğunda tıklama, gösterim, CTR ve sorgu gruplarını takip edin.

Search Console hesap erişimi ve mülk sahipliği site kodundan bağımsızdır; site yöneticisinin hesabında doğrulama ve sitemap gönderimi tamamlanmalıdır.

## Güncelleme tarihleri

Site haritasındaki `lastmod` yalnızca API'nin sağladığı ilan `created_at` tarihi mevcut olduğunda yazılır. Son kontrol zamanı, içerik değişikliği olmadığı halde `lastmod` olarak kullanılmaz.
