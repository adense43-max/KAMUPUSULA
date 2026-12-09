"""Static, prewritten editorial pool. No runtime AI or external text generation."""
import hashlib
import json
import random
import re
from datetime import datetime, timezone
from .db import connect

ARTICLE_POOL_SIZE = 100
ARTICLE_HEADINGS = (
    "Alım yapılacak kadro ve görev yeri",
    "Başvuru şartları ve adaylarda aranan nitelikler",
    "Başvuru tarihleri ve başvuru yöntemi",
    "Adaylar için değerlendirme notu",
)
DISCLAIMER = ("Bu içerik KamuPusula editör ekibi tarafından önceden hazırlanmış özgün rehber metin ile "
              "ilan kartlarında doğrulanabilen bilgiler birleştirilerek oluşturulmuştur. Başvuru öncesinde "
              "kurumun güncel resmî duyurusu esas alınmalıdır.")
ARTICLE_DISCLAIMER = DISCLAIMER

# Her konu ve bakış açısı metni önceden yazılmıştır. 10 x 10 kombinasyon,
# sabit ve tekrarlanabilir 100 ayrı makale kaydı oluşturur.
TOPICS = [
("Kadro ve görev yeri", "Bir ilanın başlığı, görev kapsamını tek başına açıklamayabilir. Aday; kurum adını, unvanı ve pozisyona ait açıklamaları birlikte okumalıdır. Benzer ad taşıyan görevler farklı eğitim veya deneyim koşulları içerebilir. Bu nedenle karar, yalnızca başlıktaki birkaç kelimeye göre verilmemelidir."),
("Kontenjan ve dağılım", "Kontenjan sayısı önemli bir bilgidir ancak tek başına yerleşme ihtimalini göstermez. Sayının unvan, şehir veya öğrenim düzeyine göre dağıtılıp dağıtılmadığı incelenmelidir. Toplam alım ile belirli bir pozisyona ayrılan sayı aynı olmayabilir; adayın doğru satırı esas alması gerekir."),
("Eğitim ve mezuniyet", "Diploma seviyesi ile mezun olunan programın adı birbirinden farklı ölçütlerdir. Genel bir öğrenim düzeyini karşılamak, her bölüm için açılan pozisyona başvuru hakkı vermez. Aday kendi mezuniyet belgesindeki program adını, duyuruda belirtilen alanla dikkatle karşılaştırmalıdır."),
("KPSS koşulları", "KPSS değerlendirmesinde puan rakamının yanında puan türü ve sınav yılı da önem taşır. Farklı puan türleri birbirinin yerine kullanılamaz. İlanda alt puan şartı bulunuyorsa bu koşul, adayın sonuç belgesindeki doğru puan alanıyla karşılaştırılmalıdır."),
("Başvuru takvimi", "Başlangıç ve son başvuru tarihleri ayrı ayrı kontrol edilmelidir. Son günü beklemek belge hazırlığı, sistem yoğunluğu veya doğrulama adımları açısından risk doğurabilir. Adayın başvuruya zaman ayırması ve işlemi tamamladığını gösteren kaydı saklaması yararlıdır."),
("Başvuru yöntemi", "Başvuru kanalı sürecin doğru tamamlanması için temel bilgidir. Çevrim içi portal, kurum sistemi veya fiziki teslim yöntemi birbirinin yerine kullanılamaz. Kartta açıkça belirtilmeyen bir adres veya yöntem tahmin edilmemeli; resmî duyurudaki güncel talimat kontrol edilmelidir."),
("Özel koşullar", "Genel başvuru şartlarının yanında pozisyona özgü koşullar bulunabilir. Deneyim, sertifika, ehliyet, yaş veya benzeri ölçütler yalnızca kaynakta açıkça yer alıyorsa dikkate alınmalıdır. Bir kadroya ait özel koşul, açık bir ifade olmadan diğer kadrolara taşınmamalıdır."),
("Belgeler ve hazırlık", "Belge hazırlığı son aşamaya bırakılmamalıdır. Aday, hangi belgenin zorunlu olduğunu ve hangi aşamada istendiğini resmî açıklamadan teyit etmelidir. Kaynakta bulunmayan bir evrak zorunluymuş gibi kabul edilmemeli; açıkça istenen belge de gözden kaçırılmamalıdır."),
("Görev yeri ve tercih", "Görev yeri adayın ulaşımını ve çalışma düzenini etkileyebilir. Kurumun merkezi ile fiilî çalışma adresi farklı olabilir. Birden fazla şehir veya birim belirtilmişse aday, ilgilendiği pozisyonun konumunu ayrıca doğrulamalı ve tercihini bu bilgiye göre değerlendirmelidir."),
("Bilgi doğrulama", "İlan kartı hızlı inceleme için hazırlanmış bir özet niteliğindedir ve her ayrıntıyı içermeyebilir. Birbiriyle ilişkili koşulların aynı pozisyona ait olup olmadığı kontrol edilmelidir. Eksik alanlar başka ilanlardan veya genel kabullerden hareketle tamamlanmamalıdır."),
]
ANGLES = [
"İlk incelemede başlık, kurum ve görev tanımını birlikte ele almak yanlış pozisyona göre hazırlık yapma riskini azaltır. Aday, ilgilendiği unvanın kendi eğitim ve deneyim alanıyla gerçekten örtüşüp örtüşmediğini netleştirmelidir.",
"Bilgileri değerlendirirken doğrudan yazılı unsurlar ile açıklama gerektiren noktaları ayırmak yararlıdır. Bu yöntem, tahminlerin kesin koşul gibi algılanmasını önler ve resmî duyuruya dönüldüğünde hangi soruların cevaplanması gerektiğini gösterir.",
"Birden fazla pozisyon içeren duyurularda her görev kendi şartları içinde incelenmelidir. Ortak bir sayfada yayımlanmış olmaları bütün kadroların aynı diploma, puan veya belge koşuluna sahip olduğu anlamına gelmez.",
"Adayın diploma adı, mezuniyet seviyesi ve sınav sonuç bilgisi gibi kişisel verileri önceden kontrol etmesi karşılaştırmayı kolaylaştırır. Hafızaya dayalı değerlendirme yerine resmî belgelerde yazan bilgiler esas alınmalıdır.",
"Her bilginin aynı kesinlikte olmadığı unutulmamalıdır. Açıkça yazılmış bir koşul ile kartta bulunmayan bir ayrıntı birbirinden ayrılmalı; eksik alanlar başka ilanlardan kopyalanarak doldurulmamalıdır.",
"Tarih, unvan ve puan türü gibi küçük görünen ayrıntılar başvurunun sonucunu etkileyebilir. Aday bu alanları kendi notlarına doğru biçimde kaydetmeli ve başvuru sırasında tekrar kontrol etmelidir.",
"İlgili pozisyonun bütün koşullarını tek yerde toplamak karar vermeyi kolaylaştırır. Böylece aday yalnızca kendisine uyan bilgileri dikkate alır ve başka bir kadroya ait şartı yanlışlıkla kendi başvurusuna uygulamaz.",
"Kartta bulunmayan bir ayrıntı için kesin sonuç çıkarılamaz. Bu tür noktalar resmî duyuruda ayrıca aranmalı; teyit edilemiyorsa kurumun açıklaması görülmeden varsayım yapılmamalıdır.",
"Başvuru tamamlandığında sistem onayı, başvuru numarası veya tamamlandı ekranı gibi kayıtların saklanması önemlidir. İşlem zamanı ve onay bilgisi, sonradan yaşanabilecek teknik sorunlarda başvurunun izlenmesini kolaylaştırır.",
"Uygun olunmayan bir şartı erken fark etmek hazırlık süresini doğru kullanmayı sağlar. Bununla birlikte uygunluk kararı yalnızca ilanda açıkça yazan koşullar ve adayın doğrulanmış kişisel belgeleri üzerinden verilmelidir."
]
def _safe(v):
    if v is None or v == "": return ""
    if isinstance(v, list): return ", ".join(_safe(x) for x in v if _safe(x))
    if isinstance(v, dict): return ""
    return re.sub(r"\s+", " ", str(v)).strip()
def _listing_facts(row):
    details = row.get("source_details") or {}
    if isinstance(details, str):
        try: details = json.loads(details)
        except Exception: details = {}
    facts = details.get("facts", {}) if isinstance(details, dict) else {}
    rules = row.get("eligibility_rules") or {}
    if isinstance(rules, str):
        try: rules = json.loads(rules)
        except Exception: rules = {}
    def pick(*values):
        for value in values:
            text = _safe(value)
            if text: return text
        return ""
    raw_positions = row.get("positions") or []
    if isinstance(raw_positions, str):
        try: raw_positions = json.loads(raw_positions)
        except Exception: raw_positions = []
    positions = []
    if isinstance(raw_positions, list):
        for position in raw_positions:
            if isinstance(position, dict):
                name = pick(position.get("title"), position.get("name"), position.get("position"))
                score = pick(position.get("kpss_score_types"), position.get("kpss_score_type"))
                positions.append((name + (" (KPSS: " + score + ")" if score else "")).strip())
            else:
                name = pick(position)
                if name: positions.append(name)
    kpss = pick(rules.get("kpss_score_types"), facts.get("kpss_score_types"), facts.get("kpss_score_type"))
    # A global list of score types cannot safely be attributed to every job
    # when the announcement contains multiple positions without per-position mapping.
    structured_mapping = isinstance(raw_positions, list) and any(
        isinstance(position, dict) and
        (position.get("kpss_score_types") or position.get("kpss_score_type"))
        for position in raw_positions
    )
    if len(positions) > 1 and not structured_mapping:
        kpss = ""
    return {
        "institution": pick(row.get("institution")),
        "title": pick(row.get("title")),
        "city": pick(row.get("city"), facts.get("city")),
        "vacancy": pick(row.get("vacancy_count"), facts.get("vacancy_count")),
        "start": pick(facts.get("application_start_date"), row.get("application_start_date")),
        "end": pick(facts.get("application_end_date"), row.get("application_end_date"), row.get("deadline")),
        "education": pick(rules.get("education_levels"), facts.get("education_levels")),
        "department": pick(rules.get("departments"), facts.get("departments")),
        "kpss": kpss,
        "positions": ", ".join(dict.fromkeys(positions[:12])),
    }
def _build_article(row, slot):
    topic, explanation = TOPICS[(slot - 1) // 10]
    angle = ANGLES[(slot - 1) % 10]
    f = _listing_facts(row)
    details = [("Kurum", f["institution"]), ("İlan", f["title"]), ("Görev yeri", f["city"]),
               ("Kontenjan", f["vacancy"]), ("Pozisyonlar", f["positions"]),
               ("Başlangıç", f["start"]), ("Bitiş", f["end"]),
               ("Öğrenim", f["education"]), ("Bölüm", f["department"]), ("KPSS", f["kpss"])]
    known = "; ".join(label + ": " + value for label, value in details if value)
    intro = (f["institution"] or "İlgili kurum") + " tarafından yayımlanan " + (f["title"] or "personel alımı duyurusu") + \
        " için adayın ilk yapması gereken, kartta doğrulanabilen bilgileri kendi nitelikleriyle karşılaştırmaktır. " + topic + " konusu bu değerlendirmede öne çıkar. " + angle + \
        ((" Bu ilana ait kartta yer alan bilgiler: " + known + ".") if known else " Kartta açıklanmayan alanlar kesin koşul kabul edilmeden resmî duyurudan teyit edilmelidir.")
    sections = []
    section_guidance = (
        "Pozisyonun adı, kurum ve görev yeri birlikte değerlendirilmelidir. Bir ilanda birden fazla unvan varsa her unvanın görev kapsamı ayrı ele alınmalıdır.",
        "Öğrenim düzeyi, mezun olunan bölüm ve pozisyona özgü koşullar birbirinden ayrılmalıdır. Bir kadroya ait şart, açıkça ortak olduğu belirtilmedikçe diğer kadrolar için geçerli sayılmamalıdır.",
        "Başvuru başlangıcı ve son günü ayrı bilgilerdir. Kaynakta bulunmayan tarih tahmin edilmemeli; başvuru yöntemi de yalnızca açıkça doğrulanmış bilgiye dayanmalıdır.",
        "Aday, kendi belgelerini yalnızca başvuracağı pozisyonun doğrulanmış koşullarıyla karşılaştırmalıdır. Kartta bulunmayan ayrıntılar uygunluk kararı vermek için yeterli değildir.",
    )
    for idx, heading in enumerate(ARTICLE_HEADINGS):
        p1 = section_guidance[idx] + " " + ANGLES[(slot + idx * 2) % 10]
        extras = []
        if idx == 1:
            if f["education"]: extras.append("Kartta görülen öğrenim: " + f["education"] + ".")
            if f["department"]: extras.append("Bölüm bilgisi: " + f["department"] + ".")
            if f["kpss"]: extras.append("KPSS bilgisi: " + f["kpss"] + ".")
        if idx == 0:
            if f["positions"]: extras.append("Pozisyonlar: " + f["positions"] + ".")
            if f["city"]: extras.append("Görev yeri: " + f["city"] + ".")
            if f["vacancy"]: extras.append("Toplam kontenjan: " + f["vacancy"] + ".")
        if idx == 2:
            extras.append(("Başlangıç tarihi: " + f["start"] + ".") if f["start"] else "Başlangıç tarihi kartta belirtilmemiştir.")
            extras.append(("Bitiş tarihi: " + f["end"] + ".") if f["end"] else "Bitiş tarihi kartta belirtilmemiştir.")
        if extras:
            p1 += " " + " ".join(extras)
        p2 = [
            "Kurum ve pozisyon adı birlikte okunmalı; görev yeri veya kontenjan gibi bilgiler yalnızca kartta açıkça yer alıyorsa değerlendirmeye katılmalıdır. Bir başlık altında birden fazla görev bulunması halinde her görevin ayrı şartları olabileceği unutulmamalıdır. " + ANGLES[(slot + 1 + idx) % 10],
            "Genel koşullarla pozisyona özgü koşullar birbirine karıştırılmamalıdır. Bir kadroya ait belge veya nitelik, kaynak açıkça ortak olduğunu söylemedikçe diğer pozisyonlara taşınamaz. Eksik bilgi adayın uygun ya da uygun olmadığı şeklinde yorumlanmamalıdır. " + ANGLES[(slot + 3 + idx) % 10],
            "Başvuru işlemi tamamlandığında sistemin verdiği onay veya kayıt bilgisinin saklanması yararlıdır. Teknik sorun yaşanırsa işlem zamanı ve onay kaydı süreci açıklamayı kolaylaştırabilir. Son dakikaya bırakmamak olası yoğunluk karşısında zaman kazandırır. " + ANGLES[(slot + 5 + idx) % 10],
            "En güvenilir yaklaşım, ilan kartını hızlı inceleme aracı olarak kullanıp nihai kontrolü kurumun resmî açıklamasında yapmaktır. Tarih, şart veya yöntem konusunda farklılık görülürse güncel duyuru esas alınmalı; çelişki giderilmeden varsayım yapılmamalıdır. " + ANGLES[(slot + 7 + idx) % 10],
        ][idx]
        sections.append({"heading": heading, "paragraphs": [p1, p2]})
    return {"intro": intro, "sections": sections, "disclaimer": DISCLAIMER, "editorial_pool_slot": slot}
def _article_quality_issues(article):
    """Post-publication diagnostics; issues are logged and never block publication."""
    paragraphs = [article.get("intro") or ""]
    for section in article.get("sections") or []:
        paragraphs.extend(section.get("paragraphs") or [])
    issues = []
    seen = set()
    for paragraph in paragraphs:
        normalized = re.sub(r"[^\wçğıöşü]+", " ", str(paragraph).casefold()).strip()
        if normalized and normalized in seen:
            issues.append("Aynı paragraf makalede birden fazla kullanılmış.")
            break
        if normalized:
            seen.add(normalized)
        if re.search(r"[.!?][A-ZÇĞİÖŞÜ]", str(paragraph)):
            issues.append("Cümleler arasında boşluk eksik olabilir.")
            break
    return issues


def _source_hash(row):
    relevant = {k: row.get(k) for k in ("title","institution","city","vacancy_count","deadline",
        "application_start_date","application_end_date","eligibility_rules","source_details","positions")}
    return hashlib.sha256(json.dumps(relevant, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()
def assign_editorial_pool_slots():
    """Assign one fixed article to every approved/pending listing; preserve unchanged assignments."""
    with connect() as db:
        rows = db.execute("SELECT * FROM listings WHERE status IN ('approved','pending') ORDER BY id").fetchall()
        assigned = 0
        used = {int(r["editorial_pool_slot"]) for r in rows if r["editorial_pool_slot"] is not None}
        free = [n for n in range(1, ARTICLE_POOL_SIZE + 1) if n not in used]
        random.SystemRandom().shuffle(free)
        previous = None
        for row in rows:
            item = dict(row)
            slot = item.get("editorial_pool_slot")
            if slot is None:
                if free:
                    slot = free.pop()
                else:
                    choices = list(range(1, ARTICLE_POOL_SIZE + 1))
                    if previous in choices and len(choices) > 1: choices.remove(previous)
                    slot = random.SystemRandom().choice(choices)
                assigned += 1
            slot = int(slot)
            digest = _source_hash(item)
            old_digest = item.get("editorial_source_hash") or ""
            saved_article = item.get("editorial_article")
            if isinstance(saved_article, str):
                try: saved_article = json.loads(saved_article)
                except Exception: saved_article = None
            is_static_pool_article = isinstance(saved_article, dict) and int(saved_article.get("editorial_pool_slot") or 0) == slot
            if is_static_pool_article and old_digest == digest and item.get("editorial_article_status") == "ready":
                previous = slot
                continue
            article = _build_article(item, slot)
            text = " ".join([article["intro"]] + [p for s in article["sections"] for p in s["paragraphs"]])
            words = len(re.findall(r"\b[\wçğıöşüÇĞİÖŞÜ]+\b", text, re.I))
            quality_issues = _article_quality_issues(article)
            db.execute("""UPDATE listings SET editorial_pool_slot=?, editorial_article=?,
                editorial_article_status='ready', editorial_article_word_count=?,
                editorial_article_hash=?, editorial_source_hash=?, editorial_article_error=?,
                editorial_article_generated_at=? WHERE id=?""",
                (slot, json.dumps(article, ensure_ascii=False), words,
                 hashlib.sha256(text.encode()).hexdigest(), digest,
                 json.dumps(quality_issues, ensure_ascii=False) if quality_issues else None,
                 datetime.now(timezone.utc).isoformat(timespec="seconds"), item["id"]))
            previous = slot
    return assigned
def editorial_article_metrics():
    with connect() as db:
        row = db.execute("""SELECT
            COUNT(*) AS live_total,
            SUM(CASE WHEN editorial_article_status='ready' AND editorial_article IS NOT NULL THEN 1 ELSE 0 END) AS live_with_article,
            COUNT(DISTINCT CASE WHEN editorial_article_status='ready' AND editorial_article IS NOT NULL THEN editorial_pool_slot END) AS distinct_articles,
            SUM(CASE WHEN editorial_article_error IS NOT NULL AND editorial_article_error<>'' THEN 1 ELSE 0 END) AS quality_issue_listings
            FROM listings WHERE status='approved'""").fetchone()
        active = db.execute("""SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN editorial_article_status='ready' AND editorial_article IS NOT NULL THEN 1 ELSE 0 END) AS with_article
            FROM listings WHERE status IN ('approved','pending')""").fetchone()
    total = int(row["live_total"] or 0)
    matched = int(row["live_with_article"] or 0)
    distinct = int(row["distinct_articles"] or 0)
    return {
        "article_pool_size": ARTICLE_POOL_SIZE,
        "live_listings_total": total,
        "live_listings_with_article": matched,
        "live_listings_without_article": max(0, total - matched),
        "distinct_articles_used": distinct,
        "article_reuse_assignments": max(0, matched - distinct),
        "quality_issue_listings": int(row["quality_issue_listings"] or 0),
        "active_listings_total": int(active["total"] or 0),
        "active_listings_with_article": int(active["with_article"] or 0),
        "active_listings_without_article": max(0, int(active["total"] or 0) - int(active["with_article"] or 0)),
        "runtime_ai_generation": False,
    }
def editorial_pool_brief(slot):
    """Compatibility helper; the slot selects a prewritten article, not a prompt."""
    slot = int(slot)
    if not 1 <= slot <= ARTICLE_POOL_SIZE:
        raise ValueError("Makale havuz numarası 1-100 arasında olmalıdır")
    return "Önceden yazılmış sabit makale " + str(slot)

def generate_editorial_article(*args, **kwargs):
    """Legacy API compatibility: dynamic article generation is permanently disabled."""
    return None, "Dinamik makale üretimi kapalı; sabit makale havuzu kullanılıyor"

def sync_editorial_article_sources():
    return {"initialized": 0, "refreshed": 0, "mode": "static_pool"}

def editorial_article_worker():
    """Compatibility no-op: article generation is intentionally disabled."""
    return None
