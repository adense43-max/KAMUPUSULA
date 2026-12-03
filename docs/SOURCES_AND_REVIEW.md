# Resmî kaynak toplama, tekilleştirme ve yönetici incelemesi

## ÖSYM kapsamı: yalnızca KPSS merkezi yerleştirme

ÖSYM'de yalnızca KPSS merkezi yerleştirme tercih süreci izlenir:
- KPSS merkezi yerleştirme tercih kılavuzunun yayımlanması,
- Tercih işlemlerinin başlaması ve tercih tarihleri/son günü,
- KPSS merkezi yerleştirme sonuçlarının açıklanması.

KPSS sınav başvuruları, sınav takvimi ve sınav sonuçları; ÖSYM personel alımları, uzman yardımcılığı ve diğer duyurular kapsam dışıdır. Duyuru başlığında hem KPSS ibaresi hem de tercih/merkezi yerleştirme/yerleştirme sonucu ifadesi aranır. Yalnızca ÖSYM'nin herkese açık duyuru dizini okunur:
- https://www.osym.gov.tr/Duyurular/Index

## Diğer kaynaklar

Diğer resmî kaynaklar, gereksiz ve ilgisiz ilan yığmamak için ayrıca seçilmiş kapsamlarla izlenir. Bir kaynağın HTML sayfasında personel alımı bağlantısı görülmesi tek başına ilanı yayımlamak için yeterli değildir; yönetici doğrulaması gerekir.

- **Resmî Gazete:** Çeşitli İlanlar bölümünde kamu personel alımıyla ilgili olabilecek duyurular; tam metin ve şartlar yönetici tarafından doğrulanır. https://www.resmigazete.gov.tr/
- **SBB Kamu İlan Portalı:** Herkese açık HTML bağlantıları taranır; dinamik içerik görünmeyebilir. https://kamuilan.sbb.gov.tr/
- **ilan.gov.tr:** Yalnızca Personel Alımı kategorisi izlenir: https://www.ilan.gov.tr/ilan/tum-ilanlar/personel-alimi?ats=5. Kategori sayfasından aynı alan adındaki ilan detay bağlantıları alınır; icra, ihale ve tebligat kategorileri taranmaz.
- **Kariyer Kapısı:** HTML'de doğrudan görünen bağlantılar kontrol edilir. Dinamik ilan listesi doğrulanamazsa kısmi kontrol olarak gösterilir. https://kariyerkapisi.gov.tr/isealim
- **İŞKUR:** Oturum/güvenlik kontrolü gerektiren arama otomatikleştirilmez. https://www.iskur.gov.tr/

Kaynakların durumu API'de `GET /sources` ve yönetici panelinde görüntülenir. Tarama yeni adayları yalnızca `pending` kuyruğuna ekler; yayımlamaz.

## İnceleme akışı

1. Yönetici desteklenen kaynakları tarar.
2. Adaylar `pending` durumunda kaydedilir.
3. Yönetici ilanı resmî metninden doğrular; son tarih, kontenjan ve şartlar teyit edilir.
4. Yalnızca onaylanan ilanlar mobil uygulamada görünür.

## Erişim ve doğruluk ilkeleri

- Yalnızca HTTPS ve herkese açık sayfalar okunur.
- Giriş, CAPTCHA veya erişim kontrolü aşılmaz; e-Devlet hesabı kullanılmaz.
- İlan tarihi, kontenjan ve uygunluk şartları doğrulanmadan kesin bilgi olarak sunulmaz.
- Kaynak taramasında aday bulunmaması, ilgili kurumda kesinlikle ilan olmadığı anlamına gelmez.
