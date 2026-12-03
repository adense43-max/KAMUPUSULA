# KamuPusula Gizlilik Politikası — Taslak

> Bu metin geliştirme taslağıdır; Google Play'e gönderilmeden önce gerçek işletmeci bilgileri, iletişim adresi, sunucu altyapısı, veri saklama süreleri ve kullanılan SDK'lar kesinleştirilerek hukuki incelemeden geçirilmelidir. Bu taslak tek başına KVKK uyum beyanı değildir.

## 1. Uygulama ve işletmeci

- Uygulama adı: KamuPusula
- İşletmeci / veri sorumlusu: [Yayımdan önce gerçek kişi veya şirket unvanı eklenecek]
- İletişim: [Yayımdan önce çalışan iletişim e-posta adresi eklenecek]
- Gizlilik politikası URL'si: [Google Play'e gönderilmeden önce herkese açık HTTPS adresi eklenecek]

## 2. Uygulamanın amacı

KamuPusula, kamu personeli alım ilanlarını resmî kaynak bağlantılarıyla listelemek, ilan koşullarını kullanıcı tarafından girilen bilgilerle ön değerlendirmek ve başvuru takibini kolaylaştırmak amacıyla geliştirilir. Uygulamadaki uygunluk değerlendirmesi bilgilendirme amaçlıdır; kurumun resmî değerlendirmesinin yerine geçmez.

## 3. Cihazda tutulan bilgiler

Mevcut Android geliştirme sürümü, kullanıcının girdiği kişisel filtreleri, favori ilan kimliklerini, başvuru işaretlerini ve kişisel ilan notlarını Android uygulamasının yerel SharedPreferences alanında saklar. Bu veriler mevcut prototipte bir kullanıcı hesabına senkronize edilmez. Uygulamadaki **Verilerimi sil** işlemi bu yerel kayıtları cihazdan temizler.

## 4. Uygunluk değerlendirmesi

İlan bazlı uygunluk kontrolü sırasında kullanıcı doğum tarihi, öğrenim düzeyi, bölüm ve KPSS bilgilerini girerse bunlar değerlendirme isteğinin parçası olarak API'ye gönderilebilir. Mevcut API uygulaması bu profil alanlarını değerlendirme için kullanır ve veritabanına yazmaz. Bu özellik, gerçek sunucu devreye alınmadan ve aktarım güvenliği, erişim kontrolleri, saklama politikası ve aydınlatma metni tamamlanmadan üretim ortamında açılmamalıdır.

## 5. Hesap, bildirim ve analiz

Mevcut prototipte kullanıcı hesabı, reklam SDK'sı, üçüncü taraf analiz SDK'sı veya uzaktan push bildirim sağlayıcısı etkin değildir. Cihaz içi hatırlatıcılar Android bildirim altyapısını kullanır. Gelecekte hesap, uzaktan bildirim, analitik veya ödeme altyapısı eklenirse bu politika ve Google Play Veri Güvenliği beyanları kullanılan gerçek servis ve veri akışlarına göre güncellenecektir.

## 6. Resmî kaynaklar ve üçüncü taraf bağlantıları

İlanlar kamu kurumlarının herkese açık sayfalarından derlenebilir. İlan bağlantılarına tıklandığında kullanıcı ilgili kurumun veya üçüncü tarafın internet sitesine yönlendirilir. Bu sitelerin gizlilik uygulamalarından kendi işletmecileri sorumludur. Başvuru yalnızca ilgili kurumun resmî kanalı üzerinden yapılmalıdır; para talep eden veya resmî olmayan başvuru bağlantılarına itibar edilmemelidir.

## 7. Veri güvenliği ve saklama

Üretim sürümü yayımlanmadan önce sunucu erişim kontrolleri, kullanıcı kimlik doğrulaması, yönetici yetkilendirmesi, HTTPS, yedekleme, saklama ve silme süreleri, ihlal yönetimi ve tedarikçi değerlendirmeleri tamamlanmalıdır. Geliştirme API'sindeki kullanıcı kimliği yol parametresine dayalı uç noktalar doğrulanmış kimlik doğrulaması kurulana kadar varsayılan olarak kapalı tutulur.

## 8. Kullanıcı hakları ve başvuru

Kullanıcılar yerel cihaz kayıtlarını uygulamadaki **Verilerimi sil** kontrolüyle silebilir. Hesap ve sunucu tarafında kişisel veri işleme etkinleştirilmeden önce KVKK kapsamındaki başvuru kanalı, veri sorumlusu bilgileri ve silme/erişim süreçleri bu bölümde açıklanacaktır.

## 9. Değişiklikler

Politika, uygulamanın veri işleme faaliyetleri değiştiğinde güncellenir. Yayımlanan sürümde yürürlük tarihi ve son güncelleme tarihi açıkça gösterilir.

---

**Yayımdan önce tamamlanması gerekenler:** veri sorumlusu kimliği, iletişim e-postası, kamuya açık politika URL'si, gerçek sunucu/veri akış haritası, saklama süreleri, KVKK aydınlatma metni, hesap silme yöntemi ve Google Play Veri Güvenliği formu.
