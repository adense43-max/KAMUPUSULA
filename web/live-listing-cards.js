(function(){
  const script=document.currentScript,api=(script&&script.dataset.api)||window.location.origin;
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
    const positions=Array.isArray(r.position_details)?r.position_details:[];
    const scoreValues=[...(Array.isArray(r.kpss_score_types)?r.kpss_score_types:[]),...positions.flatMap(p=>Array.isArray(p.kpss_score_types)?p.kpss_score_types:(String(p.exam_type||'').match(/P(?:3|93|94)/gi)||[]))];
    const scores=[...new Set(scoreValues.map(x=>String(x).toUpperCase()))];
    const titleNorm=norm(item.title);
    const academic=/ogretim uyesi|profesor|docent|doktor ogretim uyesi/.test(titleNorm);
    const kpssLabel=academic||r.kpss_required===false||item.kpss_required===false?"KPSS'siz":scores.length?scores.join(', '):'Belirtilmemiş';
    const mapped={P3:'Lisans',P93:'Ön lisans',P94:'Lise'};
    const mappedEducation=[...new Set(scores.map(x=>mapped[x]).filter(Boolean))];
    const educationValues=r.education_levels||item.education_levels||positions.flatMap(p=>Array.isArray(p.education_levels)?p.education_levels:[p.education_levels]).filter(Boolean);
    const educationLabel=mappedEducation.length===1?mappedEducation[0]:list(educationValues)||'Belirtilmemiş';
    const minScore=academic||r.kpss_required===false||item.kpss_required===false?'Yok':r.kpss_min_score??'Belirtilmemiş';
    const age=r.age_requirement||r.age_limit||r.age_condition||(r.age_min||r.age_max?[r.age_min||'—',r.age_max||'—'].join(' - ')+' yaş':'Belirtilmemiş');
    const residency=r.residency_requirement||r.residence_requirement||r.residency||'Belirtilmemiş';
    const vacancy=item.vacancy_count==null?'Belirtilmemiş':String(item.vacancy_count);
    // İlan düzeyindeki koşullar çok kadrolu ilanlarda yanlış pozisyona ait olabilir.
    // Bu nedenle liste kartlarında genel uygunluk şartlarını göstermiyoruz.
    const search=[item.title,item.institution,item.description,item.ai_readable_content,item.city,item.recruitment_type,
      ...(item.positions||[])].join(' ');
    card.dataset.search=norm(search);card.dataset.city=norm(item.city||'Belirtilmemiş');card.dataset.kind=norm(item.recruitment_type);
    card.dataset.education=norm(educationLabel);card.dataset.kpss=norm(kpssLabel);card.dataset.residency=norm(residency);
    card.dataset.deadline=item.application_end_date||item.deadline||'';
    card.dataset.posted=item.announcement_start_date||'';card.dataset.vacancy=item.vacancy_count==null?'':String(item.vacancy_count);
    set(card,'h3 a',item.title||'Kamu personel alımı');
    // Always route live cards through the API-backed detail page. Static SEO pages may not exist for listings added after the last site build.
    const detailUrl='/ilan-detay/?id='+encodeURIComponent(item.id);
    const titleLink=card.querySelector('h3 a');if(titleLink)titleLink.href=detailUrl;
    card.querySelectorAll('a.text-link[href*="/ilan/"]').forEach(link=>{link.href=detailUrl;});
    const institutionNode=card.querySelector('.institution');
    const institutionValue=String(item.institution||'').trim();
    if(institutionNode){institutionNode.textContent=institutionValue;institutionNode.title=institutionValue;institutionNode.hidden=!institutionValue||/^kurum bilgisi ilan detayında doğrulanacak$/i.test(institutionValue);}
    set(card,'.pill',item.recruitment_type||'Personel alımı');
    set(card,'.institution-type-label',item.institution_type||'Kamu kurumu');
    set(card,'.posted-date',date(item.announcement_start_date));
    const meta=card.querySelectorAll('.job-meta span');
    if(meta[0])meta[0].textContent=item.city||'Belirtilmemiş';
    if(meta[1])meta[1].textContent='Kontenjan: '+vacancy;
    const badges=card.querySelector('.decision-badges');
    if(badges){
      badges.replaceChildren();
      [['KPSS',kpssLabel],['Asgari KPSS',minScore],['Eğitim',educationLabel],['İkamet',residency],['Yaş',age]].forEach(([label,value])=>{
        const span=document.createElement('span');span.className='decision-badge';
        const b=document.createElement('b');b.textContent=label;span.append(b,document.createTextNode(' '+String(value||'Belirtilmemiş')));badges.append(span);
      });
      badges.hidden=false;
    }
    set(card,'.deadline','Son başvuru: '+date(item.application_end_date||item.deadline));
    const official=(Array.isArray(item.source_links)?item.source_links:[]).map(x=>({url:officialUrl(x.source_url),name:x.source_name||'Resmî duyuru'})).find(x=>x.url);
    const sourceUrl=official?.url||(Array.isArray(item.source_links)?item.source_links.map(x=>safeUrl(x&&x.source_url)).find(Boolean):'')||safeUrl(item.source_url);
    const trust=card.querySelector('.source-trust');if(trust)trust.textContent=official?'Resmî kurum bağlantısı mevcut':sourceUrl?'Kaynak bağlantısı mevcut (resmîliği doğrulanmadı)':'Kaynak bağlantısı eksik';
    if(sourceUrl){
      let link=card.querySelector('.job-actions .source-mini');
      if(!link){link=document.createElement('a');link.className='source-mini listing-source-link';link.target='_blank';link.rel='noopener noreferrer';card.querySelector('.job-actions')?.append(link)}
      if(link){link.href=sourceUrl;link.textContent=official?'Resmî ilanı aç ↗':'Kaynak sayfasını aç ↗';link.setAttribute('aria-label','İlan kaynağını yeni sekmede aç')}
      card.querySelectorAll('.institution-kind .source-mini').forEach(oldLink=>oldLink.remove());
    }else{
      card.querySelectorAll('.source-mini').forEach(oldLink=>oldLink.remove());
    }
  }
  let signature='';
  async function refresh(){
    try{
      const response=await fetch(api+'/listings',{cache:'no-store'});if(!response.ok)return;
      const rows=await response.json();if(!Array.isArray(rows))return;
      const sig=JSON.stringify(rows.map(x=>[x.id,x.title,x.institution,x.recruitment_type,x.application_end_date,x.deadline,x.announcement_start_date,x.ai_readable_content,x.vacancy_count,x.city,x.source_url,x.source_links,x.eligibility_rules]));
      if(sig===signature)return;signature=sig;
      const validRows=rows.filter(item=>safeUrl(item.source_url)||(Array.isArray(item.source_links)&&item.source_links.some(x=>safeUrl(x&&x.source_url))));
      const liveIds=new Set(validRows.map(item=>String(item.id)));
      validRows.forEach(item=>{
        const id=String(item.id);
        let card=cards.get(id);
        if(!card){
          const template=grid.querySelector('[data-job]');
          if(!template)return;
          card=template.cloneNode(true);
          card.removeAttribute('id');
          card.dataset.id=id;
          card.dataset.job=id;
          grid.append(card);
          cards.set(id,card);
        }
        update(card,item);
      });
      for(const [id,card] of cards){
        if(!liveIds.has(id)){card.remove();cards.delete(id);}
      }
      const form=document.getElementById('listing-search');
      if(form){form.dispatchEvent(new Event('input',{bubbles:true}));form.dispatchEvent(new Event('change',{bubbles:true}));}
    }catch(e){}
  }
  refresh();setInterval(refresh,20000);
})();