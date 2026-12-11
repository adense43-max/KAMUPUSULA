# Google Play mağaza metinleri

Bu klasörde Google Play Console'a kopyalanmaya hazır Türkçe mağaza metinleri bulunur.

- `tr-TR/title.txt`: Uygulama başlığı
- `tr-TR/short-description.txt`: Kısa açıklama (80 karakter sınırı içinde)
- `tr-TR/full-description.txt`: Tam açıklama

Bu dosyaların GitHub'a eklenmesi Google Play Console mağaza girişini kendiliğinden değiştirmez. Metinler Play Console'daki Mağaza girişi bölümüne aktarılmalıdır.

## İmzalı Android App Bundle

Yeni yükleme anahtarı Google Play Console tarafından onaylandıktan sonra GitHub Actions içindeki **Android signed release bundle** iş akışı kullanılabilir. İş akışı imzalı AAB üretip 14 gün süreyle artefakt olarak saklar.

GitHub repository secrets olarak şu değerler tanımlanmalıdır:

- `ANDROID_KEYSTORE_BASE64`: `upload-key.p12` dosyasının Base64 içeriği
- `ANDROID_KEYSTORE_PASSWORD`: `keystore-password.txt` içindeki parola
- `ANDROID_KEY_ALIAS`: `kamupusula-upload-2026`
- `ANDROID_KEY_PASSWORD`: aynı anahtar parolası

Özel anahtar dosyası depoya commit edilmemelidir. Yalnızca GitHub Actions secret olarak saklanmalıdır. Google Play Console yeni sertifikayı onaylamadan bu anahtarla yüklenen AAB kabul edilmez.
