# Ücretsiz deneme altyapısı: Supabase + Render

## Seçim
- **Supabase Free:** PostgreSQL veritabanı (500 MB). Ücretsiz projeler bir haftalık düşük etkinlikte duraklatılabilir; veriler korunur ancak tekrar etkinleştirmek gerekebilir.
- **Render Free Web Service:** FastAPI barındırma. 15 dakika trafik olmazsa uyur ve ilk istekte yaklaşık bir dakika açılabilir. Yerel dosya sistemi kalıcı değildir; bu yüzden SQLite kullanılmayacak.

Bu kurulum geliştirme/beta denemesidir; kesintisiz üretim hizmeti garantisi değildir. Ücretsiz katmanlar için ödeme yöntemi veya ücretli yükseltme gerekirse kullanıcı onayı olmadan ilerlenmez.

## Hazırlanan dosya
- `backend/migrations/001_postgres.sql`: Supabase SQL Editor'da çalıştırılacak PostgreSQL şeması.

## Kullanıcının yapacağı tek hesap adımı
1. https://supabase.com/dashboard adresinde ücretsiz hesap/proje oluştur.
2. Bölge olarak mümkünse Europe (Frankfurt) seç.
3. Project Settings → Database bölümünden bağlantı bilgilerini sakla. **Parolayı sohbet mesajına gönderme.**
4. SQL Editor'da `backend/migrations/001_postgres.sql` içeriğini çalıştır.
5. Proje URL'si ve DB bağlantısı hazır olduğunda yalnızca proje URL'sini paylaş; parola/secret değerleri yalnızca Render'ın Environment ekranına girilecek.

## Güvenlik kapısı
- Supabase tablolarına istemci uygulamasından doğrudan erişim açılmayacak.
- RLS/policy ve kullanıcı kimlik doğrulaması tamamlanmadan kullanıcıya ait API rotaları açılmayacak.
- Admin anahtarı, DB parolası ve servis anahtarları GitHub'a veya sohbete yazılmayacak.
- Backend'in PostgreSQL sürücüsü ve bağlantı katmanı tamamlanıp test edilmeden Render'a deploy edilmeyecek.
