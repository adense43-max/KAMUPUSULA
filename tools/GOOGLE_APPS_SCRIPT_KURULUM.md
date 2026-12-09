# KamuPusula Kariyer Kapısı — Google Apps Script

Bu otomasyon GitHub Actions kullanmaz. Google Apps Script'in zaman tetikleyicisi ile altı saatte bir Kariyer Kapısı ilanlarını alır ve mevcut KamuPusula tarayıcı aktarım uç noktasına gönderir.

## Dosya
`tools/google-apps-script-kariyer-kapisi.gs`

## Bir defalık kurulum (kullanıcı hesabı gerekir)
1. https://script.google.com/home/projects/create adresinde boş bir Apps Script projesi açın.
2. `tools/google-apps-script-kariyer-kapisi.gs` dosyasının içeriğini `Code.gs` içine yapıştırıp kaydedin.
3. Sol menüde **Proje Ayarları** > **Komut dosyası özellikleri** bölümüne şu özelliği ekleyin:
   - Özellik: `KAMUPUSULA_INGEST_TOKEN`
   - Değer: Render KamuPusula API servisindeki mevcut `KARIYER_INGEST_TOKEN` değişkeninin değeri.
   Bu gizli değeri sohbet mesajına göndermeyin.
4. Fonksiyon listesinden `setupKamuPusulaTrigger` seçip **Çalıştır** düğmesine bir kez basın ve Google'ın istediği izinleri onaylayın.
5. İlk denemeyi yapmak için `runKamuPusulaScan` fonksiyonunu elle çalıştırın. Başarı/hata ayrıntısı **Yürütmeler (Executions)** bölümünde görünür.

## Güvenlik ve davranış
- Token Google Apps Script Script Properties içinde tutulur; kaynak dosyada veya Git deposunda bulunmaz.
- KamuPusula API mevcut `KARIYER_INGEST_TOKEN` ile doğrulama yapar.
- İlanlar otomatik yayınlanmaz; mevcut yönetici inceleme kuyruğuna aktarılır.
- Kaynak liste boşsa veya herhangi bir ilan ayrıntısı eksikse kısmi/boş aktarım yapılmaz.
- Tetikleyici altı saatte bir çalışır. Google tetikleyicileri tam saat garantisi vermez.
- Google'ın ücretsiz tüketici hesabı kotaları: tetikleyiciler için toplam 90 dakika/gün, URL Fetch için 20.000 çağrı/gün ve tek çalıştırma için 6 dakika. Kotalar değişebilir; güncel tablo: https://developers.google.com/apps-script/guides/services/quotas

Not: Apps Script projesi ve tetikleyici, kullanıcının Google hesabı üzerinde bir kez oluşturulup yetkilendirilmelidir. Bu adım ChatGPT tarafından kullanıcının hesabında tamamlanamaz.
