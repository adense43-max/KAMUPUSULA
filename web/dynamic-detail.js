(() => {
  const script = document.currentScript;
  const api = (script && script.dataset.api) || window.location.origin;
  const root = document.getElementById('dynamic-detail');
  const title = document.getElementById('dynamic-title') || document.querySelector('.page-hero h1');
  const subtitle = document.getElementById('dynamic-subtitle') || document.querySelector('.page-hero p');
  if (!root) return;
  if (!api) {
    root.textContent = 'İlan servisi bağlantısı kurulamadı. Sayfayı yenileyerek tekrar deneyin.';
    return;
  }
  root.classList.add('dynamic-detail-content');
  root.setAttribute('aria-live', 'polite');

  const params = new URLSearchParams(location.search);
  const id = params.get('id');
  const query = params.get('q') || '';
  const normalizeQuery = value => String(value || '').toLocaleLowerCase('tr-TR').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').replace(/ı/g, 'i').replace(/[^a-z0-9]+/g, ' ').trim();
  const queryTokens = normalizeQuery(query).split(/\s+/).filter(Boolean);
  const el = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text != null) node.textContent = String(text);
    if (className) node.className = className;
    return node;
  };
  const iconSvg = (kind) => {
    const paths = {
      info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9h.01"/>',
      positions:'<rect x="3" y="7" width="18" height="14" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 12h18m-12 0v2h6v-2"/>',
      conditions:'<path d="m5 12 4 4L19 6"/>',
      apply:'<path d="M4 12h15m-6-6 6 6-6 6"/><path d="M4 5v14"/>',
      dates:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/>',
      documents:'<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v6h5M10 13h6m-6 4h6"/>',
      links:'<path d="M10 13a5 5 0 0 0 7.1 0l2-2a5 5 0 0 0-7.1-7.1l-1.1 1.1"/><path d="M14 11a5 5 0 0 0-7.1 0l-2 2a5 5 0 0 0 7.1 7.1l1.1-1.1"/>',
      institution:'<path d="m3 10 9-7 9 7M5 10v10m4-10v10m6-10v10m4-10v10M3 21h18"/>',
      location:'<path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/>',
      recruitment:'<rect x="3" y="7" width="18" height="14" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 12h18"/>',
      vacancy:'<circle cx="9" cy="8" r="3"/><path d="M3 20v-1a6 6 0 0 1 12 0v1m2-9a3 3 0 1 0 0-6m1 9a5 5 0 0 1 3 5"/>',
      education:'<path d="m2 9 10-5 10 5-10 5L2 9Z"/><path d="M6 11v5c4 3 8 3 12 0v-5m4-2v7"/>',
      department:'<path d="M4 4h16v16H4zM8 8h8m-8 4h8m-8 4h5"/>',
      score:'<path d="M12 3 14.8 8.7 21 9.6l-4.5 4.4 1.1 6.2L12 17.3 6.4 20.2l1.1-6.2L3 9.6l6.2-.9L12 3Z"/>',
      age:'<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
      residency:'<path d="m3 11 9-8 9 8M5 10v10h14V10m-9 10v-6h4v6"/>',
      gender:'<circle cx="9" cy="8" r="4"/><path d="M2 21a7 7 0 0 1 14 0m2-14h5m-2.5-2.5v5"/>',
      driving:'<path d="m5 11 1.5-5h11L19 11m-16 0h18v7H3zM6 18v2m12-2v2M6 14h.01M18 14h.01"/>'
    };
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    svg.setAttribute('viewBox','0 0 24 24'); svg.setAttribute('aria-hidden','true'); svg.setAttribute('focusable','false');
    const group=document.createElementNS('http://www.w3.org/2000/svg','g');
    group.setAttribute('fill','none'); group.setAttribute('stroke','currentColor'); group.setAttribute('stroke-width','1.8'); group.setAttribute('stroke-linecap','round'); group.setAttribute('stroke-linejoin','round');
    group.innerHTML=paths[kind]||paths.info; svg.append(group); return svg;
  };
  const iconKind = heading => /pozisyon|kadro/i.test(heading)?'positions':/şart|koşul|nitelik/i.test(heading)?'conditions':/başvur/i.test(heading)?'apply':/tarih/i.test(heading)?'dates':/belge/i.test(heading)?'documents':/kaynak|bağlantı/i.test(heading)?'links':'info';
  const factIconKind = label => /kurum/i.test(label)?'institution':/ikamet/i.test(label)?'residency':/şehir|görev yeri|çalışma yeri/i.test(label)?'location':/alım türü|istihdam|çalışma şekli/i.test(label)?'recruitment':/kontenjan|pozisyon sayısı/i.test(label)?'vacancy':/tarih|başvuru başlangıcı/i.test(label)?'dates':/öğrenim|eğitim/i.test(label)?'education':/bölüm|program/i.test(label)?'department':/kpss puan türü|puan türü|asgari kpss|kpss puanı|puan şartı/i.test(label)?'score':/kpss yılı|sınav yılı/i.test(label)?'dates':/yaş/i.test(label)?'age':/cinsiyet/i.test(label)?'gender':/ehliyet|sürücü/i.test(label)?'driving':'info';
  const decorateHeading = (node, heading) => { node.classList.add('kp-icon-heading'); const icon=el('span',null,'kp-icon'); icon.append(iconSvg(iconKind(heading))); node.append(icon); };
  const date = value => {
    if (!value) return 'Belirtilmemiş';
    const raw=String(value).trim();
    let match=raw.match(/^(\d{1,2})[./-](\d{1,2})[./-](\d{4})$/);
    let d;
    if(match) d=new Date(Number(match[3]),Number(match[2])-1,Number(match[1]),12);
    else {
      match=raw.match(/^(\d{4})-(\d{1,2})-(\d{1,2})/);
      if(match) d=new Date(Number(match[1]),Number(match[2])-1,Number(match[3]),12);
      else d=new Date(raw.slice(0,10)+'T12:00:00+03:00');
    }
    return Number.isNaN(d.getTime())?'Belirtilmemiş':d.toLocaleDateString('tr-TR');
  };
  const fieldLabels = {
    position:'Pozisyon', positions:'Pozisyonlar', title:'Başlık', institution:'Kurum',
    kpss_min_score:'Asgari KPSS puanı', min_kpss_score:'Asgari KPSS puanı',
    minimum_kpss_score:'Asgari KPSS puanı', kpss_score_types:'KPSS puan türü',
    kpss_score_type:'KPSS puan türü', education_levels:'Öğrenim düzeyi',
    education_level:'Öğrenim düzeyi', department:'Mezuniyet alanı / bölümü',
    departments:'Mezuniyet alanı / bölümleri', vacancy_count:'Kontenjan',
    city:'Görev yeri', recruitment_type:'Alım türü', age_min:'En az yaş',
    age_max:'En fazla yaş', application_start_date:'Başvuru başlangıcı',
    application_end_date:'Son başvuru tarihi', required_documents:'Gerekli belgeler',
    special_conditions:'Özel şartlar', description:'Açıklama', work_type:'Çalışma şekli'
  };
  const humanizeKey = key => fieldLabels[String(key).toLocaleLowerCase('en-US')]
    || String(key).replace(/_/g, ' ').replace(/\b\w/g, c => c.toLocaleUpperCase('tr-TR'));
  const displayValue = value => {
    if (value == null || value === '') return '';
    if (Array.isArray(value)) return value.map(displayValue).filter(Boolean).join(', ');
    if (typeof value === 'object') {
      return Object.entries(value).map(([key, part]) => {
        const text = displayValue(part);
        return text ? humanizeKey(key) + ': ' + text : '';
      }).filter(Boolean).join(' · ');
    }
    return String(value).replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, ' ')
      .replace(/<[^>]+>/g, ' ').replace(/&nbsp;|&#160;/gi, ' ')
      .replace(/\s+/g, ' ').trim();
  };
  const list = value => Array.isArray(value) ? [...new Set(value.map(displayValue).filter(Boolean))].join(', ') : displayValue(value);
  const safeHttps = value => {
    try { const u = new URL(String(value || '')); return u.protocol === 'https:' ? u.href : ''; }
    catch (_) { return ''; }
  };
  const officialInstitutionUrl = value => {
    const url = safeHttps(value);
    if (!url) return '';
    try {
      const host = new URL(url).hostname.toLowerCase().replace(/^www\\./, '');
      return ['gov.tr', 'edu.tr', 'bel.tr', 'k12.tr'].some(domain => host === domain || host.endsWith('.' + domain)) ? url : '';
    } catch (_) { return ''; }
  };
  function section(heading, content) {
    const wrap = el('details', null, 'dynamic-detail-section detail-content-card detail-accordion');
    const summary = el('summary', null, 'detail-accordion-summary');
    decorateHeading(summary, heading); summary.append(el('span', heading));
    wrap.append(summary);
    const body = el('div', null, 'detail-accordion-body');
    const values = cleanCardValues(content);
    if (values.length) {
      const ul = el('ul');
      values.forEach(value => { const text = displayValue(value); if (text) ul.append(el('li', text)); });
      body.append(ul);
    }
    wrap.append(body);
    root.append(wrap);
  }
  function cleanCardValues(content) {
    const values = (Array.isArray(content) ? content : [content]).map(displayValue).filter(Boolean)
      .filter(value => !/memurjet\s+forum|adaylar\s+ve\s+memurlar\s+soruyor|foruma\s+göz\s+at/i.test(value));
    const joined = values.join(' ').toLocaleLowerCase('tr-TR');
    const hasFilterChips = /\btümü\b/.test(joined) && /\d+\s+pozisyon\b/.test(joined);
    const filtered = values.filter(value => {
      const key = value.trim().toLocaleLowerCase('tr-TR');
      if (hasFilterChips && ['tümü','lisans','ortaöğretim','ön lisans'].includes(key)) return false;
      if (/^\d+\s+pozisyon(?:\s*[·•|/]\s*\d+)?$/i.test(key)) return false;
      if (/^aranan bölüm her pozisyonun altında yazılı[.!]?$/i.test(key)) return false;
      if (/^(?:kurum sitesinde başvur(?:\s+kurum sitesinde başvur)*|başvuru sayfasına git|başvuru sistemine git)(?:\s*[→→])?$/i.test(key)) return false;
      if (/^(?:tüm pozisyonları göster(?:\s*\(\d+\))?|yeni ilanları ilk sen gör|ilgilendiğin kadrolar için anlık bildirim al|uygulamayı indir|bildirimleri aç)[.!]?$/i.test(key)) return false;
      return true;
    });
    const seen = new Set();
    return filtered.filter(value => {
      const key = value.trim().replace(/\s+/g,' ').toLocaleLowerCase('tr-TR');
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
  }
  const isRoleTitle = value => /^(?:destek\s+personel(?:i|leri)|büro\s+personel(?:i|leri)|büro\s+görevlisi|koruma\s+ve\s+güvenlik\s+görevlisi|güvenlik\s+görevlisi|şoför|mühendis|mimar|tekniker|teknisyen|memur|uzman(?:\s+yardımcısı)?|öğretmen|hemşire|ebe|sağlık\s+personeli|işçi|hizmetli|aşçı|avukat|operatör|zabıta|itfaiye|akademik\s+personel)\b/i.test(String(value || '').trim()) || /\((?:şoför|sürücü|güvenlik|tekniker|teknisyen)[^)]*\)/i.test(String(value || ''));
  function sourceFactCard(heading, facts, labels, excludedKeys) {
    const ignored = new Set(excludedKeys || []);
    const rows = Object.entries(facts || {}).filter(([key, value]) =>
      !ignored.has(key) && value != null && value !== '' &&
      !(Array.isArray(value) && value.length === 0) &&
      !(typeof value === 'object' && !Array.isArray(value) && Object.keys(value).length === 0)
    ).map(([key, value]) => ({
      label: labels[key] || key.replace(/_/g, ' ').replace(/\b\w/g, c => c.toLocaleUpperCase('tr-TR')),
      value: displayValue(value)
    })).filter(row => row.value);
    const seen = new Set();
    const unique = rows.filter(row => {
      const key = (row.label + '|' + row.value).replace(/\s+/g, ' ').toLocaleLowerCase('tr-TR');
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
    if (!unique.length) return;
    const card = el('details', null, 'source-detail-card detail-content-card detail-accordion source-fact-card');
    const summary = el('summary', null, 'detail-accordion-summary');
    decorateHeading(summary, heading); summary.append(el('span', heading), el('span', unique.length + ' bilgi', 'detail-accordion-count'));
    card.append(summary);
    const body = el('div', null, 'detail-accordion-body');
    const grid = el('dl', null, 'source-detail-facts');
    unique.forEach(row => {
      const item = el('div', null, 'source-detail-fact');
      item.append(el('dt', row.label), el('dd', row.value));
      grid.append(item);
    });
    body.append(grid);
    card.append(body);
    root.append(card);
  }
  function cleanApplicationSteps(content) {
    const values = cleanCardValues(content);
    const seen = new Set();
    return values.filter(value => {
      const text = String(value || '').replace(/\s+/g, ' ').trim();
      const lower = text.toLocaleLowerCase('tr-TR');
      if (!text || text.length < 3) return false;
      // SEO/footer material and site navigation are never application instructions.
      if (/^(?:ilgili ilanlar|benzer ilanlar|güncelleme|kaynak|bilgileri nasıl hazırlıyoruz|paylaş|bu sayfada|yeni|atama|kpss|emeklilik|foruma göz at)\b/i.test(lower)) return false;
      if (/memurjet|forum açıldı|adaylar ve memurlar soruyor|geçmiş ilanları|iş ilanları$|personel alımı ve geçmiş ilanları/i.test(lower)) return false;
      // Keep only actionable application facts: dates, method, portal, contact details or application instructions.
      const actionable = /başvur|müracaat|e-devlet|kariyer kapısı|çevrim içi|çevrimiçi|online|internet adres|başlangıç|son başvuru|telefon|iletişim|\b0\s*\(?\d{3}\)?[\s-]*\d{3}|\b\d{1,2}\s+(?:ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık)\s+20\d{2}|\b\d{1,2}[./-]\d{1,2}[./-]20\d{2}/i.test(text);
      if (!actionable) return false;
      const key = lower.replace(/[.:;,]/g, '').replace(/\s+/g, ' ');
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
  }
  function sourceCard(heading, content, links) {
    const values = cleanCardValues(content);
    const validLinks = Array.isArray(links) ? links.map(link => ({
      label: String(link && link.label || heading),
      url: safeHttps(link && link.url)
    })).filter(link => link.url) : [];
    const seenLinkUrls = new Set();
    const uniqueLinks = validLinks.filter(link => { if (seenLinkUrls.has(link.url)) return false; seenLinkUrls.add(link.url); return true; });
    if (!String(heading || '').trim() || (!values.length && !validLinks.length)) return;
    const card = el('details', null, 'source-detail-card detail-content-card detail-accordion' + (heading === 'Başvuru öncesi aday kontrol listesi' ? ' candidate-checklist-card' : ''));
    const summary = el('summary', null, 'detail-accordion-summary');
    const total = values.length + uniqueLinks.length;
    decorateHeading(summary, heading); summary.append(el('span', heading), el('span', total + ' bilgi', 'detail-accordion-count'));
    card.append(summary);
    const body = el('div', null, 'detail-accordion-body');
    if (values.length) {
      const ul = el('ul');
      const dateCard = /başvuru.*tarih|tarih.*başvuru/i.test(String(heading || ''));
      if (dateCard && values.length === 1 && /\d{1,2}[./-]\d{1,2}[./-]20\d{2}|20\d{2}[./-]\d{1,2}[./-]\d{1,2}/.test(values[0])) {
        const pair = el('li', null, 'source-detail-pair');
        pair.append(el('strong', heading), el('span', values[0]));
        ul.append(pair);
      }
      const positionConditions = /pozisyon|kadro|aranan\s+bölüm/i.test(String(heading || ''));
      for (let i = 0; i < values.length && !(dateCard && values.length === 1 && ul.childElementCount); i++) {
        const value = values[i];
        const cleaned = value.replace(/^[\s–—-]+/, '').trim();
        const inlineDeadline = cleaned.match(/^(son başvuru(?: tarihi)?|başvuru bitiş tarihi|başvuru(?: başlangıç)? tarihi|başvuru başlangıcı|başlangıç tarihi)\s*[:：-]\s*(.+)$/i);
        const isDeadlineLabel = /^(?:son başvuru(?: tarihi)?|başvuru bitiş tarihi|başvuru(?: başlangıç)? tarihi|başvuru başlangıcı|başlangıç tarihi)$/i.test(cleaned);
        if (inlineDeadline || (isDeadlineLabel && values[i + 1] && !/^(?:son başvuru|başvuru|başlangıç)/i.test(String(values[i + 1]).trim()))) {
          const pair = el('li', null, 'source-detail-pair');
          const label = inlineDeadline ? inlineDeadline[1] : cleaned;
          const deadlineValue = inlineDeadline ? inlineDeadline[2] : values[i + 1].replace(/^[\s–—-]+/, '').trim();
          pair.append(el('strong', label), el('span', deadlineValue));
          ul.append(pair);
          if (!inlineDeadline) i++;
        } else if (positionConditions && (i === 0 || isRoleTitle(cleaned))) {
          const group = el('li', null, 'source-role-group');
          group.append(el('strong', cleaned, 'source-role-title'));
          while (i + 1 < values.length && !isRoleTitle(values[i + 1].replace(/^[\s–—-]+/, '').trim())) {
            const condition = values[++i].replace(/^[\s–—-]+/, '').trim();
            if (condition) group.append(el('p', condition, 'source-role-condition'));
          }
          ul.append(group);
        } else {
          ul.append(el('li', value));
        }
      }
      body.append(ul);
    }
    if (uniqueLinks.length) {
      const ul = el('ul', null, 'source-detail-link-list');
      uniqueLinks.forEach(link => {
        const li = el('li');
        const a = el('a', link.label || 'Bağlantıyı aç');
        a.href = link.url; a.target = '_blank'; a.rel = 'noopener noreferrer';
        li.append(a); ul.append(li);
      });
      body.append(ul);
    }
    card.append(body);
    root.append(card);
  }
  function renderEditorialArticle(rawArticle) {
    let data = rawArticle;
    if (typeof data === 'string') {
      try { data = JSON.parse(data); } catch (_) { return null; }
    }
    if (!data || typeof data !== 'object' || !Array.isArray(data.sections) || !data.intro) return null;
    // The old 100-item pool is generic boilerplate, not a source-verified listing analysis.
    // Never present it as an original article; fall back to the listing-specific candidate guide.
    if (Number(data.editorial_pool_slot) > 0) return null;
    const expected = [
      'Alım yapılacak kadro ve görev yeri',
      'Başvuru şartları ve adaylarda aranan nitelikler',
      'Başvuru tarihleri ve başvuru yöntemi',
      'Adaylar için değerlendirme notu'
    ];
    if (data.sections.length !== expected.length ||
        data.sections.some((section, index) => !section || section.heading !== expected[index] ||
          !Array.isArray(section.paragraphs) || section.paragraphs.length < 2)) return null;
    const article = document.createElement('article');
    article.className = 'listing-seo-article';
    article.append(el('p', String(data.intro)));
    data.sections.forEach(section => {
      const heading = el('h3', section.heading);
      article.append(heading);
      section.paragraphs.forEach(paragraph => article.append(el('p', String(paragraph))));
    });
    const disclaimer = String(data.disclaimer || '');
    if (disclaimer) {
      const note = el('p', disclaimer, 'listing-seo-disclaimer');
      article.append(note);
    }
    return article;
  }
  function candidateGuide(item,rules,sourceDetails,sourceFacts){
    const guide=el('section',null,'detail-editorial-card dynamic-candidate-guide');
    guide.append(el('div','KAMUPUSULA ADAY REHBERİ','detail-section-kicker'));
    guide.append(el('h2','Bu ilanı kolayca anlayın'));
    const institution=String(item.institution||'').trim();
    const intro=[institution&&!/^kurumlara göre$/i.test(institution)?institution:'İlgili kurum',item.title||'personel alımı',
      item.vacancy_count?' · '+list(item.vacancy_count)+' kişilik alım':'',item.city?' · '+list(item.city):''].join('');
    guide.append(el('p',intro+'. Bu rehber, ilanda kayıtlı bilgileri daha kolay değerlendirmeniz için hazırlanmıştır.'));
    guide.append(el('h3','Kimler başvurabilir?'));
    const conditions=[];
    const education=rules.education_levels||rules.education_level||sourceFacts.education_levels;
    const departments=rules.departments||rules.department||sourceFacts.departments;
    const scores=rules.kpss_score_types||rules.kpss_score_type||sourceFacts.kpss_score_types||sourceFacts.kpss_score_type;
    const min=rules.kpss_min_score||rules.min_kpss_score||rules.minimum_kpss_score||sourceFacts.kpss_min_score;
    if(education)conditions.push('Öğrenim şartı: '+list(education)+'.');
    if(departments)conditions.push('Bölüm/program şartı: '+list(departments)+'.');
    if(scores)conditions.push('KPSS puan türü: '+list(scores)+'.');
    if(min)conditions.push('Asgari KPSS puanı: '+list(min)+'.');
    if(!conditions.length)conditions.push('Öğrenim, bölüm ve KPSS koşulları kadroya göre değişebilir. Başvuracağınız pozisyonun özel şartlarını resmî duyurudan kontrol edin.');
    conditions.forEach(value=>guide.append(el('p',value)));
    guide.append(el('h3','Başvuru tarihleri ve yöntemi'));
    const start=sourceFacts.application_start_date||item.application_start_date;
    const end=sourceFacts.application_end_date||item.application_end_date||item.deadline;
    if(start)guide.append(el('p','Başvurular '+date(start)+' tarihinde başlıyor.'));
    if(end)guide.append(el('p','Son başvuru tarihi: '+date(end)+'.'));
    if(!start&&!end)guide.append(el('p','Başvuru tarihleri bu kayıtta net olarak bulunmuyor; resmî duyurudan kontrol edin.'));
    const appLinks=Array.isArray(sourceDetails.application_links)?sourceDetails.application_links:[];
    const appUrl=appLinks.map(link=>officialInstitutionUrl(link&&link.url)).find(Boolean)||officialInstitutionUrl(item.application_method);
    if(appUrl)guide.append(el('p','Başvuru işlemini kurumun başvuru sisteminden tamamlayın. Başvuru sonunda oluşan onay veya başvuru numarasını saklayın.'));
    else guide.append(el('p','Başvuru kanalını ve başvuru adımlarını resmî duyurudan doğrulayın.'));
    guide.append(el('h3','Başvurmadan önce kontrol edin'));
    [
      'Mezuniyet ve bölümünüzün başvuracağınız kadronun şartlarıyla uyuştuğunu doğrulayın.',
      'KPSS puan türü, puan yılı ve varsa asgari puan koşulunu kontrol edin.',
      'İstenen belgeleri hazırlayın ve başvurunuzun tamamlandığını gösteren onayı saklayın.',
      'Son başvuru tarihini ve varsa saat sınırını kurumun resmî sayfasından yeniden kontrol edin.'
    ].forEach(value=>guide.append(el('p',value)));
    guide.append(el('p','Bu açıklama yardımcı rehberdir; resmî ilan şartlarının yerine geçmez. Kadroya özel koşullar ve güncel bilgiler için kurumun resmî duyurusu esastır.','listing-seo-disclaimer'));
    return guide;
  }
  function minimumKpssFromNotice(item){
    const raw=[item.ai_readable_content,item.requirements,item.application_method,item.description]
      .filter(Boolean).join('\n').replace(/<[^>]+>/g,' ').replace(/\s+/g,' ');
    const patterns=[
      /KPSS[^.\n;]{0,180}?(?:en az|asgari|taban|minimum)\s*[:：]?\s*(\d{2,3}(?:[,.]\d+)?)/gi,
      /(?:en az|asgari|taban|minimum)\s*[:：]?\s*(\d{2,3}(?:[,.]\d+)?)\s*(?:KPSS|puan)/gi,
      /KPSS[^.\n;]{0,180}?(\d{2,3}(?:[,.]\d+)?)\s*(?:puan(?:ı|inin|ının|indan|ından)?\s*)?(?:ve üzeri|ve yukarısı|ve üstü|olması|olmak|altında olmamak)/gi,
      /(\d{2,3}(?:[,.]\d+)?)\s*puan(?:ı|indan|ından)?\s*(?:ve üzeri|ve yukarısı|ve üstü|altında olmamak|az olmamak)/gi
    ];
    for(const pattern of patterns){
      for(const match of raw.matchAll(pattern)){
        const score=Number(String(match[1]).replace(',','.'));
        if(!Number.isFinite(score)||score<0||score>100)continue;
        const left=Math.max(raw.lastIndexOf('.',match.index),raw.lastIndexOf('!',match.index),
          raw.lastIndexOf('?',match.index),raw.lastIndexOf('\n',match.index),raw.lastIndexOf(';',match.index))+1;
        const stops=['.','!','?','\n',';'].map(mark=>raw.indexOf(mark,match.index+match[0].length)).filter(pos=>pos>=0);
        const right=stops.length?Math.min(...stops):raw.length;
        const context=raw.slice(left,right).toLocaleLowerCase('tr-TR')
          .normalize('NFKD').replace(/[\u0300-\u036f]/g,'').replace(/ı/g,'i');
        if(context.includes('ortalama')&&(context.includes('sinav')||context.includes('aritmetik')))continue;
        return 'En az '+String(score);
      }
    }
    return '';
  }
  async function load() {
    if ((!id || !/^\d+$/.test(id)) && !queryTokens.length) {
      root.textContent = 'İlan numarası veya ilan arama ifadesi bulunamadı. Güncel ilanlara dönerek tekrar deneyin.';
      return;
    }
    root.textContent = 'İlan bilgileri alınıyor…';
    try {
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 20000);
      let item;
      try {
        // KamuPusula API'sinin herkese açık sözleşmesi /listings koleksiyonudur.
        // Tekil /listings/{id} yolu her dağıtımda bulunmayabildiğinden aynı
        // koleksiyondan ilanı bul; böylece detay sayfası boşta kalmaz.
        const response = await fetch(api + '/listings?limit=500', {
          cache: 'no-store',
          signal: controller.signal,
          headers: { Accept: 'application/json' }
        });
        if (!response.ok) throw new Error('İlan servisi HTTP ' + response.status + ' yanıtı verdi.');
        const payload = await response.json();
        const records = Array.isArray(payload) ? payload
          : (Array.isArray(payload.items) ? payload.items
          : (Array.isArray(payload.results) ? payload.results : []));
        item = id && /^\d+$/.test(id)
          ? records.find(record => String(record && record.id) === String(id))
          : records.find(record => {
              const titleKey = normalizeQuery(record && record.title);
              return queryTokens.every(token => titleKey.includes(token));
            });
        if (!item) throw new Error('Aradığınız ilan listede bulunamadı. Güncel ilanlar sayfasından yeniden deneyin.');
      } finally {
        clearTimeout(timeout);
      }
      const rules = item.eligibility_rules && typeof item.eligibility_rules === 'object' ? item.eligibility_rules : {};
      const sourceDetails = item.source_details && typeof item.source_details === 'object' ? item.source_details : {};
      const sourceFacts = sourceDetails.facts && typeof sourceDetails.facts === 'object' ? sourceDetails.facts : {};
      const name = item.title || 'Kamu personel alımı';
      if (title) title.textContent = name;
      document.title = name + ' | KamuPusula';
      if (subtitle) subtitle.textContent = [item.institution, item.city].filter(value => value && !/^kurumlara göre$/i.test(String(value).trim())).join(' · ');
      root.replaceChildren();
      document.body.classList.add('kp-detail-page');
      const style = document.createElement('style');
      style.id = 'kp-detail-design';
      style.textContent = `
        .kp-detail-emblem{position:absolute;z-index:1;right:26px;bottom:22px;width:88px;height:88px;border:5px solid #fff;border-radius:50%;display:grid;place-items:center;color:#fff;font-size:42px;background:#ffffff20;box-shadow:0 0 0 8px #ffffff20}\n        .kp-detail-hero{min-height:250px;background-image:linear-gradient(90deg,#102d68f5 0%,#1555b8dc 55%,#1555b844 100%),url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 700 300'%3E%3Cdefs%3E%3ClinearGradient id='g' x2='0' y2='1'%3E%3Cstop stop-color='%23dceaff'/%3E%3Cstop offset='1' stop-color='%2389b4e8'/%3E%3C/linearGradient%3E%3C/defs%3E%3Cpath fill='url(%23g)' d='M0 0h700v300H0z'/%3E%3Cpath fill='%23f3f7ff' d='M180 90h450v190H180z'/%3E%3Cpath fill='%2397b6dc' d='m160 90 245-65 245 65z'/%3E%3Cpath fill='%237d9fc9' d='M200 110h410v170H200z'/%3E%3Cg fill='%23dceaff'%3E%3Cpath d='M220 130h35v48h-35zm60 0h35v48h-35zm60 0h35v48h-35zm60 0h35v48h-35zm60 0h35v48h-35zm60 0h35v48h-35zM220 200h35v48h-35zm60 0h35v48h-35zm60 0h35v48h-35zm60 0h35v48h-35zm60 0h35v48h-35zm60 0h35v48h-35z'/%3E%3C/g%3E%3Cpath fill='%231b3e72' d='M0 265h700v35H0z'/%3E%3C/svg%3E");background-position:center;background-size:cover}
        .kp-icon-heading{display:flex;align-items:center;gap:11px}
        .kp-icon{display:inline-grid;place-items:center;flex:0 0 34px;width:34px;height:34px;border-radius:11px;background:#e9f0ff;color:#1555c5}
        .kp-icon svg{width:19px;height:19px}
        .detail-facts-modern .fact{position:relative;padding-left:54px;min-height:74px}
        .detail-facts-modern .fact:before{content:"";position:absolute;left:13px;top:17px;width:30px;height:30px;border-radius:50%;background:#e0ebff}
        .detail-facts-modern .fact:after{content:"";position:absolute;left:22px;top:26px;width:12px;height:12px;border:2px solid #1a58c7;border-radius:3px}
        .kp-detail-tabs{display:flex;gap:8px;overflow-x:auto;padding:3px 2px 9px;scrollbar-width:none}
        .kp-detail-tabs a{white-space:nowrap;text-decoration:none;border-radius:30px;padding:11px 16px;background:#e9eefb;color:#162d68;font-size:13px;font-weight:800}
        .kp-detail-tabs a:first-child{background:#1453c5;color:#fff}
        .kp-detail-summary{display:flex;align-items:flex-start;gap:15px;background:linear-gradient(100deg,#fff,#f0f5ff);border:1px solid #dfe8ff;border-radius:18px;padding:18px 20px}
        .kp-detail-summary-icon{display:grid;place-items:center;flex:0 0 44px;height:44px;border-radius:15px;background:#e5efff;color:#1656c5}
        .kp-detail-summary-icon svg{width:25px;height:25px}
        .kp-detail-summary h2{margin:0 0 7px;font-size:18px;color:#10265e}
        .kp-detail-summary p{margin:0;color:#354568;line-height:1.7;font-size:14px}
        body.kp-detail-page{background:#f5f7ff;color:#101d50}
        body.kp-detail-page .page-hero{display:none}
        body.kp-detail-page main.container{max-width:1180px;padding:18px 22px 56px}
        body.kp-detail-page #dynamic-detail{background:transparent;border:0;box-shadow:none;padding:0;display:grid;grid-template-columns:minmax(0,1fr);gap:16px}
        .kp-detail-hero{position:relative;overflow:hidden;border-radius:24px;padding:28px 30px;color:#fff;background:linear-gradient(112deg,#102d68 0%,#1555b8 58%,#79a9ed 100%);box-shadow:0 12px 30px #174a9a24}
        .kp-detail-hero:after{content:"";position:absolute;width:360px;height:360px;border-radius:50%;right:-90px;top:-170px;border:1px solid #ffffff35;box-shadow:0 0 0 35px #ffffff0d,0 0 0 75px #ffffff0a}
        .kp-detail-hero-content{position:relative;z-index:1;max-width:850px}
        .kp-detail-status{display:inline-flex;align-items:center;gap:7px;border-radius:30px;background:#c9f8df;color:#087747;padding:7px 12px;font-size:12px;font-weight:850;margin-bottom:12px}
        .kp-detail-hero h1{font-size:clamp(25px,4vw,39px);line-height:1.13;letter-spacing:-1px;margin:0 0 10px;color:#fff}
        .kp-detail-hero p{color:#e6efff;font-size:14px;line-height:1.65;margin:0 0 17px;max-width:760px}
        .kp-detail-tags{display:flex;flex-wrap:wrap;gap:8px}
        .kp-detail-tags span{display:inline-flex;padding:8px 12px;border:1px solid #ffffff38;background:#ffffff18;border-radius:30px;font-size:12px;font-weight:750;color:#fff}
        .detail-overview{background:#fff;border:1px solid #e1e8fb;border-radius:20px;padding:18px 20px;box-shadow:0 5px 18px #18366b0a}
        .detail-overview>.detail-section-kicker,.detail-overview>h2{display:none}
        .detail-facts-modern{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:0}
        .detail-facts-modern .fact{background:#f2f6ff;border:1px solid #e4ebfc;border-radius:14px;padding:14px;min-width:0}
        .detail-facts-modern .fact span{font-size:10px;letter-spacing:.25px;text-transform:none;color:#4c5f91}
        .detail-facts-modern .fact strong{font-size:14px;line-height:1.4;color:#101d50;overflow-wrap:anywhere}
        .detail-overview-application{margin-top:14px}
        .dynamic-detail-section,.source-detail-card,.detail-editorial-card{background:#fff;border:1px solid #e1e8fb;border-radius:18px;padding:19px 21px;box-shadow:0 5px 18px #18366b09;min-width:0}
        .dynamic-detail-section h2,.source-detail-card summary,.detail-editorial-card h2{font-size:18px;font-weight:850;color:#101d50;margin:0 0 12px;line-height:1.35}
        .detail-accordion{padding:0;overflow:hidden}
        .detail-accordion-summary{display:flex;align-items:center;justify-content:space-between;gap:12px;cursor:pointer;list-style:none;padding:17px 19px;color:#101d50;font-weight:850}
        .detail-accordion-summary::-webkit-details-marker{display:none}
        .detail-accordion-summary:after{content:"⌄";font-size:20px;color:#1c5ac1}
        .detail-accordion[open]>.detail-accordion-summary{border-bottom:1px solid #e9eef9}
        .detail-accordion-body{padding:16px 20px 20px;color:#25365f;font-size:14px;line-height:1.75;overflow-wrap:anywhere}
        .detail-accordion-body ul{margin:0;padding-left:20px}
        .detail-accordion-body li{padding:3px 0;line-height:1.7}
        .source-detail-facts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:0}
        .source-detail-fact{background:#f5f7fd;border-radius:12px;padding:12px;min-width:0}
        .source-detail-fact dt{font-size:11px;color:#60719b;margin-bottom:4px}
        .source-detail-fact dd{margin:0;font-size:13px;font-weight:750;color:#142653;overflow-wrap:anywhere}
        .detail-editorial-card{background:linear-gradient(135deg,#f1f5ff,#f7f2ff);border-color:#e1ddff}
        .detail-editorial-card p,.dynamic-detail-section p{font-size:14px;line-height:1.75;color:#354568;overflow-wrap:anywhere}
        .detail-section-kicker{font-size:10px;letter-spacing:1px;font-weight:900;color:#2463c5;margin-bottom:7px}
        .detail-back-link{display:inline-flex;padding:10px 14px;border-radius:12px;background:#eaf0ff;color:#174caa;font-weight:800}
        .detail-load-error{background:#fff;border:1px solid #f2d5d5;border-radius:14px;padding:18px;color:#8a2525}
        .kp-detail-legal{background:#142f6d;color:#fff;border-radius:16px;padding:16px 19px;font-size:12px;line-height:1.6}
        .kp-detail-legal a{color:#fff;font-weight:850;text-decoration:underline}
        @media(max-width:760px){
          body.kp-detail-page main.container{padding:12px 14px 36px}
          .kp-detail-emblem{width:56px;height:56px;font-size:27px;right:16px;bottom:15px}\n          .kp-detail-hero{border-radius:20px;padding:23px 19px}
          .kp-detail-hero h1{font-size:27px}
          .kp-detail-hero p{font-size:13px}
          .detail-overview{padding:12px}
          .detail-facts-modern{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
          .detail-facts-modern .fact{padding:11px}
          .detail-facts-modern .fact strong{font-size:13px}
          .dynamic-detail-section,.source-detail-card,.detail-editorial-card{border-radius:16px;padding:15px}
          .detail-accordion-summary{padding:15px}
          .detail-accordion-body{padding:13px 15px 17px}
          .source-detail-facts{grid-template-columns:1fr}
        }
      `;
      if (!document.getElementById(style.id)) document.head.append(style);
      const hero = el('section', null, 'kp-detail-hero');
      const heroContent = el('div', null, 'kp-detail-hero-content');
      heroContent.append(el('span', '● İlan bilgileri', 'kp-detail-status'));
      heroContent.append(el('h1', name));
      const heroDescription = displayValue(item.description || item.ai_readable_content || '');
      if (heroDescription) heroContent.append(el('p', heroDescription));
      const tags = el('div', null, 'kp-detail-tags');
      [item.recruitment_type, item.vacancy_count ? list(item.vacancy_count) + ' kontenjan' : '', item.city,
        list(rules.kpss_score_types || rules.kpss_score_type || sourceFacts.kpss_score_types || sourceFacts.kpss_score_type)]
        .filter(Boolean).forEach(value => tags.append(el('span', value)));
      if (tags.childElementCount) heroContent.append(tags);
      hero.append(heroContent);
      root.append(hero);
      const facts = [
        ['Kurum', /^kurumlara göre$/i.test(String(item.institution||'').trim()) ? '' : item.institution], ['Şehir', item.city], ['Alım türü', item.recruitment_type],
        ['Kontenjan', item.vacancy_count], ['Duyuru tarihi', item.announcement_start_date ? date(item.announcement_start_date) : ''],
        ['Başvuru başlangıcı', (sourceFacts.application_start_date || item.application_start_date) ? date(sourceFacts.application_start_date || item.application_start_date) : ''],
        ['Son başvuru', (sourceFacts.application_end_date || item.application_end_date || item.deadline) ? date(sourceFacts.application_end_date || item.application_end_date || item.deadline) : ''],
        ['Öğrenim düzeyi', list(rules.education_levels || rules.education_level || sourceFacts.education_levels)],
        ['Bölüm', list(rules.departments || rules.department || sourceFacts.departments)], ['KPSS puan türü', list(rules.kpss_score_types || rules.kpss_score_type || sourceFacts.kpss_score_types || sourceFacts.kpss_score_type)],
        ['Asgari KPSS puanı', minimumKpssFromNotice(item) || rules.kpss_min_score || rules.min_kpss_score || rules.minimum_kpss_score || sourceFacts.kpss_min_score], ['KPSS yılı', rules.kpss_year || sourceFacts.kpss_year],
        ['Yaş şartı', rules.age_min || rules.age_max ? (rules.age_min || '—') + ' - ' + (rules.age_max || '—') : ''],
        ['İkamet şartı', rules.residency_requirement], ['Cinsiyet', rules.gender],
        ['Ehliyet', list(rules.driving_license)]
      ];
      const grid = el('div', null, 'detail-facts detail-facts-modern');
      facts.forEach(([label, value]) => {
        if (value == null || value === '' || /^kurum bilgisi ilan detayında doğrulanacak$/i.test(String(value)) || /^belirtilmemiş$/i.test(String(value))) return;
        const fact = el('div', null, 'fact');
        const icon = el('span', null, 'kp-fact-icon');
        icon.append(iconSvg(factIconKind(label)));
        fact.append(icon, el('span', label, 'fact-label'), el('strong', value == null || value === '' ? 'Belirtilmemiş' : value));
        grid.append(fact);
      });
      if (grid.childElementCount) {
        const factsWrap = el('section', null, 'detail-overview');
        factsWrap.append(el('div', 'İLANIN ÖNE ÇIKAN BİLGİLERİ', 'detail-section-kicker'));
        factsWrap.append(el('h2', 'İlan özeti'));
        factsWrap.append(grid);
        const applicationLinks = Array.isArray(sourceDetails.application_links) ? sourceDetails.application_links : [];
        const primaryApplicationUrl = applicationLinks.map(link => officialInstitutionUrl(link && link.url)).find(Boolean) || officialInstitutionUrl(item.application_method);
        if (primaryApplicationUrl) {
          const action = el('div', null, 'detail-overview-application');
          const link = el('a', 'Başvuru yap →', 'button-primary');
          link.href = primaryApplicationUrl;
          link.target = '_blank';
          link.rel = 'noopener noreferrer';
          action.append(link);
          factsWrap.append(action);
        }
        root.append(factsWrap);
      }
      const editorialArticle = item.editorial_article_status === 'ready'
        ? renderEditorialArticle(item.editorial_article) : null;
      if (editorialArticle) {
        const descriptionSection = el('section', null, 'dynamic-detail-section');
        descriptionSection.classList.add('detail-editorial-card');
        descriptionSection.append(el('div', 'KAMUPUSULA ÖZGÜN İLAN ANALİZİ', 'detail-section-kicker'));
        descriptionSection.append(el('h2', 'İlan özeti ve başvuru rehberi'));
        descriptionSection.append(editorialArticle);
        root.append(descriptionSection);
      } else {
        root.append(candidateGuide(item,rules,sourceDetails,sourceFacts));
      }
      if (rules.special_conditions) section('Özel şartlar', rules.special_conditions);
      if (rules.required_documents) section('Gerekli belgeler', rules.required_documents);
      if (rules.position_details) section('Pozisyonlara göre şartlar', rules.position_details);
      const sourceSections = Array.isArray(sourceDetails.sections) ? sourceDetails.sections : [];
      const hasPositionCard = sourceSections.some(s => /pozisyon|kadro/i.test(String(s && s.title || '')));
      if (Array.isArray(item.positions) && item.positions.length && !hasPositionCard) section('Pozisyonlar', item.positions);

      const editorialChecklist = Array.isArray(sourceDetails.candidate_checklist) ? sourceDetails.candidate_checklist : [];
      sourceCard('Başvuru öncesi aday kontrol listesi', editorialChecklist);
      if (item.requirements) sourceCard('Başvuru şartları', item.requirements);
      const extraFacts = sourceFacts;
      const factLabels = {kpss:'KPSS bilgileri',kpss_score_type:'KPSS puan türü',kpss_score_types:'KPSS puan türleri',kpss_min_score:'Asgari KPSS puanı',kpss_year:'KPSS yılı',work_type:'Çalışma şekli',vacancy_count:'Kontenjan',city:'Çalışma yeri',recruitment_type:'İstihdam türü'};
      sourceFactCard('Ek ilan bilgileri', extraFacts, factLabels, ['vacancy_count','city','recruitment_type','application_start_date','application_end_date']);
      sourceSections.forEach(s => {
        const title = String(s && s.title || '').trim();
        if (!title || /pdf|resm[iî] belge/i.test(title) || /^aranan bölüm her pozisyonun altında yazılı[.!]?$/i.test(title)) return;
        const sectionContent = s.content ?? s.text ?? s.paragraphs ?? s.items ?? [];
        const isApplicationSection = /nasıl\s+başvurulur|başvuru\s+(?:yöntemi|şekli|adresi|bilgileri)/i.test(title);
        sourceCard(title, isApplicationSection ? cleanApplicationSteps(sectionContent) : sectionContent);
      });
      const applicationUrls = new Set((Array.isArray(sourceDetails.application_links) ? sourceDetails.application_links : []).map(link => officialInstitutionUrl(link && link.url)).filter(Boolean));
      const otherOfficialLinks = (Array.isArray(sourceDetails.official_links) ? sourceDetails.official_links : []).filter(link => officialInstitutionUrl(link && link.url) && !applicationUrls.has(officialInstitutionUrl(link && link.url)));
      sourceCard('Kurum ve duyuru bağlantıları', [], otherOfficialLinks);
      if (item.ai_readable_content && !sourceSections.length && !item.requirements) sourceCard('Kaynak ilanın tam metni', item.ai_readable_content);
      const applicationText = displayValue(item.application_method);
      const application = officialInstitutionUrl(item.application_method);
      if (applicationText && !application && !sourceSections.some(s => /başvur/i.test(String(s && s.title || '')))) {
        sourceCard('Başvuru yöntemi', applicationText);
      }
      if (application && !(Array.isArray(sourceDetails.application_links) && sourceDetails.application_links.length)) {
        const applicationSection = el('section', null, 'dynamic-detail-section');
        applicationSection.append(el('h2', 'Başvuru'));
        const a = el('a', 'Başvuru sistemine git →', 'button-primary');
        a.href = application; a.target = '_blank'; a.rel = 'noopener noreferrer';
        applicationSection.append(a);
        root.append(applicationSection);
      }
      const tabDefs = [
        ['Genel Bilgiler', '.detail-overview'], ['Kadrolar', '[data-kp-section="positions"]'],
        ['Şartlar', '[data-kp-section="conditions"]'], ['Başvuru', '[data-kp-section="apply"]'], ['Kaynaklar', '[data-kp-section="links"]']
      ];
      root.querySelectorAll('.source-detail-card,.dynamic-detail-section').forEach(card => {
        const h=card.querySelector('summary span:nth-of-type(2), h2');
        if(!h) return;
        const k=iconKind(h.textContent);
        card.dataset.kpSection = k==='positions'?'positions':k==='conditions'?'conditions':k==='apply'?'apply':k==='links'?'links':'other';
      });
      const tabs=el('nav',null,'kp-detail-tabs');
      tabDefs.forEach(([label,selector],index)=>{
        if(index>0&&!root.querySelector(selector)) return;
        const a=el('a',label); a.href=selector; a.addEventListener('click',event=>{
          const target=root.querySelector(selector); if(target){event.preventDefault();target.scrollIntoView({behavior:'smooth',block:'start'});}
        }); tabs.append(a);
      });
      const overview=root.querySelector('.detail-overview');
      if(overview) overview.insertAdjacentElement('beforebegin',tabs); else root.insertBefore(tabs,root.children[1]||null);
      const summaryText=displayValue(item.description || item.ai_readable_content || '');
      if(summaryText){
        const summaryCard=el('section',null,'kp-detail-summary');
        const summaryIcon=el('div',null,'kp-detail-summary-icon'); summaryIcon.append(iconSvg('info'));
        const summaryCopy=el('div'); summaryCopy.append(el('h2','İlan Özeti'),el('p',summaryText));
        summaryCard.append(summaryIcon,summaryCopy);
        if(overview) overview.insertAdjacentElement('beforebegin',summaryCard);
        else tabs.insertAdjacentElement('afterend',summaryCard);
      }
      const back = el('a', '← Güncel ilanlara dön', 'text-link detail-back-link');
      back.href = '/ilanlar/'; root.append(back);
    } catch (error) {
      const message = error && error.name === 'AbortError'
        ? 'İlan servisi 15 saniye içinde yanıt vermedi. Bağlantıyı kontrol edip yeniden deneyin.'
        : (error.message || 'İlan bilgileri yüklenemedi.');
      root.replaceChildren();
      const p = el('p', message);
      p.className = 'detail-load-error';
      const retry = el('button', 'Yeniden dene', 'button-primary');
      retry.type = 'button';
      retry.addEventListener('click', load);
      root.append(p, retry);
    }
  }
  load();
})();