# Kariyer Kapısı kaynağı ve yönetici incelemesi

## Tek otomatik kaynak

KamuPusula'nın otomatik ilan toplama sistemi yalnızca Kariyer Kapısı Kamu İşe Alım platformunu kullanır: https://kariyerkapisi.gov.tr/isealim. MemuRobotu, ilan.gov.tr, ÖSYM ve diğer üçüncü taraf ilan siteleri otomatik toplama kaynağı değildir.

Kariyer Kapısı'nın herkese açık web arayüzünün kullandığı JSON servisleri:
- POST https://api.kariyerkapisi.gov.tr/api/ilan/GetIseAlimPage — aktif ilan listesi.
- POST https://api.kariyerkapisi.gov.tr/api/ilan/GetIlanPreviewPublic — ilan metni.
- POST https://api.kariyerkapisi.gov.tr/api/altilan/GetAltIlanInfoByIlanIdPublic — pozisyon/kadro ayrıntıları.

Bu servisler yalnızca herkese açık ilan bilgileri için kullanılır. e-Devlet girişi, aday oturumu, kişisel başvuru verisi veya erişim kontrolünü aşma işlemi yapılmaz.

## Tarama ve veri işleme

1. Aktif ilan listesi alınır; API yanıtının biçimi ve kayıt sayısı doğrulanır.
2. Her ilan için kamuya açık detay ve alt pozisyon servisleri çağrılır.
3. Kurum, birim, başlık, başvuru başlangıç/bitiş tarihleri, pozisyon, kontenjan, şehir, KPSS puan türü ve ilan metni mevcutsa ayrıştırılır.
4. İlanın kalıcı resmî detay adresi https://kariyerkapisi.gov.tr/IlanDetay?i={guid} olarak kaydedilir.
5. PDF bağlantıları yalnızca ilan metninde gerçekten bulunan HTTPS bağlantılarından çıkarılır; olmayan belge veya şart uydurulmaz.
6. Aynı ilan, resmî kaynak URL'si ve başlık/kurum benzerliğiyle mükerrer kontrolden geçirilir.
7. Yeni veya değişmiş kayıtlar yönetici inceleme kuyruğuna alınır. Otomatik yayın yapılmaz.
8. Kaynak erişilemiyor, yanıt biçimi değişmiş veya detay servisleri başarısızsa tarama error/partial gösterir; doğrulanmamış boş yanıt başarılı sıfır ilan olarak sunulmaz.

## Doğruluk ve güvenlik

- Kaynak alan adı ve HTTPS kontrol edilir.
- Başvuru tarihleri, yayın tarihiyle karıştırılmaz.
- Eksik şehir, kontenjan, eğitim veya puan koşulu tahmin edilmez.
- Otomatik ayrıştırma resmî uygunluk kararı değildir; aday tüm şartları tam duyurudan kontrol etmelidir.
- Yönetici onayı olmadan yeni kayıtlar halka açık ilan listesine çıkmaz.
- Eski MemuRobotu/MemurAlım kaynaklı kayıtlar silinmez; denetim için korunur ve yeniden doğrulanana kadar yayın kuyruğuna geri alınır.
- Render ücretsiz web hizmeti uykuya geçerse zamanlanmış tarama hizmet yeniden uyanana kadar gecikebilir. Saatlik zamanlama kesintisiz çalışma garantisi değildir.

Kaynak durumu GET /sources üzerinden, tarama geçmişi ve sonuçları yönetici panelinden görüntülenir.
