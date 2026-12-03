# Resmî kaynak toplama ve yönetici incelemesi

## İlk etkin kaynak: ÖSYM duyuruları

- Kaynaklar:
- https://www.osym.gov.tr/Duyurular/Index
- https://www.osym.gov.tr/BasinDuyuru/Index
- Yalnızca herkese açık duyuru dizini okunur.
- Toplayıcı, personel alımı, sözleşmeli bilişim personeli giriş sınavı ve uzman yardımcılığı gibi ifadeleri içeren bağlantıları aday kayıt olarak ayıklar.
- Dış alan adlarına, HTTP bağlantılarına veya başka sitelere yönlenen bağlantılar kabul edilmez.
- Kaynağa giriş yapılmaz; CAPTCHA, erişim kontrolü veya oturum mekanizması aşılmaz.
- İlan metni, başvuru tarihi ve uygunluk şartları otomatik olarak kesinleştirilmez.

## İnceleme akışı

1. Yönetici `POST /admin/ingest/osym` çağrısıyla taramayı başlatır.
2. Yeni bulunan kayıtlar `pending` durumunda veritabanına eklenir.
3. Aynı kaynak URL'si daha önce kaydedilmişse atlanır.
4. Yönetici `/admin` panelinden resmî kaynak bağlantısı, başlık, kurum, özet ve son başvuru tarihini girerek manuel aday ekleyebilir; bu kayıt da onay kuyruğuna düşer.
5. Yönetici `GET /admin/listings/pending` ile kuyruğu inceler.
6. Her kayıt için `POST /admin/listings/{id}/decision?decision=approved` veya `rejected` kullanılır.
7. Yalnızca onaylanan ilanlar `GET /listings` üzerinden kullanıcılara görünür.

Böylece hiçbir kaynak kaydı yönetici kararı olmadan yayımlanmaz.

## Şu an kapsam dışında

Kariyer Kapısı, İŞKUR, Resmî Gazete ve kurumların kendi ilan sayfaları için doğrulanmış, izinli ve istikrarlı herkese açık bir besleme/API henüz tanımlanmadı. Giriş gerektiren veya kullanım koşulları net olmayan sayfalar kazınmaz. Bu kaynaklar için resmî API/RSS veya izinli herkese açık sayfa yapısı doğrulandıkça ayrı adaptör eklenmelidir.

## Güvenlik notu

Yönetici uç noktaları mevcut geliştirme amaçlı `KAMUPUSULA_ADMIN_TOKEN` başlığını kullanır. İnceleme arayüzü API sunucusunda `/admin` adresinden açılır; anahtar yalnızca açık sayfa oturumunda kullanılır ve tarayıcı depolamasına yazılmaz. Bu API internete açılmadan önce gerçek yönetici kimlik doğrulaması, rol kontrolü, hız sınırlaması ve HTTPS zorunludur. Mevcut yöntem üretim güvenliği olarak kabul edilmemelidir.