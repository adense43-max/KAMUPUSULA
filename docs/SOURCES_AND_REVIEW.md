# ilan.gov.tr Personel Alımı kaynağı ve yönetici incelemesi

## Tek kaynak

KamuPusula otomatik ilan toplama işlemi yalnızca Basın İlan Kurumu'nun ilan.gov.tr sitesindeki **Personel Alımı** kategorisini kullanır:

- https://www.ilan.gov.tr/ilan/tum-ilanlar/personel-alimi?currentPage=1&order=desc&field=publish_time&ats=5

Sıralama yayın tarihine göre azalan düzendedir; en yeni ilanlar önce taranır. Sayfa 1 düzenli aralıklarla yeniden kontrol edilir. İcra, ihale, tebligat, ÖSYM, Resmî Gazete, SBB, Kariyer Kapısı ve İŞKUR otomatik toplama kapsamından çıkarılmıştır.

## Otomatik toplama ve inceleme

1. Zamanlanmış tarama varsayılan olarak 6 saatte bir çalışacak şekilde yapılandırılmıştır.
2. Yalnızca ilan.gov.tr alan adındaki Personel Alımı detay bağlantıları kabul edilir.
3. İlan detay sayfasından okunabilen başlık ve metin önizlemesi alınır. İlan sahibi kurum güvenilir biçimde tespit edilemiyorsa alan açıkça **İlan sahibi kurum incelemede doğrulanacak** olarak işaretlenir; tahmin yürütülmez.
4. Bulunan ilanlar pending durumunda yönetici inceleme kuyruğuna eklenir.
5. Yönetici ilan sahibini, pozisyonu, kontenjanı, şehirleri, başvuru tarihlerini, KPSS/özel şartları ve resmî PDF'yi kontrol eder.
6. Yalnızca yönetici onayından sonra ilan mobil uygulamada yayımlanır.

## Sınırlar ve doğruluk

- Sadece HTTPS üzerinden herkese açık ilan.gov.tr HTML sayfaları okunur.
- Giriş, CAPTCHA veya başka erişim kontrolleri aşılmaz.
- Site ilan listesini JavaScript/iframe ile sunarsa HTML taraması ilan bağlantılarını göremeyebilir. Bu durumda kaynak durumu partial olur; sıfır ilan bulunduğu, sitede ilan olmadığı şeklinde yorumlanmaz.
- Otomatik metin çıkarımı yönetici onayı yerine geçmez. Eksik veya belirsiz alanlar tahmin edilmez.
- Render ücretsiz hizmetinde servis uykuya geçerse zamanlanmış tarama servis yeniden uyanana kadar gecikebilir; 6 saatlik ayar kesintisiz çalışma garantisi değildir.

Kaynak durumu GET /sources ve yönetici panelindeki kaynak durumu alanında gösterilir. Elle tarama yönetici panelindeki **ilan.gov.tr ilanlarını tara** düğmesiyle başlatılır.
