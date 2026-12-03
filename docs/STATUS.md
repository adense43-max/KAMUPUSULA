# Geliştirme durumu

## Doğrulananlar
- Backend testleri GitHub Actions üzerinde başarılı.
- Android debug APK derlemesi GitHub Actions üzerinde başarılı.
- Android istemcisi, yapılandırılmış API adresinden onaylanmış ilanları çekebilecek şekilde bağlandı.
- Debug APK, yeni CI çalıştırmalarında GitHub Actions artefaktı olarak 7 gün süreyle saklanacak.

## Henüz tamamlanmayanlar
- Herkese açık, kalıcı ve ücretsiz API sunucusu yapılandırılmadı.
- ÖSYM'nin herkese açık duyuru ve basın duyuru dizinlerinden aday ilanları toplayan yönetici uç noktası eklendi; personel alımı, sözleşmeli bilişim personeli ve uzman yardımcılığı başlıkları taranır. Kayıtlar mükerrer kontrolünden sonra yalnızca `pending` kuyruğuna alınır. Otomatik yayın yapılmaz.
- Kariyer Kapısı, İŞKUR, Resmî Gazete ve kurumların diğer ilan sayfaları için izinli/resmî veri erişimi doğrulaması ve adaptör geliştirmesi sürüyor; tam kaynak kapsamı henüz tamamlanmadı.
- Yönetici incelemesi için API ile birlikte `/admin` adresinde hafif bir web paneli eklendi; panel yönetici anahtarını tarayıcı depolamasına kaydetmez.
- Gerçek kullanıcı kimlik doğrulaması ve güvenli favori sahipliği tamamlanmadı. Uygunluk API'si şu an hesap kimliği gerektirmeyen geliştirme aşaması uç noktasıdır.
- KPSS, öğrenim, bölüm ve ilan bazlı yaş şartı değerlendirmesi API'ye bağlandı; ilan kuralları veritabanında tutuluyor ve Android ilan detayından ön değerlendirme isteği gönderilebiliyor. Profil verisi değerlendirme isteği sırasında kullanılıyor, veritabanına kaydedilmiyor.
- Bildirimler, Premium yetkilendirmesi, KVKK ve hesap silme akışı tamamlanmadı.
- Google Play imzalı release paketi ve mağaza gereklilikleri tamamlanmadı.

Bu sürüm geliştirme/test sürümüdür; üretim yayınına hazır değildir.
