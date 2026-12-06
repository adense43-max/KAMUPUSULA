(function(){
  const script=document.currentScript,api=script&&script.dataset.api;
  const grid=document.querySelector('.listing-page-grid .job-grid');
  if(!api||!grid)return;
  const norm=value=>String(value==null?'':value).toLocaleLowerCase('tr-TR').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ı/g,'i').replace(/[^a-z0-9]+/g,' ').trim();
  const list=value=>Array.isArray(value)?value.filter(Boolean).join(', '):(value==null?'':String(value));
  const date=value=>{if(!value)return 'Belirtilmemiş';const d=new Date(String(value).slice(0,10)+'T12:00:00+03:00');return isNaN(d.getTime())?'Belirtilmemiş':d.toLocaleDateString('tr-TR')};
  const safeUrl=value=>{try{const u=new URL(String(value||''));return u.protocol==='https:'?u.href:''}catch(e){return ''}};
  const officialUrl=value=>{
    const url=safeUrl(value);if(!url)return '';
    try{const h=new URL(url).hostname.toLowerCase();return ['gov.tr','edu.tr','bel.tr','k12.tr'].some(s=>h===s||h.endsWith('.'+s))?url:''}catch(e){return ''}
  };
  const cards=new Map([...grid.querySelectorAll('[data-job]')].map(card=>[String(card.dataset.id),card]));
  const set=(root,selector,value)=>{const node=root.querySelector(selector);if(node&&value!=null)node.textContent=String(value)};
  function update(card,item){
    const r=item.eligibility_rules&&typeof item.eligibility_rules==='object'?item.eligibility_rules:{};
    const education=list(r.education_levels)||'Belirtilmemiş',departments=list(r.departments)||'Belirtilmemiş';
    const kpss=list(r.kpss_score_types)||(r.kpss_required===false?'KPSS şartı yok':'Belirtilmemiş');
    const min=r.kpss_min_score==null?'Belirtilmemiş':String(r.kpss_min_score);
    const residency=r.residency_requirement||'Belirtilmemiş';
    const age=r.age_min||r.age_max?String(r.age_min||'—')+' - '+String(r.age_max||'—'):'Belirtilmemiş';
    const license=list(r.driving_license),gender=r.gender||'';
    const period=item.application_start_date||item.application_end_date?date(item.application_start_date)+' - '+date(item.application_end_date):'Belirtilmemiş';
    const vacancy=item.vacancy_count==null?'Belirtilmemiş':String(item.vacancy_count);
    const search=[item.title,item.institution,item.description,item.ai_readable_content,item.city,item.recruitment_type,
      ...(item.positions||[]),education,departments,kpss,residency,age,license,gender].join(' ');
    card.dataset.search=norm(search);card.dataset.city=norm(item.city);card.dataset.kind=norm(item.recruitment_type);
    card.dataset.education=norm(education);card.dataset.kpss=norm(kpss);card.dataset.residency=norm(residency);
    card.dataset.deadline=item.application_end_date||item.deadline||'';
    card.dataset.posted=item.announcement_start_date||'';card.dataset.vacancy=item.vacancy_count==null?'':String(item.vacancy_count);
    set(card,'h3 a',item.title||'Kamu personel alımı');
    set(card,'.institution',item.institution||'Kurum bilgisi');
    set(card,'.pill',item.recruitment_type||'Personel alımı');
    set(card,'.institution-type-label',item.institution_type||'Kamu kurumu');
    set(card,'.posted-date',date(item.announcement_start_date));
    const meta=card.querySelectorAll('.job-meta span');
    if(meta[0])meta[0].textContent=item.city||'Belirtilmemiş';
    if(meta[1])meta[1].textContent='Kontenjan: '+vacancy;
    const badges=card.querySelector('.decision-badges');
    if(badges){
      badges.replaceChildren();
      const values=[['KPSS',kpss],['Asgari KPSS',min],['Eğitim',education],['Bölüm',departments],['Başvuru',period],['İkamet',residency],['Yaş',age]];
      if(r.kpss_year)values.push(['KPSS yılı',r.kpss_year]);if(license)values.push(['Ehliyet',license]);if(gender)values.push(['Cinsiyet',gender]);
      values.forEach(([label,value])=>{const span=document.createElement('span');span.className='decision-badge';const b=document.createElement('b');b.textContent=label;span.append(b,document.createTextNode(' '+value));badges.append(span)});
    }
    set(card,'.deadline','Son başvuru: '+date(item.application_end_date||item.deadline));
    const official=(Array.isArray(item.source_links)?item.source_links:[]).map(x=>({url:officialUrl(x.source_url),name:x.source_name||'Resmî duyuru'})).find(x=>x.url);
    const trust=card.querySelector('.source-trust');if(trust)trust.textContent=official?'Resmî kurum sayfası doğrulandı':'Kaynak kontrol ediliyor';
    if(official){
      let link=card.querySelector('.job-actions .source-mini');
      if(!link){link=document.createElement('a');link.className='source-mini official-listing-link';link.target='_blank';link.rel='noopener noreferrer';card.querySelector('.job-actions')?.append(link)}
      if(link){link.href=official.url;link.textContent='Resmî ilanı aç ↗';link.setAttribute('aria-label','Resmî ilanı yeni sekmede aç')}
      card.querySelectorAll('.institution-kind .source-mini').forEach(oldLink=>oldLink.remove());
    }
  }
  let signature='';
  async function refresh(){
    try{
      const response=await fetch(api+'/listings',{cache:'no-store'});if(!response.ok)return;
      const rows=await response.json();if(!Array.isArray(rows))return;
      const sig=JSON.stringify(rows.map(x=>[x.id,x.ai_readable_content,x.vacancy_count,x.city,x.eligibility_rules,x.source_links]));
      if(sig===signature)return;signature=sig;
      rows.forEach(item=>{const card=cards.get(String(item.id));if(card)update(card,item)});
      const form=document.getElementById('listing-search');
      if(form){form.dispatchEvent(new Event('input',{bubbles:true}));form.dispatchEvent(new Event('change',{bubbles:true}));}
    }catch(e){}
  }
  refresh();setInterval(refresh,20000);
})();