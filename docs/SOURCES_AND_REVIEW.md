# Resmî kaynak toplama, tekilleştirme ve yönetici incelemesi

## Kaynaklar ve gerçek erişim durumu

- **ÖSYM:** Duyurular ve basın duyuruları herkese açık dizinlerden taranır.
  - https://www.osym.gov.tr/Duyurular/Index
  - https://www.osym.gov.tr/BasinDuyuru/Index
- **Resmî Gazete:** Güncel sayıdaki “Çeşitli İlanlar” bağlantıları herkese açık HTML sayfalarından taranır. Başlık/kurum ayrıştırması aday üretir; PDF ve tam ilan şartları yönetici tarafından doğrulanır.
  - https://www.resmigazete.gov.tr/
- **SBB Kamu İlan Portalı:** Kamu personeli alım ilanları için merkezi resmî portal. Yalnızca herkese açık HTML içindeki ilan bağlantıları taranır; dinamik içerik görünmezse sonuç bulunamayabilir.
  - https://kamuilan.sbb.gov.tr/
- **ilan.gov.tr (Basın İlan Kurumu):** Kamu-akademik personel alım kategorisi bulunan resmî ilan portalı. Yalnızca herkese açık HTML içindeki personel alımı bağlantıları taranır; dinamik içerik görünmezse sonuç bulunamayabilir.
  - https://www.ilan.gov.tr/
- **Kariyer Kapısı:** Herkese açık ilan sayfası kontrol edilir. Sayfa dinamik içerik sunduğundan, HTML içinde doğrudan görünen ve doğrulanabilen bağlantılar dışında ilan uydurulmaz.
  - https://kariyerkapisi.gov.tr/isealim
- **İŞKUR:** Resmî kamu işçi ilanları kaynağı olarak kaynak kataloğuna eklendi. İş arayan işlemleri/ilan ayrıntıları oturum veya e-Devlet gerektirebildiğinden giriş yapılmaz, oturum aşılmaz. İzinli herkese açık ilan akışı doğrulanana kadar otomatik ilan aktarımı garanti edilmez.
  - https://www.iskur.gov.tr/
- Bakanlık, belediye, üniversite, hastane ve kamu işletmelerinin kendi sayfaları için aynı güvenli adaptör mimarisi kullanılabilir; her yeni adresin resmî alan adı ve herkese açık veri yapısı doğrulanmadan tarama etkinleştirilmez.

Kaynakların mevcut durumu API'de `GET /sources` ve yönetici panelindeki “Resmî kaynakların durumu” bölümünden görüntülenir. Son kontrol zamanı, bulunan aday sayısı ve hata metni gösterilir. Tarama düğmesinden sonra bu bilgiler yenilenir.

- Sunucu çalışırken otomatik tarama için `KAMUPUSULA_AUTO_SCAN_ENABLED=true` ayarlanır.
- Varsayılan aralık 6 saattir; `KAMUPUSULA_SCAN_INTERVAL_SECONDS` ile değiştirilebilir (en az 1 saat).
- Otomatik tarama yeni kayıtları yalnızca `pending` kuyruğuna ekler; yayımlamaz.
- Bu ayar henüz bir sunucuya dağıtılmış değildir. Sunucu kurulup bu ortam değişkeni açılana kadar tarama yönetici panelindeki düğmeyle başlatılır.

## Tek ilan / çok kaynak mantığı

- Aynı ilan önce kaynak URL'siyle eşleştirilir.
- Farklı resmî sayfalarda yayımlanan aynı ilan, kurum adı ve normalize edilmiş başlık benzerliğiyle mevcut kayda bağlanır.
- Her alternatif resmî bağlantı `listing_sources` tablosunda korunur; yeni bir ilan kartı oluşturulmaz.
- Benzerlik eşiği temkinlidir; yanlış birleştirmeyi azaltmak için hem kurum hem başlık benzerliği gerekir.
- İptal, düzeltme veya farklı kadro gibi benzer ama ayrı duyurular yönetici incelemesinde ayrıştırılmalıdır. Otomatik eşleştirme kusursuz değildir.

## İnceleme akışı

1. Yönetici `POST /admin/ingest/all` ile desteklenen resmî kaynakları tarar.
2. Yeni adaylar `pending` durumunda kaydedilir.
3. Mevcut ilana ait yeni kaynak bağlantıları aynı kayda eklenir.
4. Yönetici `/admin` panelinden adayları inceler; gerekirse resmî kaynağı açıp ilanı doğrular.
5. Yalnızca onaylanan ilanlar `GET /listings` üzerinden kullanıcılara görünür.

## Erişim ilkeleri ve sınırlar

- Yalnızca HTTPS ve herkese açık sayfalar okunur.
- Giriş, CAPTCHA veya erişim kontrolü aşılmaz; e-Devlet hesabı kullanılmaz.
- İlan metni, son başvuru tarihi ve uygunluk şartları otomatik olarak kesinleştirilmez.
- Bir kaynağın geçici olarak okunamaması diğer kaynakların taramasını engellemez.

## Güvenlik notu

Yönetici uç noktaları geliştirme amaçlı `KAMUPUSULA_ADMIN_TOKEN` kullanır. İnternete açılmadan önce gerçek yönetici kimlik doğrulaması, rol kontrolü, hız sınırlaması ve HTTPS zorunludur.
