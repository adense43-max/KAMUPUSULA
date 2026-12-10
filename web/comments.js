(function(){
  const script=document.currentScript;
  const api=(script&&script.dataset.api)||window.location.origin;
  const params=new URLSearchParams(location.search);
  const listingId=Number((script&&script.dataset.listingId)||params.get('id')||0);
  const root=document.getElementById('dynamic-detail')||document.querySelector('.detail-panel');
  if(!api||!listingId||!root)return;
  const el=(tag,text,className)=>{const n=document.createElement(tag);if(text!=null)n.textContent=String(text);if(className)n.className=className;return n};
  const section=el('section',null,'listing-comments dynamic-detail-section');
  section.id='listing-comments';
  const head=el('div',null,'listing-comments-head');
  const heading=el('h2','Ziyaretçi yorumları');
  const count=el('span','0 yorum','listing-comments-count');
  head.append(heading,count);
  const intro=el('p','Bu ilan hakkındaki görüş ve sorularınızı paylaşın. Yorumlar topluluk kurallarına göre denetlenir.','listing-comments-intro');
  const list=el('div',null,'listing-comments-list');
  const empty=el('p','Henüz yorum yapılmamış. İlk yorumu siz yazın.','listing-comments-empty');
  list.append(empty);
  const form=el('form',null,'listing-comment-form');
  const nameLabel=el('label','Adınız');
  const name=el('input');name.type='text';name.name='name';name.maxLength=40;name.minLength=2;name.required=true;name.autocomplete='name';name.placeholder='Görünen adınız';
  nameLabel.append(name);
  const bodyLabel=el('label','Yorumunuz');
  const body=el('textarea');body.name='body';body.rows=4;body.maxLength=1200;body.minLength=5;body.required=true;body.placeholder='İlan hakkındaki yorumunuzu yazın…';
  bodyLabel.append(body);
  const honeypot=el('div',null,'comment-honeypot');const hpLabel=el('label','Web sitesi');const hp=el('input');hp.name='website';hp.tabIndex=-1;hp.autocomplete='off';hpLabel.append(hp);honeypot.append(hpLabel);
  const started=Date.now();
  const submit=el('button','Yorumu gönder','button-primary');submit.type='submit';
  const status=el('p','','listing-comment-status');status.setAttribute('role','status');
  form.append(nameLabel,bodyLabel,honeypot,submit,status);
  section.append(head,intro,list,form);root.insertAdjacentElement('afterend',section);
  const date=value=>{const d=new Date(value);return Number.isNaN(d.getTime())?'':d.toLocaleString('tr-TR',{dateStyle:'medium',timeStyle:'short'})};
  async function load(){
    try{
      const r=await fetch(api+'/listings/'+listingId+'/comments',{cache:'no-store'});
      if(!r.ok)throw new Error('Yorumlar şu anda yüklenemiyor.');
      const data=await r.json(),rows=Array.isArray(data.comments)?data.comments:[];
      count.textContent=(data.total||rows.length)+' yorum';
      list.replaceChildren();
      if(!rows.length){list.append(el('p','Henüz yorum yapılmamış. İlk yorumu siz yazın.','listing-comments-empty'));return}
      rows.forEach(item=>{
        const card=el('article',null,'listing-comment');
        const meta=el('div',null,'listing-comment-meta');
        meta.append(el('strong',item.author_name||'Ziyaretçi'),el('time',date(item.created_at)));
        card.append(meta,el('p',item.body||'','listing-comment-body'));list.append(card);
      });
    }catch(e){list.replaceChildren(el('p',e.message,'listing-comments-empty'))}
  }
  form.addEventListener('submit',async event=>{
    event.preventDefault();submit.disabled=true;status.textContent='Gönderiliyor…';
    try{
      const r=await fetch(api+'/listings/'+listingId+'/comments',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:name.value,body:body.value,website:hp.value,form_started_at:started})});
      const data=await r.json().catch(()=>({}));
      if(!r.ok)throw new Error(data.detail||'Yorum gönderilemedi.');
      status.textContent=data.message||'Yorumunuz alındı.';
      form.reset();
      await load();
    }catch(e){status.textContent=e.message}
    finally{submit.disabled=false}
  });
  load();
})();