# İlan uygunluk değerlendirme motoru

`backend/app/eligibility.py` içindeki saf Python fonksiyonu, yalnızca ilanda açıkça tanımlanmış şartları değerlendirir. Yönetici tarafından eklenen kurallar ilan kaydında saklanır; ilan onaylandıktan sonra `POST /listings/{listing_id}/eligibility` uç noktası ve Android ilan detay ekranı üzerinden ön değerlendirme yapılabilir.

## Desteklenen kural alanları

- `age_min`: İzin verilen en düşük yaş (dahil).
- `age_max`: İzin verilen en yüksek yaş (dahil).
- `age_as_of`: Yaşın hesaplanacağı ilan tarihi, `YYYY-MM-DD` biçiminde. Bu tarih yoksa motor bugünün tarihini kullanmaz; eksik veri döndürür.
- `education_levels`: Kabul edilen öğrenim düzeyleri listesi.
- `departments`: Kabul edilen bölüm adları listesi.
- `kpss_score_types`, `kpss_exam_years`, `kpss_min_score`: KPSS puan türü, sınav yılı ve asgari puan koşulları.

## Profil biçimi

- `birth_date`: `YYYY-MM-DD` biçiminde doğum tarihi.
- `education_level` ve `department`: öğrenim ve bölüm bilgisi.
- `kpss_scores`: puan türü, sınav yılı ve puanı içeren kayıtlar dizisi. Birden fazla sınav sonucu desteklenir.

## Sonuçlar

- `eligible`: Tanımlı bütün şartlar karşılandı.
- `ineligible`: En az bir tanımlı şart karşılanmadı.
- `insufficient_data`: Profil veya ilan şartı eksik; uygunluk iddiasında bulunulmaz.

Doğum tarihi ve diğer profil alanları Android uygulamasından değerlendirme isteğinin gövdesinde API'ye gönderilir; sunucu bu alanları veritabanına yazmaz. Ancak API henüz herkese açık bir sunucuya dağıtılmadı; kimlik doğrulama, HTTPS dağıtımı, KVKK bilgilendirmesi ve hesap/veri yönetimi üretim öncesinde tamamlanmalıdır. Mevcut uç nokta geliştirme aşamasındadır.

Bu sonuç yalnızca ön değerlendirmedir. İlanın resmî metni ve kurumun değerlendirmesi esastır. Şartlar resmî ilandan güvenilir biçimde çıkarılmadıkça otomatik olarak doldurulmamalı ve ilan yönetici onayı olmadan yayımlanmamalıdır.


## PDF tabanlı ilan ön değerlendirmesi

- ilan.gov.tr ilan detay sayfasında herkese açık PDF bağlantısı varsa PDF metni sunucu tarafında çıkarılır.
- İlk sürümde KPSS puan türü, metinde açıkça yazılmış asgari KPSS puanı ve eğitim düzeyi için temkinli metin kuralları uygulanır.
- PDF'de bulunmayan veya otomatik çıkarımı güvenilir olmayan şehir, bölüm, yaş, cinsiyet, belge ve özel şartlar tahmin edilmez.
- PDF bağlantısı ve çıkarılan kurallar yönetici inceleme kuyruğunda tutulur. Yönetici onayı olmadan ilan yayımlanmaz.
- Kullanıcı profili ilk kullanımda cihazda oluşturulur; uygunluk kontrolünde HTTPS üzerinden API'ye gönderilir ve API tarafından kalıcı olarak saklanmaz.
- Uygunluk etiketleri: eligible = tanımlı şartlara göre uygun, ineligible = en az bir tanımlı şart karşılanmıyor, insufficient_data = kontrol için bilgi/ilan şartı eksik.
