# Ürün kuralları

- Kapsam: Türkiye'deki tüm kamu kurumlarının personel ilanları.
- İlan toplama otomatik olabilir; yayımlama mutlaka yönetici onayı gerektirir.
- Her ilanda resmî kaynak bağlantısı ve son kontrol zamanı gösterilir.
- Yaş şartı, ilanın kendi hesaplama tarihi ve ifadesine göre değerlendirilir.
- Kullanıcı profili birden fazla KPSS puan türü/yılı, öğrenim düzeyi ve bölüm bilgisini destekleyecek şekilde genişletilecektir.
- Ücretsiz hesap en fazla 2 favori tutar. Premium sınırsız favori sağlar. Premium sona erdiğinde mevcut favoriler korunur; 2'nin altına inene kadar yeni favori eklenemez.
- İlk sürümde reklam, abonelik ve ücretli AI/API bağımlılığı yoktur.
- İlk sürümde bildirimler cihaz içi planlanır; bulut bildirimi sonraki aşamadır.


## Günlük kullanım ve kişiselleştirme
- Kullanıcı şehir, öğrenim düzeyi, bölüm ve KPSS puan türünü profilinde bir kez tanımlar.
- Kişisel akış, yalnızca ilan metaverisi/ilan şartlarıyla çelişmeyen ilanları öne çıkarır. İlanda şehir veya şart bilgisi eksikse kesin uygunluk iddiası kurulmaz.
- Kullanıcı "İstanbul + belediye + lise" gibi filtre kombinasyonlarını kayıtlı arama olarak saklayabilir.
- Yeni ilan bildirimleri kayıtlı arama eşleşmelerine dayanır; bildirim izni ve gerçek zamanlı teslimat ayrıca uygulanır.
- Son başvuru tarihi tüm kullanıcılara görünür; geri sayım takvim tarihinden hesaplanır. Süresi geçmiş veya saat bilgisi belirsiz ilanlarda yanlış geri sayım gösterilmez.
- İlan detayında alım türü, kadro sayısı, başvuru yöntemi, PDF ve resmî kaynak bağlantıları ayrı alanlarda gösterilir. Bilgisi doğrulanmayan alanlar boş bırakılır.
- Resmî olmayan ödeme/başvuru talebi şüphesinde güvenlik uyarısı gösterilir. Başvuru yalnızca ilanın resmî kurum sayfasından yapılmalıdır.
- Kullanıcı başvuru durumunu, notunu, sınav/mülakat/sonuç tarihlerini takip edebilir ve bunlar için hatırlatıcı oluşturabilir.
- WhatsApp paylaşımı Android paylaşım menüsü üzerinden yapılır; uygulama WhatsApp kurulu olmasını şart koşmaz.
- Karanlık mod, hızlı açılış ve reklamsız ilk sürüm hedeflenir.

## Geliştirme güvenlik sınırı
- Profil, kayıtlı arama, başvuru ve hatırlatıcı API'leri ilk geliştirme sürümünde kullanıcı kimliği parametresiyle çalışır. Bu kimlik henüz doğrulanmadığından uç noktalar herkese açık üretim sunucusuna açılmamalıdır.
- Bildirim izni, Android yerel zamanlayıcıları ve kullanıcıya özel kimlik doğrulaması tamamlanmadan "yeni ilan bildirimi" özelliği canlı kabul edilmez.
