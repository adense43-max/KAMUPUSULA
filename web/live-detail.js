(function(){
  const script=document.currentScript;
  const api=script&&script.dataset.api;
  const listingId=Number(script&&script.dataset.listingId);
  if(!api||!listingId)return;
  const $=selector=>document.querySelector(selector);
  const esc=value=>String(value==null?'':value).replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  const list=value=>Array.isArray(value)?value.filter(Boolean).join(', '):(value==null?'':String(value));
  const safeUrl=value=>{try{const u=new URL(String(value||''));return u.protocol==='https:'?u.href:''}catch(e){return ''}};
  const officialUrl=value=>{
    const url=safeUrl(value);if(!url)return '';
    try{const host=new URL(url).hostname.toLowerCase();return ['gov.tr','edu.tr','bel.tr','k12.tr'].some(s=>host===s||host.endsWith('.'+s))?url:''}catch(e){return ''}
  };
  const officialSources=item=>(Array.isArray(item.source_links)?item.source_links:[])
    .map(x=>({url:officialUrl(x&&x.source_url),name:String(x&&x.source_name||'Resmî kurum sayfası')}))
    .filter(x=>x.url);
  const date=value=>{
    if(!value)return 'Belirtilmemiş';
    const d=new Date(String(value).slice(0,10)+'T12:00:00+03:00');
    return isNaN(d.getTime())?'Belirtilmemiş':d.toLocaleDateString('tr-TR');
  };
  function summaryHtml(value){
    let source=String(value||'').replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi,' ');
    source=source.replace(/<[^>]+>/g,' ').replace(/&nbsp;|&#160;/gi,' ');
    source=source.replace(/\s+/g,' ').trim();
    source=source
      .replace(/(?:Resm[iî])\s+ilan\s+metni\s*\(?(?:PDF|pdf)\)?\s*(?:PDF)?\s*[·•|—-]?\s*Kaynak\s*:\s*[^.]{0,180}/gi,' ')
      .replace(/(?:Resm[iî])\s+ilan\s+sayfası\s*\(\s*PDF\s+kaydı\s*\)\s*PDF\s*[·•|—-]?\s*Kaynak\s*:\s*[^.]{0,180}/gi,' ')
      .replace(/Kaynak\s*:\s*(?:Kariyer Kapısı|MemuRobotu|Strateji ve Bütçe Başkanlığı|SBB Kamu İlan)[^.]{0,220}/gi,' ')
      .replace(/(?:Bu kadro için ilanda ayrıca okunmuş bir ayrıntı yok|Bu kadro için ayrıca okunmuş bir ayrıntı yok)\.?/gi,' ')
      .replace(/(?:Ayrıntılar için resm[iî] ilana bak|Başvuru şartları ve tarihler için resm[iî] ilan metni esastır)\.?/gi,' ')
      .replace(/(?:Bu kadro için ayrı yazılmamış[^.]*|İlanın tamamı için söylenen değer[^.]*|kaynakta bu kadro için yazılı değil[^.]*)/gi,' ')
      .replace(/(?:İlan metninden alıntıdır|İlan metni kaynakta ayrı bir bölüm olarak bulunmuyor)\.?/gi,' ')
      .replace(/(?:Bu kadronun tahmini maaşı|Tahmini maaş)\s*:\s*[^.]+/gi,' ')
      .replace(/\s+/g,' ').trim();
    const formalStart=source.search(/\b(?:BARTIN ÜNİVERSİTESİ|REKTÖRLÜĞÜNDEN|GENEL VE ÖZEL ŞARTLAR|BAŞVURU ŞARTLARI|ÜNİVERSİTEMİZ|KURUMUMUZ)\b/i);
    if(formalStart>0&&formalStart<2200)source=source.slice(formalStart);
    const labels=[
      'İlanın amacı','Genel şartlar','Genel ve özel şartlar','Özel şartlar','Başvuru şartları',
      'Başvuru takvimi','Başvuru başlangıç tarihi','Başvuru başlangıcı','Son başvuru tarihi',
      'Son başvuru','Başvuru adresi','Başvuru yeri','Başvuru şekli','Başvuru yöntemi',
      'İstenen belgeler','Başvuruda istenilen belgeler','Gerekli belgeler','Sınav türü',
      'Sınav şekli','Sınav ve değerlendirme','Sınav ve sonuç tarihleri','İletişim bilgileri',
      'E-posta','Telefon','Kontenjan','Kadro yeri','Kadro derecesi','Öğrenim düzeyi',
      'Bölüm','Fakülte / birim','Anabilim dalı / program','İlan edilen pozisyonlar',
      'Aranan şartlar','Diğer şartlar','KPSS puan türü','KPSS taban puanı','ALES'
    ];
    const labelPattern=labels.sort((x,y)=>y.length-x.length).join('|');
    source=source.replace(new RegExp('\\s+(?=('+labelPattern+')\\s*(?::|：)?\\s)','gi'),'\n');
    source=source
      .replace(/\s+(?=(?:\d{1,2}\.\s+(?:GENEL|ÖZEL|BAŞVURU|İLAN|SINAV)|[IVX]+\.\s+[A-ZÇĞİÖŞÜ]))/g,'\n\n')
      .replace(/\s+(?=\b\d{1,2}\s*[).]\s+)/g,'\n')
      .replace(/\s+(?=[A-ZÇĞİÖŞÜ][A-ZÇĞİÖŞÜ0-9 /(),.-]{8,}\b(?:REKTÖRLÜĞÜNDEN|BAŞKANLIĞINDAN|MÜDÜRLÜĞÜNDEN)\b)/g,'\n\n');
    const lines=source.split(/\n+/).map(x=>x.trim()).filter(Boolean);
    const hidden=new Set(['ilan türü','son başvuru','son başvuru tarihi','başvuru başlangıcı','başvuru başlangıç tarihi','kontenjan','ilan tarihi','sınav türü','başvuru yeri','kaynak','resmî ilan metni','resmi ilan metni']);
    const factLabels=new Set(['başvuru başlangıcı','başvuru başlangıç tarihi','son başvuru','son başvuru tarihi','kontenjan','sınav türü','başvuru yeri','başvuru adresi','başvuru şekli','başvuru yöntemi','e-posta','telefon','kadro yeri','kadro derecesi','öğrenim düzeyi','bölüm','fakülte / birim','anabilim dalı / program','kpss puan türü','kpss taban puanı','ales']);
    const headings=/^(?:(?:[IVX]+|\d+)\.?\s*)?(?:GENEL ŞARTLAR|GENEL VE ÖZEL ŞARTLAR|ÖZEL ŞARTLAR|BAŞVURU ŞARTLARI|BAŞVURU TAKVİMİ|BAŞVURU ŞEKLİ|BAŞVURU ADRESİ VE İLETİŞİM BİLGİLERİ|BAŞVURUDA İSTENİLEN BELGELER|GEREKLİ BELGELER|SINAV VE SONUÇ TARİHLERİ|İLETİŞİM BİLGİLERİ|İLAN EDİLEN POZİSYONLAR|ARANAN ŞARTLAR)\s*[:：]?$/i;
    const facts=[],body=[];
    for(const original of lines){
      let line=original.replace(/^[·•|—-]\s*/,'').trim();
      if(!line||/\b\d+\s*gün\s+kaldı\b/i.test(line))continue;
      if(/^(?:Resm[iî] ilanı aç|Resm[iî] ilan metni|PDF|Kaynak\s*:)/i.test(line))continue;
      if(headings.test(line)){body.push('## '+line);continue;}
      const match=line.match(/^([^:：]{2,55})\s*[:：]\s*(.+)$/);
      if(match){
        const key=match[1].trim().toLocaleLowerCase('tr-TR');
        if(hidden.has(key))continue;
        if(factLabels.has(key)){facts.push([match[1].trim(),match[2].trim()]);continue;}
      }
      const inlineFact=line.match(/^(Son başvuru tarihi|Son başvuru|Başvuru başlangıç tarihi|Başvuru başlangıcı|Kontenjan|Sınav türü|Başvuru yeri|Başvuru adresi|Başvuru şekli|Başvuru yöntemi|Kadro yeri|Kadro derecesi|Öğrenim düzeyi|Fakülte \/ birim|Anabilim dalı \/ program|Bölüm|E-posta|Telefon|KPSS puan türü|KPSS taban puanı|ALES)\s+(.+)$/i);
      if(inlineFact){
        const key=inlineFact[1].trim().toLocaleLowerCase('tr-TR');
        if(!hidden.has(key))facts.push([inlineFact[1].trim(),inlineFact[2].trim()]);
        continue;
      }
      const key=line.replace(/[:：]$/,'').trim().toLocaleLowerCase('tr-TR');
      if(hidden.has(key))continue;
      body.push(line);
    }
    const out=[];
    if(facts.length)out.push('<div class="notice-inline-facts">'+facts.map(([k,v])=>'<div class="notice-inline-fact"><b>'+esc(k)+'</b><span>'+esc(v)+'</span></div>').join('')+'</div>');
    let paragraph=[];
    const flush=()=>{if(paragraph.length){out.push('<p>'+esc(paragraph.join(' '))+'</p>');paragraph=[];}};
    body.forEach(line=>{
      if(/^##\s+/.test(line)){flush();out.push('<h3>'+esc(line.replace(/^##\s+/,''))+'</h3>');}
      else if(/^[-•*]\s+/.test(line)){flush();out.push('<ul><li>'+esc(line.replace(/^[-•*]\s+/,''))+'</li></ul>');}
      else paragraph.push(line);
    });
    flush();
    return out.join('')||'<p>İlanın açıklama metni kaynakta ayrı bir bölüm olarak bulunmuyor. Temel bilgiler yukarıdaki ilan kartlarında listelenmiştir. Ayrıntılı koşullar için resmî duyuruyu inceleyin.</p>';
  }
  function fact(label,value){
    const wrap=document.createElement('div');wrap.className='fact';
    const name=document.createElement('span');name.textContent=label;
    const val=document.createElement('strong');val.textContent=value==null||value===''?'Belirtilmemiş':String(value);
    wrap.append(name,val);return wrap;
  }
  function updateSummary(item,links){
    const body=$('#live-ai-summary'),panel=$('#live-ai-summary-panel');
    if(!body||!panel)return;
    const noticeText=item.ai_readable_content||item.description||item.requirements||'';
    if(noticeText){body.innerHTML=summaryHtml(noticeText)}
    else{body.textContent='Kaynak sayfada okunabilir ilan metni henüz bulunamadı.'}
    const heading=panel.querySelector('h2');
    if(heading&&!item.ai_readable_content)heading.textContent=noticeText?'İlanın ayrıntıları':'İlan metni henüz alınamadı';
    const kicker=panel.querySelector('.ai-summary-kicker');
    if(kicker&&!item.ai_readable_content)kicker.textContent='KAYNAK SAYFADAN ALINDI';
    const note=panel.querySelector('.ai-summary-note');
    if(note&&!item.ai_readable_content)note.textContent='Kaynak sayfadaki ilan metni aktarılmıştır. Başvuru öncesinde kurumun resmî duyurusunu kontrol edin.';
    const label=panel.querySelector('.ai-summary-source');
    if(label)label.textContent='Kaynak: '+(links.length?'Resmî kurum sayfaları doğrulandı':'ilan metni');
  }
  function updateFacts(item,rules){
    const target=$('#live-detail-facts');if(!target)return;
    const previous=new Map();
    target.querySelectorAll('.fact').forEach(node=>{
      const label=node.querySelector('span')?.textContent?.trim();
      const value=node.querySelector('strong')?.textContent?.trim();
      if(label&&value&&value!=='Belirtilmemiş')previous.set(label,value);
    });
    const positionRows=extractNoticePositions(item);
    const hasSeparatePositions=positionRows.length>1;
    const facts=[
      ['Kurum',item.institution],['Şehir',item.city],['Alım türü',item.recruitment_type],
      ['Kontenjan',item.vacancy_count],['İlan tarihi',date(item.announcement_start_date)],
      ['Başvuru başlangıcı',date(item.application_start_date)],['Son başvuru',date(item.application_end_date||item.deadline)],
      ...(!hasSeparatePositions?[['KPSS puan türü',list(rules.kpss_score_types)],
        ['Asgari KPSS puanı',rules.kpss_min_score],['KPSS yılı',rules.kpss_year],
        ['Öğrenim',list(rules.education_levels)],['Bölüm',list(rules.departments)]]:[]),
      ['Yaş',rules.age_min||rules.age_max?String(rules.age_min||'—')+' - '+String(rules.age_max||'—'):'' ],
      ['Cinsiyet',rules.gender],['Ehliyet',list(rules.driving_license)],['İkamet şartı',rules.residency_requirement]
    ];
    const fragment=document.createDocumentFragment();
    facts.forEach(([label,value])=>fragment.append(fact(label,(value==null||value==='')?previous.get(label)||'Belirtilmemiş':value)));
    target.replaceChildren(fragment);
  }
  function extractNoticePositions(item){
    const raw=String(item.ai_readable_content||item.description||item.requirements||'')
      .replace(/<[^>]+>/g,' ').replace(/&nbsp;|&#160;/gi,' ').replace(/\s+/g,' ').trim();
    if(!raw)return [];
    const marker=/Kadro\s*(?:No|Numarası|Numara)\s*[:：#-]?\s*(\d{5,7})/gi;
    const hits=[];let match;
    while((match=marker.exec(raw))!==null)hits.push({id:match[1],start:match.index,end:marker.lastIndex});
    if(hits.length){
      return hits.map((hit,index)=>{
        const next=hits[index+1];
        const text=raw.slice(hit.end,next?next.start:raw.length).trim();
        const education=(text.match(/Öğrenim\s*[:：]?\s*([^|]+)/i)||[])[1]||'';
        const departments=(text.match(/Bölüm\s*[:：]?\s*([^|]+(?:\|[^|]+)*)/i)||[])[1]||'';
        const score=(text.match(/KPSS\s*(P\d+)\s*(?:(\d{2,3})\s*puandan\s*az\s*olmamak|en\s*az\s*(\d{2,3})\s*puan)?/i)||[]);
        return {id:hit.id,name:'Kadro No: '+hit.id,education:education.trim(),departments:departments.trim(),scoreType:score[1]||'',minimumScore:score[2]||score[3]||'',text};
      }).filter(x=>x.text.length>15);
    }

    // Kadro numarası bulunmayan ilanlarda her Öğrenim alanını ayrı kadro şartı olarak ele al.
    const edu=/Öğrenim\s*[:：]/gi, marks=[];let em;
    while((em=edu.exec(raw))!==null)marks.push({start:em.index,valueStart:edu.lastIndex});
    if(!marks.length)return [];
    const titleAndScore=/(Destek\s+Personeli(?:\s*\([^)]*\))?|Büro\s+Görevlisi|Koruma\s+ve\s+Güvenlik\s+Görevlisi|Uzman\s+Yardımcısı|Uzman|Mühendis|Mimar|Avukat|Tekniker|Teknisyen|Memur|Şoför|İşçi)\s+KPSS\s*(P\d+)\s*(?:(\d{2,3})\s*puandan\s*az\s*olmamak|en\s*az\s*(\d{2,3})\s*puan)?/i;
    const scoreOnly=/KPSS\s*(P\d+)\s*(?:(\d{2,3})\s*puandan\s*az\s*olmamak|en\s*az\s*(\d{2,3})\s*puan)?/i;
    const parsed=[];
    let pending={name:'',scoreType:'',minimumScore:''};
    const firstPrefix=raw.slice(0,marks[0].start);
    const firstHeader=firstPrefix.match(titleAndScore);
    if(firstHeader)pending={name:firstHeader[1].trim(),scoreType:firstHeader[2].toUpperCase(),minimumScore:firstHeader[3]||firstHeader[4]||''};
    else {
      const firstScore=firstPrefix.match(scoreOnly);
      if(firstScore)pending={name:'',scoreType:firstScore[1].toUpperCase(),minimumScore:firstScore[2]||firstScore[3]||''};
    }
    marks.forEach((mark,index)=>{
      const next=marks[index+1];
      const block=raw.slice(mark.valueStart,next?next.start:raw.length).trim();
      const depMatch=block.match(/\bBölüm\s*[:：]\s*/i);
      let education=depMatch?block.slice(0,depMatch.index).replace(/[|]\s*$/,'').trim():block;
      let departments=depMatch?block.slice(depMatch.index+depMatch[0].length).trim():'';
      departments=departments.split(/\\s+(?:""|—)\\s*[:：]|\\s+Başvuru şartları\\b/i)[0].trim();
      const nextHeader=(departments||block).match(titleAndScore);
      if(nextHeader){
        const tail=(departments||block);
        departments=tail.slice(0,nextHeader.index).trim();
      }
      const ownScore=nextHeader?null:block.match(scoreOnly);
      parsed.push({
        id:String(index+1),
        name:pending.name||('Kadro '+(index+1)+' · unvan kaynak metinde ayrı belirtilmemiş'),
        education:education.replace(/^[:：]\s*/,'').trim(),
        departments:departments.replace(/[|]\s*$/,'').trim(),
        scoreType:pending.scoreType||(ownScore?ownScore[1].toUpperCase():''),
        minimumScore:pending.minimumScore||(ownScore?(ownScore[2]||ownScore[3]||''):''),
        text:[education,departments].filter(Boolean).join(' | ')
      });
      pending=nextHeader?{name:nextHeader[1].trim(),scoreType:nextHeader[2].toUpperCase(),minimumScore:nextHeader[3]||nextHeader[4]||''}:{name:'',scoreType:'',minimumScore:''};
    });
    return parsed.filter(x=>x.education||x.departments);
  }
  function updatePositions(item,rules){
    const target=$('#live-position-section');if(!target)return;
    const content=document.createElement('div');
    const extracted=extractNoticePositions(item);
    const details=Array.isArray(rules.position_details)?rules.position_details:[];
    const raw=Array.isArray(item.positions)?item.positions:[];
    const positions=extracted.length?extracted:(details.length?details:raw);
    if(extracted.length){
      const heading=document.createElement('h2');heading.textContent='Kadro ve özel şartları';content.append(heading);
      const intro=document.createElement('p');intro.className='position-section-intro';intro.textContent=extracted.length+' ayrı kadro tespit edildi. Her kadronun şartlarını ayrı ayrı açabilirsiniz.';content.append(intro);
      const cards=document.createElement('div');cards.className='position-detail-list';
      extracted.forEach((p,index)=>{
        const card=document.createElement('details');card.className='position-detail-card position-accordion';
        if(index===0)card.open=true;
        const summary=document.createElement('summary');
        const title=document.createElement('span');title.textContent=p.name;
        const number=document.createElement('b');number.textContent=p.id&&/^\d{5,7}$/.test(p.id)?'Kadro No: '+p.id:'Kadro '+(index+1);
        summary.append(title,number);
        const body=document.createElement('div');body.className='position-condition';
        const fields=[['KPSS puan türü',p.scoreType],['Asgari KPSS puanı',p.minimumScore],['Öğrenim',p.education],['Bölümler',p.departments]]
          .filter(([,value])=>value&&String(value).trim());
        fields.forEach(([label,value])=>{
          const row=document.createElement('p');row.className='position-meta';
          const b=document.createElement('b');b.textContent=label+': ';
          row.append(b,document.createTextNode(String(value)));body.append(row);
        });
        if(!fields.length){const paragraph=document.createElement('p');paragraph.textContent=p.text||'Kaynak metinde bu kadroya ait ayrıntı ayrıştırılamadı.';body.append(paragraph);}
        card.append(summary,body);cards.append(card);
      });
      content.append(cards);
    }else{
      const rows=positions.map(value=>{
        const p=value&&typeof value==='object'?value:{};
        const scoreType=list(p.kpss_score_types||p.score_types);
        const minimum=p.kpss_min_score??p.minimum_kpss_score??p.minimum_score??'';
        return [p.position||p.position_name||p.title||p.name||String(value||'Pozisyon'),
          p.vacancy_count||p.vacancy||p.quota||p.count||'Belirtilmemiş',
          list(p.education_levels||p.required_education||p.education)||'Belirtilmemiş',
          p.exam_type||scoreType||'Belirtilmemiş',
          minimum===''?'Belirtilmemiş':String(minimum),
          p.duty||p.duties||p.description||'—'];
      });
      if(rows.length){
        const h=document.createElement('h2');h.textContent='Pozisyon bilgileri';content.append(h);
        const cards=document.createElement('div');cards.className='position-detail-list';
        rows.forEach(values=>{
          const card=document.createElement('article');card.className='position-detail-card';
          const title=document.createElement('h3');title.textContent=values[0];card.append(title);
          [['Kontenjan',values[1]],['Öğrenim',values[2]],['Sınav / KPSS',values[3]],['Asgari KPSS',values[4]],['Görev',values[5]]].forEach(([label,value])=>{
            const p=document.createElement('p');p.className='position-meta';const b=document.createElement('b');b.textContent=label+': ';p.append(b,document.createTextNode(String(value)));card.append(p);
          });
          cards.append(card);
        });
        content.append(cards);
      }
    }
    // Ayrı kadro kartları oluşturulduysa tüm ilan bölümlerini ikinci kez genel şart gibi gösterme.
    if(!extracted.length){
      const departments=rules.departments||item.departments||[];
      const conditions=rules.department_conditions||rules.department_requirements||rules.department_requirement||rules.department_condition||[];
      const conditionList=Array.isArray(conditions)?conditions:(conditions?[conditions]:[]);
      const departmentRows=(Array.isArray(departments)?departments:typeof departments==='string'?departments.split(/[,;/|]/).map(x=>x.trim()).filter(Boolean):[]).map((department,index)=>[department,conditionList[index]||list(rules.education_levels)||'İlanda ayrıca belirtilmemiş']);
      if(!departmentRows.length)conditionList.forEach(value=>departmentRows.push(['Belirtilen bölüm şartı',value]));
      if(departmentRows.length){
        const h=document.createElement('h2');h.textContent='Bölüm şartları';content.append(h);
        const grid=document.createElement('div');grid.className='position-detail-list';
        departmentRows.forEach(([name,condition])=>{const card=document.createElement('article');card.className='position-detail-card';const title=document.createElement('h3');title.textContent=name;const p=document.createElement('p');p.textContent=condition;card.append(title,p);grid.append(card)});
        content.append(grid);
      }
    }
    if(content.childNodes.length)target.replaceChildren(...content.childNodes);
  }
  function updateRules(rules,item){
    const target=$('#live-rules');if(!target)return;
    const labels=[['kpss_year','KPSS yılı'],['age_as_of','Yaşın hesaplanacağı tarih'],['gender','Cinsiyet'],
      ['residency_requirement','İkamet şartı'],['exam_type','Sınav türü'],['experience','Deneyim'],
      ['military_status','Askerlik'],['application_place','Başvuru yeri'],['application_method_detail','Başvuru yöntemi'],
      ['contact_info','İletişim']];
    const rows=[];
    const hasSeparatePositions=extractNoticePositions(item||{}).length>1;
    labels.forEach(([key,label])=>{if(rules[key]&&!(hasSeparatePositions&&['kpss_year'].includes(key)))rows.push([label,String(rules[key])])});
    [['kpss_score_types','KPSS puan türü'],['education_levels','Öğrenim düzeyi'],['departments','Bölüm'],
     ['driving_license','Ehliyet'],['special_conditions','Özel şartlar'],['required_documents','Gerekli belgeler'],
     ['application_steps','Başvuru adımları'],['language_requirements','Yabancı dil şartı'],['other_conditions','Diğer koşullar']]
     .forEach(([key,label])=>{const value=list(rules[key]);if(value&&!(hasSeparatePositions&&['kpss_score_types','education_levels','departments'].includes(key)))rows.push([label,value])});
    // Do not erase server-rendered conditions when structured API fields are absent.
    if(!rows.length)return;
    const heading=document.createElement('h2');heading.textContent='Yapılandırılmış başvuru koşulları';
    const ul=document.createElement('ul');
    rows.forEach(([label,value])=>{const li=document.createElement('li'),b=document.createElement('b');b.textContent=label+': ';li.append(b,document.createTextNode(value));ul.append(li)});
    const note=document.createElement('p');note.textContent='Bu alanlar resmî duyuru metninden yapılandırılmıştır. İlanın bütün özel şartları için resmî metni okuyun.';
    target.replaceChildren(heading,ul,note);
  }
  function updateEvidence(item){
    const current=$('#live-ai-evidence');if(!current)return;
    const entries=Array.isArray(item.ai_evidence)?item.ai_evidence:[];
    const details=document.createElement('details');details.id='live-ai-evidence';details.className='ai-evidence';
    if(!entries.length){details.hidden=true;current.replaceWith(details);return}
    const summary=document.createElement('summary');summary.textContent='Yapay zekâ özetinin dayandığı kaynak alıntıları ('+entries.length+')';
    const ul=document.createElement('ul');
    entries.slice(0,10).forEach(entry=>{
      const url=officialUrl(entry.source_url);if(!url)return;
      const li=document.createElement('li'),q=document.createElement('q');q.textContent=entry.quote||'';
      const a=document.createElement('a');a.href=url;a.target='_blank';a.rel='noopener noreferrer';a.textContent='Kaynağı aç';
      li.append(q,document.createTextNode(' '),a);ul.append(li);
    });
    details.append(summary,ul);current.replaceWith(details);
  }
  function updateSources(item,links){
    const box=$('#live-source-box');if(!box||!links.length)return;
    let panel=box.querySelector('.source-box');
    if(!panel){panel=document.createElement('div');panel.className='source-box';box.replaceChildren(panel)}
    let heading=panel.querySelector('strong');if(!heading){heading=document.createElement('strong');panel.append(heading)}
    heading.textContent='Yapay zekâ tarafından erişilip doğrulanan resmî kurum sayfaları';
    let note=panel.querySelector('p');if(!note){note=document.createElement('p');panel.append(note)}
    note.textContent='Yapay zekâ incelemesinde kullanılan resmî kurum sayfaları. Başvuru yapmadan önce güncel duyuruyu kurumun sitesinden kontrol edin.';
    let ul=panel.querySelector('#live-official-source-list');if(!ul){ul=document.createElement('ul');ul.id='live-official-source-list';panel.append(ul)}
    ul.replaceChildren();
    links.slice(0,8).forEach(source=>{const li=document.createElement('li'),a=document.createElement('a');a.href=source.url;a.target='_blank';a.rel='noopener noreferrer';a.textContent=source.name;li.append(a);ul.append(li)});
  }
  function updateApplication(item,rules){
    const target=$('#live-application-method');if(!target)return;
    const url=safeUrl(item.application_method);
    if(!url&&!rules.application_method_detail)return;
    target.replaceChildren();
    if(url){const h=document.createElement('h2');h.textContent='Başvuru sistemi';const p=document.createElement('p'),a=document.createElement('a');a.className='button-primary';a.href=url;a.target='_blank';a.rel='noopener noreferrer';a.textContent='Doğrudan başvuru portalına git →';p.append(a);target.append(h,p)}
    else if(rules.application_method_detail){const h=document.createElement('h2');h.textContent='Başvuru yöntemi';const p=document.createElement('p');p.textContent=rules.application_method_detail;target.append(h,p)}
  }
  function apply(item){
    const rules=item.eligibility_rules&&typeof item.eligibility_rules==='object'?item.eligibility_rules:{};
    const links=officialSources(item);
    updateSummary(item,links);updateFacts(item,rules);updatePositions(item,rules);
    updateRules(rules,item);updateEvidence(item);updateSources(item,links);updateApplication(item,rules);
  }
  let signature='';
  async function refresh(){
    try{
      const response=await fetch(api+'/listings/'+listingId,{cache:'no-store'});if(!response.ok)return;
      const item=await response.json();if(!item||Number(item.id)!==listingId)return;
      const next=JSON.stringify([item.ai_readable_content,item.description,item.requirements,item.ai_evidence,item.city,item.vacancy_count,item.institution,item.institution_type,item.recruitment_type,item.announcement_start_date,item.application_start_date,item.application_end_date,item.deadline,item.positions,item.eligibility_rules,item.source_links,item.application_method]);
      if(next!==signature){signature=next;apply(item)}
    }catch(e){}
  }
  refresh();setInterval(refresh,20000);
})();