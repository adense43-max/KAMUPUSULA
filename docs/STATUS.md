# Geliştirme durumu

## Güncel üretim yönü — 9 Aralık 2026

- Otomatik ilan toplama için tek kaynak Kariyer Kapısı Kamu İşe Alım olarak sabitlendi.
- Yeni adaptör, Kariyer Kapısı'nın kamuya açık ilan listesi, ilan detay ve alt pozisyon JSON servislerini kullanır.
- Yönetici panelinin veri çekme ekranı Kariyer Kapısı olarak güncellendi.
- Eski MemuRobotu/MemurAlım kayıtları silinmez; kaynak doğrulaması yapılana kadar bekleyen inceleme kuyruğuna taşınır.
- Kaynak erişimi veya yanıt biçimi doğrulanamazsa tarama boş başarı olarak gösterilmez.
- Web rehberlerinde 400 kelimenin altında kalan/tekrarlı içerikler noindex yapılır, site haritasından çıkarılır ve reklamları kapatılır.
- Kariyer Kapısı başvuru rehberi eklendi; web ve API dağıtımları ayrı ayrı doğrulanıyor.
- Otomatik tarama, Render servisinin ücretsiz planda uyuduğu zamanlarda gecikebilir.

Aşağıdaki eski kayıtlar önceki geliştirme aşamalarının tarihsel notlarıdır; güncel kaynak tercihini veya canlı üretim durumunu geçersiz kılmaz.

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


## Yeni kişiselleştirme ve takip API'leri
- Profil kaydetme/okuma: `PUT/GET /users/{user_id}/profile`
- Profil eşleşmeli ilan akışı: `GET /users/{user_id}/feed`
- Kayıtlı filtre aramaları: `POST/GET /users/{user_id}/saved-searches`
- Başvuru ve sonuç/sınav/mülakat tarihleri: `POST/GET /users/{user_id}/applications`
- Hatırlatıcılar: `POST/GET /users/{user_id}/reminders`
- Bir ilanın tüm doğrulanmış resmî kaynak bağlantıları: `GET /listings/{listing_id}/sources`
- İlan şeması; şehir, kurum türü, alım türü, kontenjan, başvuru yöntemi ve PDF URL alanlarını destekler.
- Bu API'ler backend tarafında eklendi ve otomatik test kapsamına alındı. Android ekranlarına entegrasyon, gerçek kimlik doğrulaması ve bildirim teslimatı henüz tamamlanmadı.


## 3 Aralık 2026 — yeni istemci geliştirmeleri
- Android uygulamasına cihaz üzerinde saklanan kişisel filtre alanları eklendi: şehir, kurum türü, öğrenim, bölüm ve KPSS puan türü. İlan metadata/şartları mevcutsa bilinen koşullara göre yerel kısa liste oluşturulur; eksik ilan metadata'sı kesin uygunluk gibi sunulmaz.
- Android istemcisinde ücretsiz kullanıcı için cihazda en fazla iki favori, başvurdum işareti ve ilana özel not eklendi.
- İlan detayından cihaz içi tarih/saat hatırlatıcısı kurulabilir. Android 13 ve üzeri bildirim izni gereklidir; cihaz üreticisinin pil optimizasyonu teslim zamanını etkileyebilir.
- Uygulama içinde karanlık/açık tema, ilan arama, resmî ilana/PDF'ye gitme, paylaşım ve sahte başvuru/ödeme uyarısı mevcut.
- Yerel filtreler, favoriler, başvuru işaretleri ve notlar için cihazdan silme kontrolü eklendi.
- API ilan listeleme uç noktası şehir, kurum türü ve alım türü filtrelerini destekleyecek şekilde genişletildi; test eklendi.
- Kullanıcı verisi taşıyan geliştirme API rotaları, kimlik doğrulaması kurulana kadar varsayılan olarak kapalı. Testlerde yalnızca test ortamında açılır.
- Gizlilik politikası taslağı docs/PRIVACY_POLICY_DRAFT.md dosyasına eklendi; gerçek veri sorumlusu/iletişim/sunucu bilgileri ve hukuki inceleme tamamlanmadan yayımlanamaz.

## Hâlâ üretim yayınına engel olan kritik işler
- Kalıcı HTTPS API adresi ve veritabanı barındırma seçimi yapılmadı; Android KAMUPUSULA_API_BASE_URL henüz boş.
- Gerçek kimlik doğrulaması, kullanıcı hesabı, bulut senkronizasyonu ve güvenli hesap silme akışı yok. Yerel veriler cihazda tutulur.
- Uzaktan yeni ilan takibi ve kişisel filtre bildirimleri kurulmadı. Cihaz içi hatırlatıcı yalnızca kullanıcının elle kurduğu tekil alarmı bildirir.
- Otomatik kaynak tarama kodu var ancak sunucuya dağıtılmadı; İŞKUR için doğrulanmış ilan adaptörü bulunmuyor, Kariyer Kapısı ve Resmî Gazete taraması sınırlı.
- İlanların kontenjan, başvuru tarihleri, başvuru yöntemi, PDF ve uygunluk kuralları her kaynakta otomatik ve güvenilir biçimde çıkarılmıyor; yönetici doğrulaması gereklidir.
- Favori/başvuru notları şu an cihaz bazlıdır; Premium yetkisi ve ödeme entegrasyonu yoktur.
- Google Play imzalı AAB, mağaza görselleri/açıklaması, içerik derecelendirmesi, Veri Güvenliği beyanı ve politika URL'si tamamlanmadı.


## Tasarım uygulaması — 3 Aralık 2026
- Kullanıcının gönderdiği Kamu İlan Uygulaması Tasarımı ZIP'i incelendi. Referans ekranlar: Main.dc.html (ilan listesi), Detay.dc.html (ilan detayı), Kayitli.dc.html (kayıtlı ilanlar). Görsel sistem: 390×844 mobil artboard, Inter, #2456E5 mavi, #1B2333 koyu metin, #F4F6FB arka plan, yuvarlatılmış beyaz kartlar.
- Android Compose ana ekranı bu görsel dile yaklaştırıldı: kişisel karşılama, arama alanı, filtre etiketleri, son başvuru renkli rozetleri, kurum/pozisyon/kontenjan kartları.
- Alt gezinme eklendi: İlanlar, Kayıtlı, Profil. Kayıtlı sekmesi cihazdaki favori kayıtlarını listeler.
- Profil sekmesi şehir, kurum türü, eğitim, bölüm ve KPSS puan türü tercihlerini düzenler ve cihaza kaydeder.
- İlan detayındaki tarih rozeti ve yapılandırılmış bilgi kartı tasarım referansına yaklaştırıldı; resmî ilan/PDF, alarm, kaydet, başvuru/not, paylaşım ve uygunluk kontrolleri korunmuştur.
- ZIP'teki örnek ilanlar yalnızca tasarım verisidir; gerçek ilan kaynağı olarak kullanılmaz.
- Android Actions derlemesi son tasarım commit'i için çalıştırılıyor; başarılı sonuç alınmadan bu görünümün derlendiği doğrulanmış sayılmaz.
