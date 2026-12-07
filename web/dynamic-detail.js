(() => {
  const script = document.currentScript;
  const api = script && script.dataset.api;
  const root = document.getElementById('dynamic-detail');
  const title = document.getElementById('dynamic-title') || document.querySelector('.page-hero h1');
  const subtitle = document.getElementById('dynamic-subtitle') || document.querySelector('.page-hero p');
  if (!api || !root) return;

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
  const list = value => Array.isArray(value) ? value.filter(Boolean).join(', ') : (value == null ? '' : String(value));
  const safeHttps = value => {
    try { const u = new URL(String(value || '')); return u.protocol === 'https:' ? u.href : ''; }
    catch (_) { return ''; }
  };
  function section(heading, content) {
    const wrap = el('section', null, 'dynamic-detail-section');
    wrap.append(el('h2', heading));
    if (Array.isArray(content)) {
      const ul = el('ul');
      content.forEach(value => { if (value) ul.append(el('li', value)); });
      wrap.append(ul);
    } else {
      wrap.append(el('p', content || 'İlanda belirtilmemiş.'));
    }
    root.append(wrap);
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
      const name = item.title || 'Kamu personel alımı';
      if (title) title.textContent = name;
      document.title = name + ' | KamuPusula';
      if (subtitle) subtitle.textContent = [item.institution, item.city].filter(Boolean).join(' · ');
      root.replaceChildren();
      const facts = [
        ['Kurum', item.institution], ['Şehir', item.city], ['Alım türü', item.recruitment_type],
        ['Kontenjan', item.vacancy_count], ['Duyuru tarihi', date(item.announcement_start_date)],
        ['Başvuru başlangıcı', date(item.application_start_date)],
        ['Son başvuru', date(item.application_end_date || item.deadline)],
        ['Öğrenim düzeyi', list(rules.education_levels)],
        ['Bölüm', list(rules.departments)], ['KPSS puan türü', list(rules.kpss_score_types)],
        ['Asgari KPSS puanı', rules.kpss_min_score], ['KPSS yılı', rules.kpss_year],
        ['Yaş şartı', rules.age_min || rules.age_max ? (rules.age_min || '—') + ' - ' + (rules.age_max || '—') : ''],
        ['İkamet şartı', rules.residency_requirement], ['Cinsiyet', rules.gender],
        ['Ehliyet', list(rules.driving_license)]
      ];
      const grid = el('div', null, 'detail-facts');
      facts.forEach(([label, value]) => {
        const fact = el('div', null, 'fact');
        fact.append(el('span', label), el('strong', value == null || value === '' ? 'Belirtilmemiş' : value));
        grid.append(fact);
      });
      root.append(grid);
      const descriptionSection = el('section', null, 'dynamic-detail-section');
      descriptionSection.append(el('h2', 'İlanın ayrıntıları'));
      const descriptionBody = el('div', null, 'listing-description-html');
      const rawDescription = String(item.description || '');
      const parsedDescription = new DOMParser().parseFromString(rawDescription, 'text/html');
      const allowedTags = new Set(['P','BR','DIV','SECTION','ARTICLE','H1','H2','H3','H4','H5','H6','UL','OL','LI','STRONG','B','EM','I','U','BLOCKQUOTE','TABLE','THEAD','TBODY','TFOOT','TR','TH','TD','A','HR','SUP','SUB']);
      const cleanNode = node => {
        if (node.nodeType === Node.TEXT_NODE) return document.createTextNode(node.textContent || '');
        if (node.nodeType !== Node.ELEMENT_NODE) return document.createDocumentFragment();
        if (!allowedTags.has(node.tagName)) {
          const fragment = document.createDocumentFragment();
          Array.from(node.childNodes).forEach(child => fragment.append(cleanNode(child)));
          return fragment;
        }
        const clean = document.createElement(node.tagName.toLowerCase());
        if (node.tagName === 'A') {
          try {
            const href = new URL(node.getAttribute('href') || '', location.origin);
            if (href.protocol === 'https:' || (href.origin === location.origin && href.pathname.startsWith('/'))) {
              clean.href = href.href; clean.target = '_blank'; clean.rel = 'nofollow noopener noreferrer';
            }
          } catch (_) {}
        }
        Array.from(node.childNodes).forEach(child => clean.append(cleanNode(child)));
        return clean;
      };
      Array.from(parsedDescription.body.childNodes).forEach(node => descriptionBody.append(cleanNode(node)));
      if (!descriptionBody.childNodes.length) descriptionBody.textContent = 'Orijinal ilan açıklaması kaynak sayfadan alınamadı.';
      descriptionSection.append(descriptionBody);
      root.append(descriptionSection);
      if (Array.isArray(rules.special_conditions) && rules.special_conditions.length) section('Özel şartlar', rules.special_conditions);
      if (Array.isArray(rules.required_documents) && rules.required_documents.length) section('Gerekli belgeler', rules.required_documents);
      if (Array.isArray(item.positions) && item.positions.length) section('Pozisyonlar', item.positions);
      const application = safeHttps(item.application_method);
      if (application) {
        const applicationSection = el('section', null, 'dynamic-detail-section');
        applicationSection.append(el('h2', 'Başvuru'));
        const a = el('a', 'Başvuru sistemine git →', 'button-primary');
        a.href = application; a.target = '_blank'; a.rel = 'noopener noreferrer';
        applicationSection.append(a);
        root.append(applicationSection);
      }
      const back = el('a', '← Güncel ilanlara dön', 'text-link');
      back.href = '/ilanlar/'; root.append(back);
    } catch (error) {
      root.textContent = error.message || 'İlan bilgileri yüklenemedi.';
    }
  }
  load();
})();