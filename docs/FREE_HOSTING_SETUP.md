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

## Render servis ayarları (kod hazırlandıktan sonra)
- Root Directory: `backend`
- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Environment:
  - `DATABASE_URL`: Supabase PostgreSQL bağlantı URI'si (yalnızca Render Environment alanına; sohbet/GitHub'a değil).
  - `KAMUPUSULA_ADMIN_TOKEN`: uzun, rastgele ve yalnızca yönetici panelinde kullanılacak yeni bir anahtar.
  - `KAMUPUSULA_ENABLE_UNAUTHENTICATED_USER_ROUTES=false`
  - `KAMUPUSULA_AUTO_SCAN_ENABLED=false` (kaynak taramasını güvenlik ve kaynak kapsamı doğrulandıktan sonra açacağız).

**Önemli:** Sohbette daha önce paylaşılmış veritabanı parolası kullanılmayacak. Supabase'de yeni parola oluşturulmalı ve yalnızca Render'ın Environment ekranına girilmeli. Bağlantı URI'si parolayı içerdiğinden buraya gönderilmemeli.

## Mevcut teknik durum
- FastAPI bağlantı katmanı `DATABASE_URL` ile PostgreSQL/Supabase'i, yerel geliştirme ve testlerde SQLite'ı destekler.
- PostgreSQL şeması otomatik değiştirilmez; `001_postgres.sql` bir kez SQL Editor'da çalıştırılmalıdır.
- PostgreSQL bağlantı testi uygulama başlangıcında yapılır.
- Kullanıcıya ait `/users/{user_id}` rotaları kimlik doğrulaması tamamlanana kadar kapalı tutulur.
- Bu adımlar tamamlanmadan üretim verisi veya kullanıcı profili taşınmaz.
