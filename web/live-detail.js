(function(){
  const script=document.currentScript;
  const api=(script&&script.dataset.api)||window.location.origin;
  const listingId=Number(script&&script.dataset.listingId);
  if(!api||!listingId)return;
  const $=selector=>document.querySelector(selector);
  const esc=value=>String(value==null?'':value).replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  const list=value=>{
    if(value==null||value==='')return '';
    if(Array.isArray(value))return value.map(list).filter(Boolean).join(', ');
    if(typeof value==='object')return Object.entries(value).map(([key,part])=>{const text=list(part);return text?key.replace(/_/g,' ')+': '+text:''}).filter(Boolean).join(' · ');
    return String(value).replace(/<[^>]+>/g,' ').replace(/&nbsp;|&#160;/gi,' ').replace(/\s+/g,' ').trim();
  };
  const safeUrl=value=>{try{const u=new URL(String(value||''));return u.protocol==='https:'?u.href:''}catch(e){return ''}};
  // Keep every secure source link visible; institutional domains are not limited to gov.tr.
  // A link being present does not itself mean the notice content was independently verified.
  const officialUrl=value=>safeUrl(value);
  const officialSources=item=>(Array.isArray(item.source_links)?item.source_links:[])
    .map(x=>({url:officialUrl(x&&x.source_url),name:String(x&&x.source_name||'İlan kaynağı')}))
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
    // Remove unrelated source-site community promotions accidentally captured with the notice.
    source=source.replace(/\bYeni\s+MemurJet\s+Forum\s+açıldı[\s\S]{0,500}?\bForuma\s+göz\s+at\b[\s\S]{0,100}/gi,' ')
      .replace(/\s+/g,' ').trim();
    source=source
      .replace(/(?:Resm[iî])\s+ilan\s+metni\s*\(?(?:PDF|pdf)\)?\s*(?:PDF)?\s*[·•|—-]?\s*Kaynak\s*:\s*[^.]{0,180}/gi,' ')
      .replace(/(?:Resm[iî])\s+ilan\s+sayfası\s*\(\s*PDF\s+kaydı\s*\)\s*PDF\s*[·•|—-]?\s*Kaynak\s*:\s*[^.]{0,180}/gi,' ')
      .replace(/Kaynak\s*:\s*(?:Kariyer Kapısı|MemurAlım|Strateji ve Bütçe Başkanlığı|SBB Kamu İlan)[^.]{0,220}/gi,' ')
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
      let line=original.trim().replace(/^[|—]\s*/,'');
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
    let paragraph=[],listItems=[];
    const flush=()=>{if(paragraph.length){out.push('<p>'+esc(paragraph.join(' '))+'</p>');paragraph=[];}};
    const flushList=()=>{if(listItems.length){out.push('<ul>'+listItems.map(value=>'<li>'+esc(value)+'</li>').join('')+'</ul>');listItems=[];}};
    body.forEach(line=>{
      if(/^##\s+/.test(line)){flush();flushList();out.push('<h3>'+esc(line.replace(/^##\s+/,''))+'</h3>');}
      else if(/^[-•*]\s+/.test(line)){flush();listItems.push(line.replace(/^[-•*]\s+/,''));}
      else{flushList();paragraph.push(line);}
    });
    flush();flushList();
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
    if(heading)heading.textContent=item.ai_readable_content?'İlanın kısa özeti':(noticeText?'Kaynak ilanın açıklaması':'İlan metni henüz alınamadı');
    const kicker=panel.querySelector('.ai-summary-kicker');
    if(kicker)kicker.textContent=item.ai_readable_content?'KAMUPUSULA ÖZETİ':'KAYNAK SAYFADAN ALINDI';
    const note=panel.querySelector('.ai-summary-note');
    if(note)note.textContent=item.ai_readable_content?'Bu bölüm, ilandaki bilgileri daha kolay inceleyebilmeniz için hazırlanmış yardımcı bir özettir. Kesin koşullar için resmî duyuruyu esas alın.':'Kaynak sayfadaki ilan metni aktarılmıştır. Başvuru öncesinde kurumun resmî duyurusunu kontrol edin.';
    const label=panel.querySelector('.ai-summary-source');
    if(label)label.textContent='Kaynak: '+(links.length?'Kaynak bağlantısı mevcut':'ilan metni');
  }
  function editorialArticleData(item){
    let article=item.editorial_article;
    if(typeof article==='string'){try{article=JSON.parse(article)}catch(e){article=null}}
    if(article&&typeof article==='object'&&typeof article.intro==='string'&&Array.isArray(article.sections)){
      return {intro:article.intro,sections:article.sections.filter(s=>s&&String(s.heading||s.title||'').trim()).map(s=>({
        heading:String(s.heading||s.title),paragraphs:Array.isArray(s.paragraphs)?s.paragraphs.map(list).filter(Boolean):[list(s.content||s.text)].filter(Boolean)
      })).filter(s=>s.paragraphs.length),disclaimer:String(article.disclaimer||'')};
    }
    const rules=item.eligibility_rules&&typeof item.eligibility_rules==='object'?item.eligibility_rules:{};
    const details=item.source_details&&typeof item.source_details==='object'?item.source_details:{};
    const positions=Array.isArray(rules.position_details)?rules.position_details:(Array.isArray(item.positions)?item.positions:[]);
    const education=list(rules.education_levels||rules.education_level||rules.required_education);
    const departments=list(rules.departments||rules.department);
    const scores=list(rules.kpss_score_types||rules.kpss_score_type);
    const minScore=rules.kpss_min_score??rules.min_kpss_score??rules.minimum_kpss_score??'';
    const dates=[];
    if(item.application_start_date)dates.push('Başvurular '+date(item.application_start_date)+' tarihinde başlıyor.');
    const deadline=item.application_end_date||item.deadline;
    if(deadline)dates.push('Son başvuru tarihi '+date(deadline)+'.');
    const intro=[item.institution||'İlgili kurum',item.title||'personel alımı ilanı',
      item.vacancy_count?' kapsamında '+list(item.vacancy_count)+' kişilik alım':'',
      item.city?' için '+list(item.city)+' bölgesinde':'',
      ' hakkında adayların ilanı daha kolay değerlendirebilmesi için hazırlanan açıklama.'].join('');
    const review=[];
    if(education)review.push('Öğrenim şartı: '+education+'.');
    if(departments)review.push('Bölüm/program şartı: '+departments+'.');
    if(scores)review.push('İstenen KPSS puan türü: '+scores+'.');
    if(minScore!=='')review.push('İlanda yapılandırılmış olarak görünen asgari KPSS puanı: '+list(minScore)+'.');
    if(positions.length)review.push('İlanda '+positions.length+' pozisyon/kadro kaydı bulunuyor. Her kadronun öğrenim, bölüm, puan ve kontenjan koşullarını ayrı ayrı inceleyin.');
    if(dates.length)review.push(...dates);
    const applicationLinks=Array.isArray(details.application_links)?details.application_links:[];
    const applicationUrl=applicationLinks.map(x=>safeUrl(x&&x.url)).find(Boolean)||safeUrl(item.application_method);
    const applicationText=typeof item.application_method==='string'&&!applicationUrl?item.application_method:'';
    const sections=[
      {heading:'İlanı değerlendirirken nelere bakmalısınız?',paragraphs:review.length?review:[
        'İlanın kadro/unvan bilgilerini, öğrenim düzeyini, bölüm şartlarını ve varsa KPSS koşullarını resmî duyuruda kontrol edin.',
        'Birden fazla kadro varsa her kadronun koşulları farklı olabilir. Genel şartları tüm pozisyonlara otomatik olarak uygulamayın.'
      ]},
      {heading:'Başvuru sürecinde nasıl ilerlemelisiniz?',paragraphs:[
        applicationUrl?'Başvuru işlemi için ilanda yer alan başvuru bağlantısını kullanın. Bağlantıyı açtığınızda kurumun istediği adımları ve başvuru onayını kontrol edin.':
        (applicationText?'Kaynakta belirtilen başvuru yöntemi: '+applicationText:'Başvuru yöntemi bu kayıtta net olarak ayrıştırılamadı. Başvuru kanalını resmî duyurudan doğrulayın.'),
        dates.length?dates.join(' '):'Başvuru başlangıç ve bitiş tarihleri bu kayıtta doğrulanamadı. Güncel tarihleri resmî duyurudan kontrol edin.'
      ]},
      {heading:'Başvurmadan önce kontrol listesi',paragraphs:[
        'Mezuniyet düzeyinizin ve bölüm/program adınızın ilandaki koşullarla aynı olduğundan emin olun.',
        'KPSS puan türü, puan yılı ve varsa asgari puan koşulunu kontrol edin.',
        'İstenen belgeleri ve başvurunun tamamlandığını gösteren onay/başvuru numarasını saklayın.',
        'Son başvuru tarihini ve varsa saat sınırını kurumun resmî sayfasından yeniden doğrulayın.'
      ]}
    ];
    return {intro,sections,disclaimer:'Bu rehber, KamuPusula kaydında bulunan bilgilerden oluşturulmuş açıklayıcı bir yardımcı metindir. Resmî ilan şartlarının yerine geçmez; eksik veya kadroya özel koşullar için kurumun duyurusu ve ekleri esastır.'};
  }
  function updateEditorialArticle(item){
    const existing=$('#live-editorial-article');
    if(existing)existing.remove();
    const data=editorialArticleData(item);
    if(!data||!data.sections.length)return;
    const styleId='live-editorial-article-style';
    if(!document.getElementById(styleId)){
      const style=document.createElement('style');style.id=styleId;
      style.textContent='.live-editorial-article{margin:22px 0;padding:22px;background:#f7f9fd;border:1px solid #e1e8f2;border-radius:16px;color:#243650;line-height:1.75}.live-editorial-article .article-kicker{font-size:11px;font-weight:800;letter-spacing:.07em;color:#315da8}.live-editorial-article h2{font-size:21px;margin:7px 0 12px}.live-editorial-article h3{font-size:16px;margin:19px 0 6px}.live-editorial-article p{margin:7px 0}.live-editorial-article ul{padding-left:21px}.live-editorial-article .article-disclaimer{margin-top:17px;padding:11px 13px;background:#fff8e9;border-radius:9px;font-size:12px;color:#72551c}';
      document.head.append(style);
    }
    const article=document.createElement('section');article.id='live-editorial-article';article.className='live-editorial-article';
    const kicker=document.createElement('div');kicker.className='article-kicker';kicker.textContent='KAMUPUSULA ADAY REHBERİ';
    const heading=document.createElement('h2');heading.textContent='Bu ilanı kolayca anlayın';
    const intro=document.createElement('p');intro.textContent=data.intro;
    article.append(kicker,heading,intro);
    data.sections.forEach(section=>{
      const h=document.createElement('h3');h.textContent=section.heading;article.append(h);
      section.paragraphs.forEach(value=>{const p=document.createElement('p');p.textContent=value;article.append(p)});
    });
    if(data.disclaimer){const note=document.createElement('p');note.className='article-disclaimer';note.textContent=data.disclaimer;article.append(note)}
    const summary=$('#live-ai-summary-panel');
    if(summary&&summary.parentNode)summary.insertAdjacentElement('afterend',article);
    else{
      const facts=$('#live-detail-facts');
      if(facts&&facts.parentNode)facts.insertAdjacentElement('afterend',article);
    }
  }
  function sourceFacts(item){
    const raw=String(item.ai_readable_content||item.description||item.requirements||'')
      .replace(/<[^>]+>/g,' ').replace(/&nbsp;|&#160;/gi,' ').replace(/\s+/g,' ').trim();
    const result={};
    const months={ocak:1,'şubat':2,mart:3,nisan:4,'mayıs':5,haziran:6,temmuz:7,'ağustos':8,eylül:9,ekim:10,kasım:11,aralık:12};
    const toIso=(day,month,year)=>{
      const m=months[String(month||'').toLocaleLowerCase('tr-TR')];
      if(!m)return '';
      const d=new Date(Date.UTC(Number(year),m-1,Number(day)));
      return d.getUTCFullYear()===Number(year)&&d.getUTCMonth()===m-1&&d.getUTCDate()===Number(day)
        ?String(year)+'-'+String(m).padStart(2,'0')+'-'+String(day).padStart(2,'0'):'';
    };
    const dateToken='(\d{1,2}\s+[A-Za-zÇĞİÖŞÜçğıöşü]+\s+20\d{2}|\d{1,2}[./-]\d{1,2}[./-]20\d{2})';
    const parseDate=value=>{
      const s=String(value||'').trim();
      let m=s.match(/^(\d{1,2})\s+([A-Za-zÇĞİÖŞÜçğıöşü]+)\s+(20\d{2})$/);
      if(m)return toIso(m[1],m[2],m[3]);
      m=s.match(/^(\d{1,2})[./-](\d{1,2})[./-](20\d{2})$/);
      if(!m)return '';
      const d=new Date(Date.UTC(Number(m[3]),Number(m[2])-1,Number(m[1])));
      return d.getUTCFullYear()===Number(m[3])&&d.getUTCMonth()===Number(m[2])-1&&d.getUTCDate()===Number(m[1])
        ?String(m[3])+'-'+String(m[2]).padStart(2,'0')+'-'+String(m[1]).padStart(2,'0'):'';
    };
    const range=new RegExp('(?:başvuru\\s+tarihleri|başvuru\\s+dönemi)\\s*[:：]?\\s*'+dateToken+'\\s*[-–—]\\s*'+dateToken,'i').exec(raw);
    if(range){result.application_start_date=parseDate(range[1]);result.application_end_date=parseDate(range[2]);}
    const labelled=[
      ['application_start_date',new RegExp('(?:başvuru(?:ların)?\\s+başlangıç(?:\\s+tarihi)?|başvuruların\\s+başlayacağı\\s+tarih)\\s*[:：-]?\\s*'+dateToken,'i')],
      ['application_end_date',new RegExp('(?:son\\s+başvuru(?:\\s+tarihi)?|başvuru\\s+bitiş(?:\\s+tarihi)?)\\s*[:：-]?\\s*'+dateToken,'i')],
      ['announcement_start_date',new RegExp('(?:ilan|yayın|yayımlanma)\\s+tarihi\\s*[:：-]?\\s*'+dateToken,'i')]
    ];
    labelled.forEach(([key,re])=>{const m=re.exec(raw);if(m&&!result[key])result[key]=parseDate(m[1]);});
    // Detect structured recruitment tables generically; do not assign table cells to global conditions.
    result.has_position_table=/(?:bölüm|pozisyon|unvan|kadro)[\s\S]{0,180}(?:kpss|puan türü|personel sayısı|kontenjan)[\s\S]{0,180}(?:kontenjan|personel sayısı|sınava çağrılacak|puan türü)/i.test(raw);
    return result;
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
  function updateFacts(item,rules){
    const target=$('#live-detail-facts');if(!target)return;
    const source=sourceFacts(item);
    const positionRows=extractNoticePositions(item);
    const hasPositionTable=source.has_position_table||positionRows.length>1||
      (Array.isArray(rules.position_details)&&rules.position_details.length>0)||
      (Array.isArray(item.positions)&&item.positions.length>1);
    const city=item.city;
    const vacancy=item.vacancy_count;
    const start=item.application_start_date||source.application_start_date;
    const end=item.application_end_date||source.application_end_date||item.deadline;
    const facts=[
      ['Kurum',item.institution],['Şehir / çalışma bölgesi',city],['Alım türü',item.recruitment_type],
      ['Kontenjan',vacancy],['İlan tarihi',item.announcement_start_date?date(item.announcement_start_date):''],
      ['Başvuru başlangıcı',start?date(start):''],['Son başvuru',end?date(end):''],
      ...(!hasPositionTable?[['KPSS puan türü',list(rules.kpss_score_types||rules.kpss_score_type)],
        ['Asgari KPSS puanı',minimumKpssFromNotice(item)||rules.kpss_min_score||rules.min_kpss_score||rules.minimum_kpss_score],['KPSS yılı',rules.kpss_year],
        ['Öğrenim',list(rules.education_levels||rules.education_level)],['Bölüm',list(rules.departments||rules.department)]]:[]),
      ...(!hasPositionTable?[
        ['Yaş',rules.age_min||rules.age_max?String(rules.age_min||'—')+' - '+String(rules.age_max||'—'):'' ],
        ['Cinsiyet',rules.gender],['Ehliyet',list(rules.driving_license)],['İkamet şartı',rules.residency_requirement]
      ]:[])
    ];
    const fragment=document.createDocumentFragment();
    facts.forEach(([label,value])=>{if(value==null||value===''||/^kurum bilgisi ilan detayında doğrulanacak$/i.test(String(value))||/^belirtilmemiş$/i.test(String(value)))return;fragment.append(fact(label,value));});
    const details=item.source_details&&typeof item.source_details==='object'?item.source_details:{};
    const applicationLinks=Array.isArray(details.application_links)?details.application_links:[];
    const applicationUrl=applicationLinks.map(link=>safeUrl(link&&link.url)).find(Boolean)||safeUrl(item.application_method);
    if(applicationUrl){
      const action=document.createElement('div');action.className='detail-overview-application';
      const link=document.createElement('a');link.className='button-primary';link.href=applicationUrl;link.target='_blank';link.rel='noopener noreferrer';link.textContent='Başvuru yap →';
      action.append(link);fragment.append(action);
    }
    target.replaceChildren(fragment);
  }
  function extractNoticePositions(item){
    const raw=String(item.ai_readable_content||item.description||item.requirements||'')
      .replace(/<[^>]+>/g,' ').replace(/&nbsp;|&#160;/gi,' ').replace(/\s+/g,' ').trim();
    if(!raw)return [];
    const role='Destek\s+Personeli(?:\s*\\([^)]*\\))?|Büro\s+Görevlisi|Koruma\s+ve\s+Güvenlik\s+Görevlisi|Uzman\s+Yardımcısı|Uzman|Mühendis|Mimar|Avukat|Tekniker|Teknisyen|Memur|Şoför|İşçi|Akademik\s+Personel';
    const headerRe=new RegExp('('+role+')\\s+KPSS\\s*(P\\d{1,3})(?:\\s*(\\d{2,3})\\s*puandan\\s*az\\s*olmamak|\\s*en\\s*az\\s*(\\d{2,3})\\s*puan)?','gi');
    const header=value=>{
      const found=[...String(value||'').matchAll(headerRe)];
      if(!found.length)return null;
      const m=found[found.length-1];
      return {name:m[1].replace(/\s+/g,' ').trim(),scoreType:m[2].toUpperCase(),minimumScore:m[3]||m[4]||''};
    };
    const kadro=/Kadro\s*(?:No|Numarası|Numara)\s*[:：#-]?\s*(\d{5,7})/gi,hits=[];let km;
    while((km=kadro.exec(raw))!==null)hits.push({id:km[1],start:km.index,end:kadro.lastIndex});
    if(hits.length){
      return hits.map((hit,i)=>{
        const text=raw.slice(hit.end,hits[i+1]?.start||raw.length).trim();
        const education=(text.match(/Öğrenim\s*[:：]?\s*([^|]+)/i)||[])[1]||'';
        const departments=(text.match(/Bölüm\s*[:：]?\s*([\s\S]*?)(?=\s+(?:Destek\s+Personeli|Büro\s+Görevlisi|Memur|Mühendis|Tekniker|Uzman)\b|$)/i)||[])[1]||'';
        const h=header(text),score=text.match(/KPSS\s*(P\d{1,3})\s*(?:(\d{2,3})\s*puandan\s*az\s*olmamak|en\s*az\s*(\d{2,3})\s*puan)?/i);
        return {id:hit.id,name:h?.name||'Kadro '+(i+1)+' · unvan kaynakta ayrı belirtilmemiş',
          education:education.trim(),departments:departments.trim(),
          scoreType:h?.scoreType||score?.[1]?.toUpperCase()||'',minimumScore:h?.minimumScore||score?.[2]||score?.[3]||'',text};
      }).filter(x=>x.text.length>15);
    }
    const marker=/Öğrenim\s*[:：]/gi,marks=[];let m;
    while((m=marker.exec(raw))!==null)marks.push({start:m.index,valueStart:marker.lastIndex});
    if(!marks.length)return [];
    let pending=header(raw.slice(0,marks[0].start));
    const parsed=[];
    marks.forEach((mark,i)=>{
      const block=raw.slice(mark.valueStart,marks[i+1]?.start||raw.length).trim();
      const dep=/\bBölüm\s*[:：]\s*/i.exec(block);
      const education=dep?block.slice(0,dep.index).replace(/[|]\s*$/,'').trim():block;
      let departments=dep?block.slice(dep.index+dep[0].length).trim():'';
      departments=departments.split(/\s+(?:\"\"\s*[:：]|—\s*[:：]|Başvuru şartları\b)/i)[0].trim();
      const next=header(departments);
      if(next){
        const idx=departments.toLocaleLowerCase('tr-TR').lastIndexOf(next.name.toLocaleLowerCase('tr-TR'));
        if(idx>=0)departments=departments.slice(0,idx).trim();
      }
      parsed.push({
        id:String(i+1),
        name:pending?.name||'Kadro '+(i+1)+' · unvan kaynakta ayrı belirtilmemiş',
        education:education.replace(/^[:：]\s*/,'').trim(),
        departments:departments.replace(/[|]\s*$/,'').trim(),
        scoreType:pending?.scoreType||'',minimumScore:pending?.minimumScore||'',text:block
      });
      pending=next;
    });
    return parsed.filter(x=>x.education||x.departments||x.text);
  }
  function updatePositions(item,rules){
    const target=$('#live-position-section');if(!target)return;
    const content=document.createElement('div');
    const extracted=extractNoticePositions(item);
    const source=sourceFacts(item);
    const details=Array.isArray(rules.position_details)?rules.position_details:[];
    // When the source parser has preserved the original table rows, keep them
    // together in a real table instead of turning each cell into a separate card.
    if(details.length&&details.every(row=>row&&typeof row==='object'&&row.position)){
      const heading=document.createElement('h2');heading.textContent='Pozisyonlar ve kadrolar';
      const intro=document.createElement('p');intro.className='position-section-intro';
      intro.textContent=details.length+' pozisyon · '+details.reduce((sum,row)=>sum+(Number(row.vacancy_count)||0),0)+' kadro';
      const wrap=document.createElement('div');wrap.className='position-table-wrap';wrap.setAttribute('role','region');wrap.setAttribute('aria-label','Pozisyon ve kadro tablosu');wrap.tabIndex=0;
      const table=document.createElement('table');table.className='position-source-table';
      const headers=['Ünvan','Kadro','Öğrenim','Bölüm / aranan şartlar','KPSS puan türü','Asgari puan'];
      const thead=document.createElement('thead'),headRow=document.createElement('tr');
      headers.forEach(label=>{const th=document.createElement('th');th.scope='col';th.textContent=label;headRow.append(th)});
      thead.append(headRow);table.append(thead);
      const tbody=document.createElement('tbody');
      details.forEach(row=>{
        const tr=document.createElement('tr');
        const values=[
          row.position,
          row.vacancy_count,
          list(row.education_levels||row.education||row.required_education),
          list(row.departments||row.department||row.duty||row.description),
          list(row.kpss_score_types||row.exam_type||row.score_types),
          row.kpss_min_score??row.minimum_kpss_score??row.minimum_score??''
        ];
        values.forEach((value,index)=>{
          const td=document.createElement('td');td.dataset.label=headers[index];
          const text=value==null||value===''?'—':String(value);
          if(index===1){td.className='position-table-quota';td.textContent=text;}
          else if(index===3&&text.length>190){
            const preview=document.createElement('span');preview.className='position-department-preview';
            preview.textContent=text.slice(0,170).replace(/[,;\\s]+$/,'')+'… ';
            const more=document.createElement('details');more.className='position-department-more';
            const toggle=document.createElement('summary');toggle.textContent='Tüm bölümleri göster';
            const full=document.createElement('p');full.textContent=text;
            more.append(toggle,full);td.append(preview,more);
          }else td.textContent=text;
          tr.append(td);
        });
        tbody.append(tr);
      });
      table.append(tbody);wrap.append(table);content.append(heading,intro,wrap);target.replaceChildren(...content.childNodes);return;
    }
    if(source.has_position_table&&!extracted.length&&!details.length){
      const heading=document.createElement('h2');heading.textContent='Kadro ve bölüm tablosu';
      const note=document.createElement('p');note.className='position-section-intro';
      note.textContent='Resmî ilanda birden fazla bölüm, KPSS puan türü ve kontenjan grubu bulunuyor. Bu grupların eşleşmesi güvenilir biçimde ayrılamadığı için tek bir KPSS şartı tüm ilana uygulanmadı. Başvuru yapacağınız grubu resmî tablodan kontrol edin.';
      content.append(heading,note);target.replaceChildren(...content.childNodes);return;
    }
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
          p.duty||p.duties||p.description||'—',p.other_conditions||'',p.preferences||''];
      });
      if(rows.length){
        const h=document.createElement('h2');h.textContent='Pozisyon bilgileri';content.append(h);
        const cards=document.createElement('div');cards.className='position-detail-list';
        rows.forEach((values,index)=>{
          const card=document.createElement('details');card.className='position-detail-card position-accordion';
          const summary=document.createElement('summary');
          const title=document.createElement('span');title.textContent=values[0];
          const quota=document.createElement('b');quota.textContent=values[1]&&values[1]!=='Belirtilmemiş'?String(values[1])+' kontenjan':'Pozisyon ayrıntıları';
          summary.append(title,quota);
          const body=document.createElement('div');body.className='position-condition';
          [['Kontenjan',values[1]],['Öğrenim',values[2]],['Sınav / KPSS',values[3]],['Asgari KPSS',values[4]],['Görev yeri',values[5]],['Özel şartlar',values[6]],['Tercih sebepleri',values[7]]].filter(([,value])=>value&&String(value).trim()).forEach(([label,value])=>{
            const p=document.createElement('p');p.className='position-meta';const b=document.createElement('b');b.textContent=label+': ';p.append(b,document.createTextNode(String(value)));body.append(p);
          });
          card.append(summary,body);cards.append(card);
        });
        content.append(cards);
      }
    }
    // Bölüm listeleri pozisyon değildir; bunları ayrı kadro kartı gibi göstermeyiz.
    // Kaynakta kadro eşleşmesi net değilse, tek bir genel şart üretmek yerine belirsizliği korur.
    target.replaceChildren(...content.childNodes);
  }
  function makeDisclosure(title, meta){
    const details=document.createElement('details');details.className='source-detail-card detail-accordion';
    const summary=document.createElement('summary');summary.className='detail-accordion-summary';
    const label=document.createElement('span');label.textContent=title;summary.append(label);
    if(meta){const badge=document.createElement('span');badge.className='detail-accordion-count';badge.textContent=meta;summary.append(badge)}
    const body=document.createElement('div');body.className='detail-accordion-body';
    details.append(summary,body);return {details,body};
  }
  function updateRules(rules,item){
    const target=$('#live-rules');if(!target)return;
    const labels=[['kpss_year','KPSS yılı'],['age_as_of','Yaşın hesaplanacağı tarih'],['gender','Cinsiyet'],
      ['residency_requirement','İkamet şartı'],['exam_type','Sınav türü'],['experience','Deneyim'],
      ['military_status','Askerlik'],['application_place','Başvuru yeri'],['application_method_detail','Başvuru yöntemi'],
      ['contact_info','İletişim']];
    const rows=[];
    const hasSeparatePositions=extractNoticePositions(item||{}).length>1||sourceFacts(item||{}).has_position_table||
      (Array.isArray(rules.position_details)&&rules.position_details.length>0)||
      (Array.isArray(item&&item.positions)&&item.positions.length>1);
    labels.forEach(([key,label])=>{if(rules[key]&&!(hasSeparatePositions&&['kpss_year'].includes(key)))rows.push([label,String(rules[key])])});
    [['kpss_score_types','KPSS puan türü'],['education_levels','Öğrenim düzeyi'],['departments','Bölüm'],
     ['driving_license','Ehliyet'],['special_conditions','Özel şartlar'],['required_documents','Gerekli belgeler'],
     ['application_steps','Başvuru adımları'],['language_requirements','Yabancı dil şartı'],['other_conditions','Diğer koşullar']]
      .forEach(([key,label])=>{const value=list(rules[key]);if(value&&!(hasSeparatePositions&&['kpss_score_types','education_levels','departments'].includes(key)))rows.push([label,value])});
    if(!rows.length){target.replaceChildren();return}
    const panel=makeDisclosure('Kaynak metinden çıkarılan başvuru koşulları',rows.length+' koşul');
    const ul=document.createElement('ul');
    rows.forEach(([label,value])=>{const li=document.createElement('li'),b=document.createElement('b');b.textContent=label+': ';li.append(b,document.createTextNode(value));ul.append(li)});
    const note=document.createElement('p');note.textContent='Bu bilgiler kaynak metinden otomatik çıkarılmıştır; eksik veya hatalı ayrıştırılmış olabilir. Başvuru öncesinde kaynak duyurudaki şartları kontrol edin.';
    panel.body.append(ul,note);target.replaceChildren(panel.details);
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
  function updateSourceCards(item){
    const target=$('#live-source-cards');if(!target)return;
    const data=item.source_details&&typeof item.source_details==='object'?item.source_details:{};
    const sections=Array.isArray(data.sections)?data.sections:[];
    const facts=data.facts&&typeof data.facts==='object'?data.facts:{};
    const links=Array.isArray(data.application_links)?data.application_links:[];
    const fragment=document.createDocumentFragment();
    const heading=document.createElement('h2');heading.textContent='İlanın diğer bilgi kartları';
    const cards=document.createElement('div');cards.className='source-detail-cards';
    const display=value=>{
      if(value==null||value==='')return '';
      if(Array.isArray(value))return value.map(display).filter(Boolean).join(', ');
      if(typeof value==='object')return Object.entries(value).filter(([,v])=>v!=null&&v!=='').map(([k,v])=>k.replace(/_/g,' ')+': '+display(v)).join(' · ');
      return String(value).replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi,' ')
        .replace(/<[^>]+>/g,' ').replace(/&nbsp;|&#160;/gi,' ').replace(/\s+/g,' ').trim();
    };
    const cleanCardValues=values=>{
      const source=(Array.isArray(values)?values:[values]).map(display).filter(Boolean);
      const joined=source.join(' ').toLocaleLowerCase('tr-TR');
      const hasFilterChips=/\btümü\b/.test(joined)&&/\d+\s+pozisyon\b/.test(joined);
      const filtered=source.filter(value=>{
        const key=value.trim().toLocaleLowerCase('tr-TR');
        if(hasFilterChips&&['tümü','lisans','ortaöğretim','ön lisans'].includes(key))return false;
        if(/^\d+\s+pozisyon(?:\s*[·•|/]\s*\d+)?$/i.test(key))return false;
        if(/memurjet\s+forum|adaylar\s+ve\s+memurlar\s+soruyor|foruma\s+göz\s+at/i.test(key))return false;
        if(/^(?:tüm pozisyonları göster(?:\s*\(\d+\))?|yeni ilanları ilk sen gör|ilgilendiğin kadrolar için anlık bildirim al|uygulamayı indir|bildirimleri aç)[.!]?$/i.test(key))return false;
        return true;
      });
      const seen=new Set();
      return filtered.filter(value=>{const key=value.trim().replace(/\s+/g,' ').toLocaleLowerCase('tr-TR');if(seen.has(key))return false;seen.add(key);return true});
    };
    const appendValues=(body,values)=>{
      values=cleanCardValues(values);
      const ul=document.createElement('ul');
      for(let i=0;i<values.length;i++){
        const raw=display(values[i]);if(!raw)continue;
        const cleaned=raw.replace(/^[\s–—-]+/,'').trim();
        const inline=cleaned.match(/^(son başvuru(?: tarihi)?|başvuru bitiş tarihi|başvuru(?: başlangıç)? tarihi|başvuru başlangıcı|başlangıç tarihi)\s*[:：-]\s*(.+)$/i);
        const label=/^(son başvuru(?: tarihi)?|başvuru bitiş tarihi|başvuru(?: başlangıç)? tarihi|başvuru başlangıcı|başlangıç tarihi)$/i.test(cleaned);
        if(inline||(label&&values[i+1]&&!/^(?:son başvuru|başvuru|başlangıç)/i.test(String(values[i+1]).trim()))){
          const li=document.createElement('li');li.className='source-detail-pair';
          const b=document.createElement('b');b.textContent=inline?inline[1]:cleaned;
          const span=document.createElement('span');span.textContent=inline?inline[2]:display(values[++i]).replace(/^[\s–—-]+/,'').trim();
          li.append(b,span);ul.append(li);
        }else{const li=document.createElement('li');li.textContent=raw;ul.append(li)}
      }
      if(ul.childElementCount)body.append(ul);
    };
    const checklist=Array.isArray(data.candidate_checklist)?data.candidate_checklist.filter(Boolean):[];
    if(checklist.length){
      const panel=makeDisclosure('Başvuru öncesi aday kontrol listesi',checklist.length+' madde');
      panel.details.classList.add('source-editorial-card','candidate-checklist-card');
      appendValues(panel.body,checklist);cards.append(panel.details);
    }
    const labels={kpss:'KPSS bilgileri',work_type:'Çalışma şekli',vacancy_count:'Kontenjan',city:'Çalışma yeri',recruitment_type:'İstihdam türü',application_start_date:'Başvuru başlangıcı',application_end_date:'Son başvuru'};
    const overview=Object.entries(facts).filter(([key,value])=>value!==null&&value!==''&&key!=='vacancy_count'&&key!=='city'&&key!=='recruitment_type'&&key!=='application_start_date'&&key!=='application_end_date');
    if(overview.length){
      const panel=makeDisclosure('Ek ilan bilgileri',overview.length+' bilgi');
      const grid=document.createElement('div');grid.className='source-detail-facts';
      overview.forEach(([key,value])=>{const row=document.createElement('div');row.className='source-detail-fact';const b=document.createElement('b');b.textContent=labels[key]||key.replace(/_/g,' ');const span=document.createElement('span');span.textContent=display(value);row.append(b,span);grid.append(row)});
      panel.body.append(grid);cards.append(panel.details);
    }
    sections.forEach(section=>{
      if(!section||!String(section.title||'').trim()||!Array.isArray(section.content)||/^aranan bölüm her pozisyonun altında yazılı[.!]?$/i.test(String(section.title).trim()))return;
      const rawContent=section.content??section.text??section.paragraphs??section.items??[];
      const values=cleanCardValues(rawContent);
      if(!values.length)return;
      const panel=makeDisclosure(String(section.title),values.length+' bilgi');
      const dateCard=/başvuru.*tarih|tarih.*başvuru/i.test(String(section.title));
      if(dateCard&&values.length===1&&/[0-9]{1,2}[./-][0-9]{1,2}[./-]20[0-9]{2}|20[0-9]{2}[./-][0-9]{1,2}[./-][0-9]{1,2}/.test(values[0])){
        const ul=document.createElement('ul'),li=document.createElement('li');li.className='source-detail-pair';
        const b=document.createElement('b');b.textContent=String(section.title);
        const span=document.createElement('span');span.textContent=display(values[0]);li.append(b,span);ul.append(li);panel.body.append(ul);
      }else{
        const listLike=/pozisyon|kadro|şart|belge|dikkat|sık sorulan|diğer açıklama|başvuru.*tarih|tarih.*başvuru/i.test(section.title);
        if(listLike&&values.length>1)appendValues(panel.body,values);
        else values.forEach(value=>{const p=document.createElement('p');p.textContent=display(value);panel.body.append(p)});
      }
      cards.append(panel.details);
    });
    const safeLinks=links.map(link=>({label:String(link&&link.label||'Başvuru bağlantısı'),url:safeUrl(link&&link.url)})).filter(link=>link.url).slice(0,1);
    const appUrls=new Set(safeLinks.map(link=>link.url));
    const officialLinks=(Array.isArray(data.official_links)?data.official_links:[])
      .map(link=>({label:String(link&&link.label||'Resmî kurum duyurusu'),url:safeUrl(link&&link.url)}))
      .filter(link=>link.url&&!appUrls.has(link.url));
    if(officialLinks.length){
      const panel=makeDisclosure('Kurum ve duyuru bağlantıları',officialLinks.length+' bağlantı');
      const ul=document.createElement('ul');
      officialLinks.forEach(link=>{const li=document.createElement('li'),a=document.createElement('a');a.href=link.url;a.target='_blank';a.rel='noopener noreferrer';a.textContent=link.label||'Resmî duyuruyu aç';li.append(a);ul.append(li)});
      panel.body.append(ul);cards.append(panel.details);
    }
    if(!cards.childElementCount){target.replaceChildren();return}
    fragment.append(heading,cards);target.replaceChildren(fragment);
  }
  function updateSources(){
    const box=$('#live-source-box');if(box)box.replaceChildren();
  }
  function updateApplication(item,rules){
    const target=$('#live-application-method');if(!target)return;
    const sourceDetails=item.source_details&&typeof item.source_details==='object'?item.source_details:{};
    const sourceApplicationLinks=Array.isArray(sourceDetails.application_links)?sourceDetails.application_links.map(link=>safeUrl(link&&link.url)).filter(Boolean):[];
    const url=sourceApplicationLinks[0]||safeUrl(item.application_method);
    target.replaceChildren();
    if(sourceApplicationLinks.length||!url&&!rules.application_method_detail)return;
    if(url){const h=document.createElement('h2');h.textContent='Başvuru sistemi';const p=document.createElement('p'),a=document.createElement('a');a.className='button-primary';a.href=url;a.target='_blank';a.rel='noopener noreferrer';a.textContent='Doğrudan başvuru portalına git →';p.append(a);target.append(h,p)}
    else if(rules.application_method_detail){const h=document.createElement('h2');h.textContent='Başvuru yöntemi';const p=document.createElement('p');p.textContent=rules.application_method_detail;target.append(h,p)}
  }
  function apply(item){
    const rules=item.eligibility_rules&&typeof item.eligibility_rules==='object'?item.eligibility_rules:{};
    const links=officialSources(item);
    updateSummary(item,links);updateEditorialArticle(item);updateFacts(item,rules);updatePositions(item,rules);updateSourceCards(item);
    updateRules(rules,item);updateEvidence(item);updateSources(item,links);updateApplication(item,rules);
  }
  let signature='';
  async function refresh(){
    try{
      const response=await fetch(api+'/listings/'+listingId,{cache:'no-store'});if(!response.ok)return;
      const item=await response.json();if(!item||Number(item.id)!==listingId)return;
      const next=JSON.stringify([item.ai_readable_content,item.description,item.requirements,item.ai_evidence,item.city,item.vacancy_count,item.institution,item.institution_type,item.recruitment_type,item.announcement_start_date,item.application_start_date,item.application_end_date,item.deadline,item.positions,item.eligibility_rules,item.source_links,item.application_method,item.source_details,item.editorial_article,item.editorial_article_status]);
      if(next!==signature){signature=next;apply(item)}
    }catch(e){}
  }
  refresh();setInterval(refresh,20000);
})();