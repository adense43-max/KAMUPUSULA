# ilan.gov.tr Personel Alımı kaynağı ve yönetici incelemesi

## Tek kaynak

KamuPusula otomatik ilan toplama işlemi yalnızca Basın İlan Kurumu'nun ilan.gov.tr sitesindeki **Personel Alımı** kategorisini kullanır:

- https://www.ilan.gov.tr/ilan/tum-ilanlar/personel-alimi?currentPage=1&order=desc&field=publish_time&ats=5

Sıralama yayın tarihine göre azalan düzendedir; en yeni ilanlar önce taranır. İlan listesi HTML içinden değil, ilan.gov.tr'nin `Ad/AdsByFilter` JSON servisinden alınır. Personel alımı için `txv: [73]` filtresi ve `publish_time desc` sıralaması kullanılır. 50 kayıtlık sayfalar, kaynak toplamı kadar sayfa sayfa çekilir (en fazla 500 kayıt). İcra, ihale, tebligat, ÖSYM, Resmî Gazete, SBB, Kariyer Kapısı ve İŞKUR otomatik toplama kapsamından çıkarılmıştır.

## Otomatik toplama ve inceleme

1. Zamanlanmış tarama varsayılan olarak 6 saatte bir çalışacak şekilde yapılandırılmıştır.
2. API'nin `result.ads` kayıtları okunur; ilan numarası, başlık, kurum, şehir, yayın tarihi ve mevcut filtre bilgileri alınır.
3. Yalnızca ilan.gov.tr alan adındaki Personel Alımı detay bağlantıları kabul edilir.
4. Bulunan ilanlar pending durumunda yönetici inceleme kuyruğuna eklenir.
5. Yönetici ilan sahibini, pozisyonu, kontenjanı, şehirleri, başvuru tarihlerini, KPSS/özel şartları ve resmî PDF'yi kontrol eder.
6. Yalnızca yönetici onayından sonra ilan mobil uygulamada yayımlanır.

## Sınırlar ve doğruluk

- Yalnızca HTTPS üzerinden herkese açık ilan.gov.tr JSON servisi kullanılır; kimlik doğrulama, CAPTCHA veya erişim kontrolleri aşılmaz.
- API erişilemezse veya beklenmeyen yanıt döndürürse tarama hata verir; boş sonuç başarılı tarama olarak gösterilmez.
- API toplam kayıt sayısı ile toplanan kayıt sayısı yönetici panelinde ayrı gösterilir. Yeni kayıtlar veritabanına eski-yeni sırasıyla eklenir; mobil akışta en yeni ilanlar önce görünür.
- API kart verileri tek başına ilanın tüm şartlarını doğrulamaz. PDF ve ayrıntılı şartlar yönetici tarafından resmî sayfadan kontrol edilmelidir.
- Otomatik metin çıkarımı yönetici onayı yerine geçmez. Eksik veya belirsiz alanlar tahmin edilmez.
- Render ücretsiz hizmetinde servis uykuya geçerse zamanlanmış tarama servis yeniden uyanana kadar gecikebilir; 6 saatlik ayar kesintisiz çalışma garantisi değildir.

Kaynak durumu GET /sources ve yönetici panelindeki kaynak durumu alanında gösterilir. Elle tarama yönetici panelindeki **ilan.gov.tr ilanlarını tara** düğmesiyle başlatılır.
