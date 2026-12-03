# İlan uygunluk değerlendirme motoru

`backend/app/eligibility.py` içindeki saf Python fonksiyonu, yalnızca ilanda açıkça tanımlanmış şartları değerlendirir. Henüz API uç noktasına veya Android ekranına bağlanmamıştır.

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

Doğum tarihi değerlendirme sırasında fonksiyona verilen profil verisidir; motor bunu veritabanına yazmaz. API entegrasyonu yapılmadan önce kimlik doğrulama, veri minimizasyonu, KVKK bilgilendirmesi ve güvenli veri aktarımı ayrıca tamamlanmalıdır.

Bu sonuç yalnızca ön değerlendirmedir. İlanın resmî metni ve kurumun değerlendirmesi esastır. Şartlar resmî ilandan güvenilir biçimde çıkarılmadıkça otomatik olarak doldurulmamalı ve ilan yönetici onayı olmadan yayımlanmamalıdır.
