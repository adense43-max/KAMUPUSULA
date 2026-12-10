import json
from datetime import datetime, timezone
from .db import connect, USE_POSTGRES

KEY = "dec10-public-notices-batch2"
CAREER = "https://kariyerkapisi.gov.tr/isealim"
ROWS = [
("Zeytinburnu Belediyesi 30 Zabıta Memuru Alımı 2027","İstanbul İli Zeytinburnu Belediye Başkanlığı","30 zabıta memuru: 27 erkek ve 3 kadın. Herhangi bir ön lisans programı, 2026 KPSS P93 en az 70; erkek kontenjanında B sınıfı ehliyet. Sınav tarihinde 30 yaşını doldurmamış olma ve zabıta boy-kilo şartları aranır. Şahsen başvuru 11-13 Ocak 2027.","https://www.resmigazete.gov.tr/ilanlar/eskiilanlar/2026/12/20261209-4-7.pdf","2027-01-13","2027-01-11","2027-01-13","2026-12-09","İstanbul","Belediye","Zabıta Memuru","30","Zeytinburnu Belediyesi — şahsen",["Zabıta Memuru erkek 27; kadın 3"],["Herhangi bir ön lisans programı"],["Ön Lisans"],70,["P93"],30,["Erkek kontenjanında B sınıfı ehliyet gerekir.","Boy-kilo ve fiziksel yeterlilik şartları uygulanır."],"Zeytinburnu Belediyesi 30 Zabıta Memuru Alımı 2027"),
("Safranbolu Belediyesi 1 Şehir Plancısı Alımı 2027","Karabük İli Safranbolu Belediye Başkanlığı","1 şehir plancısı: Şehir ve Bölge Planlama lisans mezunu, 2026 KPSS P3 en az 70 ve B sınıfı ehliyet şartı. Başvuru 25-27 Ocak 2027; e-posta, şahsen veya posta. Sözlü sınav 22 Şubat 2027.","https://www.resmigazete.gov.tr/ilanlar/eskiilanlar/2026/12/20261210-4-16.pdf","2027-01-27","2027-01-25","2027-01-27","2026-12-10","Karabük","Belediye","Sözleşmeli Personel","1","basvuru@safranbolu.bel.tr / Safranbolu Belediyesi",["Şehir Plancısı 1 kişi"],["Şehir ve Bölge Planlama"],["Lisans"],70,["P3"],None,["En az B sınıfı sürücü belgesi.","Sözlü sınav 22 Şubat 2027."],"Safranbolu Belediyesi 1 Şehir Plancısı Alımı 2027"),
("Munzur Üniversitesi 10 Sözleşmeli Personel Alımı 2026","Munzur Üniversitesi Rektörlüğü","Tunceli'de 4/B kapsamında 10 kişi: 1 mühendis, 1 şoför, 7 destek personeli, 1 tekniker. 2026 KPSS B grubu puanları öğrenim düzeyine göre P3, P93 veya P94. Elektronik başvuru sonrası Kariyer Kapısı başvuru bilgi belgesi 25 Aralık 2026 saat 17.00'ye kadar şahsen teslim edilmeli. Son başvuru 23 Aralık 2026 saat 13.00.","https://kariyerkapisi.gov.tr/IlanDetay?i=1ddda58f-e0b0-4fd3-b59c-9c988e0b7fe5","2026-12-23","2026-12-09","2026-12-23","2026-12-09","Tunceli","Üniversite","4/B Sözleşmeli Personel","10",CAREER,["Mühendis 1","Şoför 1","Destek Personeli 7","Tekniker 1"],["Pozisyona özel ilanda belirtilen programlar"],["Lisans","Ön Lisans","Ortaöğretim"],None,["P3","P93","P94"],None,["En az 18 yaş.","Vardiyalı/gece çalışmasına engel durumu bulunmamak.","Başvuru bilgi belgesini 25 Aralık 2026 saat 17.00'ye kadar şahsen teslim etmek."],"Munzur Üniversitesi 10 Sözleşmeli Personel Alımı 2026"),
("Karayolları Genel Müdürlüğü 14 Sözleşmeli Personel Alımı 2026","Karayolları Genel Müdürlüğü","14 sözleşmeli personel: 2 elektrik-elektronik mühendisi, 4 inşaat mühendisi, 2 harita mühendisi, 1 makine mühendisi, 1 inşaat teknikeri ve 4 büro personeli. Lisans KPSS P3, ön lisans P93. Kariyer Kapısı başvuruları 3-17 Aralık 2026.","https://kariyerkapisi.gov.tr/IlanDetay?i=8b27a0d4-9c23-4999-92f2-90964dfa52f2","2026-12-17","2026-12-03","2026-12-17","2026-12-03","Türkiye geneli","Genel Müdürlük","4/B Sözleşmeli Personel","14",CAREER,["Elektrik-Elektronik Mühendisi 2","İnşaat Mühendisi 4","Harita Mühendisi 2","Makine Mühendisi 1","İnşaat Teknikeri 1","Büro Personeli 4"],["Mühendislik programları","İnşaat Teknikerliği","Büro personeli için ilandaki programlar"],["Lisans","Ön Lisans"],None,["P3","P93"],None,["Lisans P3, ön lisans P93.","Yalnızca mezun olunan öğrenim düzeyindeki kadroya başvuru yapılır."],"KGM 14 Sözleşmeli Personel Alımı 2026"),
("Karayolları Genel Müdürlüğü 2 Müfettiş Yardımcısı Alımı 2026","Karayolları Genel Müdürlüğü","2 müfettiş yardımcısı: 1 inşaat mühendisliği, 1 hukuk/iktisat/siyasal bilgiler/işletme/İİBF. 2025 veya 2026 KPSS'de P2 veya P48 en az 80, 1 Ocak 2027 itibarıyla 35 yaşından küçük olma ve seyahat/arazi çalışmasına uygun sağlık şartı. Başvuru 7-18 Aralık 2026.","https://kariyerkapisi.gov.tr/IlanDetay?i=4799e236-0689-457d-bc93-4f3117dd773f","2026-12-18","2026-12-07","2026-12-18","2026-12-03","Ankara","Genel Müdürlük","Müfettiş Yardımcısı","2",CAREER,["İnşaat Mühendisi 1 — P2 80","Hukuk/Sosyal Bilimler 1 — P48 80"],["İnşaat Mühendisliği","Hukuk","İktisat","Siyasal Bilgiler","İşletme","İİBF"],["Lisans"],80,["P2","P48"],35,["1 Ocak 2027 itibarıyla 35 yaşını doldurmamış olmak.","Seyahat ve arazide çalışmaya elverişli sağlık.","Sözlü giriş sınavı."],"KGM 2 Müfettiş Yardımcısı Alımı 2026")
]

def seed_dec10_batch():
    with connect() as db:
        if db.execute("SELECT id FROM admin_content WHERE seed_key=? LIMIT 1",(KEY,)).fetchone():
            return {"already_seeded":True,"inserted":0}
        inserted=0
        now=datetime.now(timezone.utc).isoformat()
        for t,i,d,u,dl,st,en,pub,city,kind,rt,n,method,pos,depts,levels,kp,types,age,special,seo in ROWS:
            if db.execute("SELECT id FROM listings WHERE source_url=? LIMIT 1",(u,)).fetchone():
                continue
            rules={"education_levels":levels,"departments":depts,"kpss_min_score":kp,"kpss_score_types":types,"special_conditions":special}
            if age is not None: rules["age_limit"]=age
            details={"verification_level":"official_notice","verified_fields":["institution","position","vacancy_count","application_dates","eligibility"],"source_documents":[{"label":"Resmî ilan","url":u}],"application_links":[{"label":"Başvuru ekranı","url":method}]}
            article={"intro":d,"sections":[{"heading":"Kadro ve kontenjan","paragraphs":[d,d]},{"heading":"Başvuru şartları","paragraphs":["Adaylar mezuniyet, KPSS ve özel yeterlilik şartlarını kadro bazında kontrol etmelidir.", "Resmî ilandaki pozisyon tablosu ve ek açıklamalar başvuruda esas alınır."]},{"heading":"Başvuru tarihleri","paragraphs":[f"Başvuru tarihleri {st} - {en}. Başvuru yöntemi: {method}.", "Son başvuru tarihinden sonra gönderilen başvurular kabul edilmez."]},{"heading":"Önemli not","paragraphs":["Bu içerik resmî duyuru esas alınarak hazırlanmış aday odaklı özettir.", "Başvuru öncesinde kurumun güncel ilan metnini tekrar kontrol edin."]}],"disclaimer":"Resmî kurum ilanı esas alınmıştır."}
            if USE_POSTGRES:
                from psycopg.types.json import Jsonb
                rd,pd,dd=Jsonb(rules),Jsonb(pos),Jsonb(details)
            else:
                rd,pd,dd=json.dumps(rules,ensure_ascii=False),json.dumps(pos,ensure_ascii=False),json.dumps(details,ensure_ascii=False)
            at=json.dumps(article,ensure_ascii=False)
            wc=len((d+" "+" ".join(p for sec in article["sections"] for p in sec["paragraphs"])).split())
            db.execute("""INSERT INTO listings (title,institution,description,source_url,last_checked_at,deadline,status,source_name,eligibility_rules,city,institution_type,recruitment_type,vacancy_count,application_method,pdf_url,announcement_start_date,application_start_date,application_end_date,positions,ai_readable_content,seo_title,seo_description,seo_keywords,source_details,editorial_article,editorial_article_status,editorial_article_word_count) VALUES(?,?,?,?,?,?,'approved',?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(t,i,d,u,now,dl,"KamuPusula resmî ilan araştırması",rd,city,kind,rt,int(n),method,None,pub,st,en,pd,d,seo,d[:155],seo.lower(),dd,at,"ready",wc))
            lid=db.execute("SELECT id FROM listings WHERE source_url=? LIMIT 1",(u,)).fetchone()["id"]
            db.execute("INSERT INTO listing_sources(listing_id,source_url,source_name,last_checked_at) VALUES(?,?,?,?)",(lid,u,"Resmî kurum ilanı",now))
            inserted+=1
        db.execute("INSERT INTO admin_content(content_type,title,body,active,seed_key) VALUES(?,?,?,?,?)",("onboarding","10 Aralık ek ilan paketi","Resmî kaynaklarla doğrulanan ek ilanlar.",False,KEY))
        return {"already_seeded":False,"inserted":inserted}
