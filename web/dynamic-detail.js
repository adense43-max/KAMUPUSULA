(() => {
  const script = document.currentScript;
  const api = script && script.dataset.api;
  const root = document.getElementById('dynamic-detail');
  const title = document.getElementById('dynamic-title') || document.querySelector('.page-hero h1');
  const subtitle = document.getElementById('dynamic-subtitle') || document.querySelector('.page-hero p');
  if (!api || !root) return;
  root.classList.add('dynamic-detail-content');
  root.setAttribute('aria-live', 'polite');

  const params = new URLSearchParams(location.search);
  const id = params.get('id');
  const el = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text != null) node.textContent = String(text);
    if (className) node.className = className;
    return node;
  };
  const date = value => {
    if (!value) return 'Belirtilmemiş';
    const d = new Date(String(value).slice(0, 10) + 'T12:00:00+03:00');
    return Number.isNaN(d.getTime()) ? 'Belirtilmemiş' : d.toLocaleDateString('tr-TR');
  };
  const displayValue = value => {
    if (value == null || value === '') return '';
    if (Array.isArray(value)) return value.map(displayValue).filter(Boolean).join(', ');
    if (typeof value === 'object') {
      return Object.entries(value).filter(([, part]) => part != null && part !== '').map(([key, part]) => key.replace(/_/g, ' ') + ': ' + displayValue(part)).join(' · ');
    }
    return String(value).trim();
  };
  const list = value => Array.isArray(value) ? [...new Set(value.map(displayValue).filter(Boolean))].join(', ') : displayValue(value);
  const safeHttps = value => {
    try { const u = new URL(String(value || '')); return u.protocol === 'https:' ? u.href : ''; }
    catch (_) { return ''; }
  };
  function section(heading, content) {
    const wrap = el('details', null, 'dynamic-detail-section detail-content-card detail-accordion');
    const summary = el('summary', null, 'detail-accordion-summary');
    summary.append(el('span', heading));
    wrap.append(summary);
    const body = el('div', null, 'detail-accordion-body');
    if (Array.isArray(content)) {
      const ul = el('ul');
      cleanCardValues(content).forEach(value => { const text = displayValue(value); if (text) ul.append(el('li', text)); });
      body.append(ul);
    } else if (content) {
      body.append(el('p', content));
    }
    wrap.append(body);
    root.append(wrap);
  }
  function cleanCardValues(content) {
    const values = (Array.isArray(content) ? content : [content]).map(displayValue).filter(Boolean);
    const joined = values.join(' ').toLocaleLowerCase('tr-TR');
    const hasFilterChips = /\btümü\b/.test(joined) && /\d+\s+pozisyon\b/.test(joined);
    const filtered = values.filter(value => {
      const key = value.trim().toLocaleLowerCase('tr-TR');
      if (hasFilterChips && ['tümü','lisans','ortaöğretim','ön lisans'].includes(key)) return false;
      if (/^\d+\s+pozisyon(?:\s*[·•|/]\s*\d+)?$/i.test(key)) return false;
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
    summary.append(el('span', heading), el('span', unique.length + ' bilgi', 'detail-accordion-count'));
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
  function sourceCard(heading, content, links) {
    const values = cleanCardValues(content);
    const validLinks = Array.isArray(links) ? links.map(link => ({
      label: String(link && link.label || heading),
      url: safeHttps(link && link.url)
    })).filter(link => link.url) : [];
    if (!String(heading || '').trim() || (!values.length && !validLinks.length)) return;
    const card = el('details', null, 'source-detail-card detail-content-card detail-accordion' + (heading === 'Başvuru öncesi aday kontrol listesi' ? ' candidate-checklist-card' : ''));
    const summary = el('summary', null, 'detail-accordion-summary');
    const total = values.length + validLinks.length;
    summary.append(el('span', heading), el('span', total + ' bilgi', 'detail-accordion-count'));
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
    if (validLinks.length) {
      const ul = el('ul', null, 'source-detail-link-list');
      validLinks.forEach(link => {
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
  function buildEditorialArticle(item, rules, sourceFacts, sourceSections) {
    const clean = value => list(value).replace(/\s+/g, ' ').trim();
    const institution = clean(item.institution) || 'İlanı yayımlayan kurum';
    const titleText = clean(item.title) || 'Kamu personel alımı';
    const city = clean(item.city);
    const quota = item.vacancy_count ? Number(item.vacancy_count).toLocaleString('tr-TR') + ' kişilik' : '';
    const rolePattern = /^(?:destek\s+personel(?:i|leri)|mühendis|mimar|tekniker|teknisyen|memur|uzman(?:\s+yardımcısı)?|şoför|aşçı|hemşire|ebe|öğretmen|avukat|operatör|zabıta|itfaiye|koruma\s+ve\s+güvenlik\s+görevlisi|büro\s+personel(?:i|leri)|işçi|hizmetli)(?:\b|\s*\()/i;
    const positions = Array.isArray(item.positions) ? [...new Set(item.positions
      .map(p => typeof p === 'string' ? clean(p) : clean(p.position || p.title || p.name))
      .filter(value => value && rolePattern.test(value) && !/tüm pozisyonları göster|aranan bölüm|ünvan|kpss|öğrenim|cinsiyet|kontenjan/i.test(value)))] : [];
    const education = clean(rules.education_levels || sourceFacts.education_levels || sourceFacts.education);
    const departments = clean(rules.departments || rules.department_requirement || sourceFacts.departments || sourceFacts.department);
    const scoreTypes = clean(rules.kpss_score_types || rules.kpss_score_type || sourceFacts.kpss_score_types || sourceFacts.kpss_score_type);
    const minScore = clean(rules.kpss_min_score || sourceFacts.kpss_min_score);
    const scoreYear = clean(rules.kpss_year || sourceFacts.kpss_year);
    const startValue = sourceFacts.application_start_date || item.application_start_date;
    const endValue = sourceFacts.application_end_date || item.application_end_date || item.deadline;
    const start = startValue ? date(startValue) : '';
    const end = endValue ? date(endValue) : '';
    const method = clean(item.application_method || sourceFacts.application_method);
    const age = rules.age_min || rules.age_max ? (rules.age_min || '—') + ' - ' + (rules.age_max || '—') : '';
    const special = clean(rules.special_conditions || sourceFacts.special_conditions);
    const documents = clean(rules.required_documents || sourceFacts.required_documents);
    // Raw source-section text is intentionally not used in editorial prose:
    // those cards may contain mixed labels, counters, chips and adjacent values.
    // They remain visible below as attributed, expandable source details.
    const facts = [];
    if (education) facts.push('Öğrenim düzeyi: ' + education + '.');
    if (departments) facts.push('Aranan bölüm veya mezuniyet alanları: ' + departments + '.');
    if (scoreTypes) facts.push('KPSS puan türü: ' + scoreTypes + '.');
    if (minScore) facts.push('Asgari KPSS puanı: ' + minScore + (scoreYear ? ' (' + scoreYear + ' yılı)' : '') + '.');
    if (age) facts.push('Yaş koşulu: ' + age + '.');
    if (special) facts.push('Pozisyona özel koşullar: ' + special + '.');
    if (documents) facts.push('İstenen belgeler: ' + documents + '.');
    const article = document.createElement('article');
    article.className = 'listing-seo-article';
    const intro = document.createElement('p');
    intro.textContent = institution + ' tarafından yayımlanan ' + titleText + ' duyurusu, kamu personel alımlarını takip eden adayların inceleyebileceği güncel ilanlardan biridir. ' +
      (city ? 'Alımın görev yeri ' + city + ' olarak belirtilmiştir. ' : '') +
      (quota ? 'Duyuruda toplam ' + quota + ' alım bilgisi bulunmaktadır. ' : '') +
      'Başvuru yapmayı düşünen adayların, ilan başlığının yanı sıra kadro dağılımını, öğrenim koşullarını ve başvuru takvimini birlikte değerlendirmesi gerekir.';
    article.append(intro);
    const addSection = (heading, text) => {
      if (!text) return;
      const h = document.createElement('h3'); h.textContent = heading; article.append(h);
      const p = document.createElement('p'); p.textContent = text; article.append(p);
    };
    const roleText = positions.length ? 'Kaynak kartlarında pozisyon unvanı olarak ayrıştırılabilen kadrolar: ' + positions.join('; ') + '. Bu liste yalnızca unvanları gösterir; kontenjan, öğrenim ve özel şartlar her kadro için ayrı kaynak bilgilerinden kontrol edilmelidir.' :
      'Pozisyon unvanları kaynak kartlarından güvenilir biçimde ayrıştırılamadığı için bu bölümde unvan tahmini yapılmamıştır. Kadro dağılımını aşağıdaki kaynak ilan kartlarından inceleyin.';
    addSection('Alım yapılacak kadro ve görev yeri', roleText);
    const requirementText = facts.length ? facts.join(' ') :
      'İlan kartlarında eğitim, bölüm veya sınav koşullarına ilişkin ayrıntı bulunmayan alanlar için varsayım yapılmamıştır. Adayların kendi mezuniyet ve niteliklerinin duyuruda belirtilen koşullarla örtüşüp örtüşmediğini kurum açıklamasından kontrol etmesi gerekir.';
    addSection('Başvuru şartları ve adaylarda aranan nitelikler', requirementText);
    const dateText = start || end ? (start ? 'Başvuruların başlangıç tarihi ' + start + ' olarak belirtilmiştir. ' : '') +
      (end ? 'Son başvuru tarihi ' + end + ' şeklindedir. Adayların işlemlerini bu takvime göre tamamlaması gerekir.' : 'Başvuru bitiş tarihi kaynak ilan kartlarında belirtilmemiştir.') :
      'Başvuru başlangıç ve bitiş tarihleri ilan kartlarında doğrulanabilir biçimde bulunmuyorsa adaylar tarih bilgisi için kurumun duyurusunu kontrol etmelidir.';
    addSection('Başvuru tarihleri ve başvuru yöntemi', dateText + (method ? ' Başvuru yöntemi veya adresi: ' + method + '.' : ' Başvurunun hangi kanal üzerinden alınacağı kaynakta açıkça belirtilmemişse ilgili kurum duyurusu esas alınmalıdır.'));
    addSection('Adaylar için değerlendirme notu', 'Birden fazla kadronun bulunduğu alımlarda genel başlık tek başına başvuru uygunluğunu göstermez. Adayların başvuracakları pozisyona ait öğrenim düzeyini, bölüm koşulunu, varsa KPSS puan türünü ve özel şartları ayrı ayrı karşılaştırması önemlidir. Başvuru öncesinde kişisel bilgiler ile beyan edilen belgelerin doğru ve güncel olması, başvurunun eksiksiz tamamlanmasına yardımcı olur.');
    const note = document.createElement('p'); note.className = 'listing-seo-disclaimer';
    note.textContent = 'Bu içerik KamuPusula tarafından ilan kartlarında yer alan bilgiler esas alınarak özgün biçimde oluşturulmuştur. Resmî duyuru ve kurum açıklamaları başvuru sürecinde önceliklidir.';
    article.append(note);
    return article;
  }
  async function load() {
    if (!id || !/^\d+$/.test(id)) {
      root.textContent = 'İlan numarası bulunamadı. Güncel ilanlara dönerek tekrar deneyin.';
      return;
    }
    try {
      const response = await fetch(api + '/listings/' + encodeURIComponent(id), { cache: 'no-store' });
      if (!response.ok) throw new Error(response.status === 404 ? 'Bu ilan artık yayında değil veya bulunamadı.' : 'İlan bilgileri şu anda alınamıyor.');
      const item = await response.json();
      const rules = item.eligibility_rules && typeof item.eligibility_rules === 'object' ? item.eligibility_rules : {};
      const sourceDetails = item.source_details && typeof item.source_details === 'object' ? item.source_details : {};
      const sourceFacts = sourceDetails.facts && typeof sourceDetails.facts === 'object' ? sourceDetails.facts : {};
      const name = item.title || 'Kamu personel alımı';
      if (title) title.textContent = name;
      document.title = name + ' | KamuPusula';
      if (subtitle) subtitle.textContent = [item.institution, item.city].filter(Boolean).join(' · ');
      root.replaceChildren();
      const facts = [
        ['Kurum', item.institution], ['Şehir', item.city], ['Alım türü', item.recruitment_type],
        ['Kontenjan', item.vacancy_count], ['Duyuru tarihi', item.announcement_start_date ? date(item.announcement_start_date) : ''],
        ['Başvuru başlangıcı', (sourceFacts.application_start_date || item.application_start_date) ? date(sourceFacts.application_start_date || item.application_start_date) : ''],
        ['Son başvuru', (sourceFacts.application_end_date || item.application_end_date || item.deadline) ? date(sourceFacts.application_end_date || item.application_end_date || item.deadline) : ''],
        ['Öğrenim düzeyi', list(rules.education_levels)],
        ['Bölüm', list(rules.departments)], ['KPSS puan türü', list(rules.kpss_score_types) || list(sourceFacts.kpss_score_types || sourceFacts.kpss_score_type)],
        ['Asgari KPSS puanı', rules.kpss_min_score || sourceFacts.kpss_min_score], ['KPSS yılı', rules.kpss_year || sourceFacts.kpss_year],
        ['Yaş şartı', rules.age_min || rules.age_max ? (rules.age_min || '—') + ' - ' + (rules.age_max || '—') : ''],
        ['İkamet şartı', rules.residency_requirement], ['Cinsiyet', rules.gender],
        ['Ehliyet', list(rules.driving_license)]
      ];
      const grid = el('div', null, 'detail-facts detail-facts-modern');
      facts.forEach(([label, value]) => {
        if (value == null || value === '' || /^kurum bilgisi ilan detayında doğrulanacak$/i.test(String(value)) || /^belirtilmemiş$/i.test(String(value))) return;
        const fact = el('div', null, 'fact');
        fact.append(el('span', label), el('strong', value == null || value === '' ? 'Belirtilmemiş' : value));
        grid.append(fact);
      });
      if (grid.childElementCount) {
        const factsWrap = el('section', null, 'detail-overview');
        factsWrap.append(el('div', 'İLANIN ÖNE ÇIKAN BİLGİLERİ', 'detail-section-kicker'));
        factsWrap.append(el('h2', 'İlan özeti'));
        factsWrap.append(grid);
        root.append(factsWrap);
      }
      const descriptionSection = el('section', null, 'dynamic-detail-section');
      descriptionSection.classList.add('detail-editorial-card');
      descriptionSection.append(el('div', 'KAMUPUSULA ÖZGÜN İLAN ANALİZİ', 'detail-section-kicker'));
      descriptionSection.append(el('h2', 'İlan özeti ve başvuru rehberi'));
      descriptionSection.append(buildEditorialArticle(item, rules, sourceFacts, Array.isArray(sourceDetails.sections) ? sourceDetails.sections : []));
      root.append(descriptionSection);
      if (Array.isArray(rules.special_conditions) && rules.special_conditions.length) section('Özel şartlar', rules.special_conditions);
      if (Array.isArray(rules.required_documents) && rules.required_documents.length) section('Gerekli belgeler', rules.required_documents);
      const sourceSections = Array.isArray(sourceDetails.sections) ? sourceDetails.sections : [];
      const hasPositionCard = sourceSections.some(s => /pozisyon|kadro/i.test(String(s && s.title || '')));
      if (Array.isArray(item.positions) && item.positions.length && !hasPositionCard) section('Pozisyonlar', item.positions);

      const editorialChecklist = Array.isArray(sourceDetails.candidate_checklist) ? sourceDetails.candidate_checklist : [];
      sourceCard('Başvuru öncesi aday kontrol listesi', editorialChecklist);
      const extraFacts = sourceFacts;
      const factLabels = {kpss:'KPSS bilgileri',kpss_score_type:'KPSS puan türü',kpss_score_types:'KPSS puan türleri',kpss_min_score:'Asgari KPSS puanı',kpss_year:'KPSS yılı',work_type:'Çalışma şekli',vacancy_count:'Kontenjan',city:'Çalışma yeri',recruitment_type:'İstihdam türü'};
      sourceFactCard('Ek ilan bilgileri', extraFacts, factLabels, ['vacancy_count','city','recruitment_type','application_start_date','application_end_date']);
      sourceSections.forEach(s => {
        const title = String(s && s.title || '').trim();
        if (!title || /pdf|resm[iî] belge/i.test(title)) return;
        sourceCard(title, Array.isArray(s.content) ? s.content : []);
      });
      sourceCard('Başvuru bağlantısı', [], (Array.isArray(sourceDetails.application_links) ? sourceDetails.application_links : []).slice(0, 1));
      const applicationUrls = new Set((Array.isArray(sourceDetails.application_links) ? sourceDetails.application_links : []).map(link => safeHttps(link && link.url)).filter(Boolean));
      const otherOfficialLinks = (Array.isArray(sourceDetails.official_links) ? sourceDetails.official_links : []).filter(link => !applicationUrls.has(safeHttps(link && link.url)));
      sourceCard('Kurum ve duyuru bağlantıları', [], otherOfficialLinks);
      const application = safeHttps(item.application_method);
      if (application && !(Array.isArray(sourceDetails.application_links) && sourceDetails.application_links.length)) {
        const applicationSection = el('section', null, 'dynamic-detail-section');
        applicationSection.append(el('h2', 'Başvuru'));
        const a = el('a', 'Başvuru sistemine git →', 'button-primary');
        a.href = application; a.target = '_blank'; a.rel = 'noopener noreferrer';
        applicationSection.append(a);
        root.append(applicationSection);
      }
      const back = el('a', '← Güncel ilanlara dön', 'text-link detail-back-link');
      back.href = '/ilanlar/'; root.append(back);
    } catch (error) {
      root.textContent = error.message || 'İlan bilgileri yüklenemedi.';
    }
  }
  load();
})();