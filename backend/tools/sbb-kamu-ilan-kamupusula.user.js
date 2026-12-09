// ==UserScript==
// @name         KamuPusula – SBB Kamu İlan Aktarımı
// @namespace    https://kamupusula.onrender.com/
// @version      1.0.0
// @description  SBB Kamu İlan portalındaki ilanları ve erişilebilen PDF metinlerini KamuPusula inceleme kuyruğuna aktarır.
// @match        https://kamuilan.sbb.gov.tr/*
// @grant        GM_xmlhttpRequest
// @grant        GM_addStyle
// @grant        GM_getValue
// @grant        GM_setValue
// @connect      kamupusula-api.onrender.com
// @connect      kamuilan.sbb.gov.tr
// @require      https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js
// ==/UserScript==

(() => {
  "use strict";
  const API = "https://kamupusula-api.onrender.com";
  const INGEST_URL = API + "/ingest/sbb/browser";
  const INGEST_TOKEN = "PASTE_TOKEN_HERE";
  const ROOT = "https://kamuilan.sbb.gov.tr";
  const MAX_PAGES = 40;
  const MAX_RECORDS = 1200;

  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  const absolute = href => {
    try {
      const url = new URL(href, location.href);
      return url.protocol === "https:" && url.hostname === "kamuilan.sbb.gov.tr" ? url.href : null;
    } catch { return null; }
  };
  const detailLinks = doc => [...doc.querySelectorAll('a[href*="ilanDetay.aspx"]')]
    .map(a => ({url:absolute(a.getAttribute("href")), title:(a.innerText || a.textContent || "").trim()}))
    .filter(x => x.url && /[?&]kod=/i.test(x.url));
  const clean = value => String(value || "").replace(/\u00a0/g," ").replace(/[ \t]+/g," ").replace(/\n{3,}/g,"\n\n").trim();

  function requestText(url) {
    return fetch(url, {credentials:"include", redirect:"follow", cache:"no-store"})
      .then(async response => {
        if (!response.ok) throw new Error("HTTP " + response.status);
        const finalUrl = new URL(response.url);
        if (finalUrl.hostname !== "kamuilan.sbb.gov.tr") throw new Error("SBB dışı yönlendirme engellendi");
        return response.text();
      });
  }

  async function requestPostback(page) {
    const body = new URLSearchParams(page.fields || []);
    body.set("__EVENTTARGET", page.target);
    body.set("__EVENTARGUMENT", page.argument || "");
    const response = await fetch(page.url, {
      method:"POST", credentials:"include", redirect:"follow", cache:"no-store",
      headers:{"Content-Type":"application/x-www-form-urlencoded"},
      body:body.toString()
    });
    if (!response.ok) throw new Error("ASP.NET sayfalama HTTP " + response.status);
    if (new URL(response.url).hostname !== "kamuilan.sbb.gov.tr") throw new Error("SBB dışı yönlendirme engellendi");
    return response.text();
  }

  async function collectPages() {
    const queue = [{url:location.href}];
    const seenPages = new Set();
    const links = new Map();
    while (queue.length && seenPages.size < MAX_PAGES && links.size < MAX_RECORDS) {
      const page = queue.shift();
      const key = page.url + "|" + (page.target || "") + "|" + (page.argument || "");
      if (!page.url || seenPages.has(key)) continue;
      seenPages.add(key);
      let doc = document;
      if (page.target) {
        try { doc = new DOMParser().parseFromString(await requestPostback(page), "text/html"); }
        catch { continue; }
      } else if (page.url !== location.href) {
        try { doc = new DOMParser().parseFromString(await requestText(page.url), "text/html"); }
        catch { continue; }
      }
      for (const item of detailLinks(doc)) if (!links.has(item.url)) links.set(item.url, item);

      const allPostbackAnchors = [...doc.querySelectorAll("a[href],a[onclick]")]
        .map(el => ({el, handler:(el.getAttribute("href") || "") + " " + (el.getAttribute("onclick") || "")}))
        .map(x => ({el:x.el, match:x.handler.match(/__doPostBack\(['"]([^'"]+)['"]\s*,\s*['"]([^'"]*)['"]\)/i)}))
        .filter(x => x.match && /^Page\$\d+$/i.test(x.match[2]));
      const form = doc.querySelector("form");
      const fields = form ? [...new FormData(form).entries()] : [];
      for (const item of allPostbackAnchors) {
        const nextPage = {url:page.url,target:item.match[1],argument:item.match[2],fields};
        const nextKey = nextPage.url + "|" + nextPage.target + "|" + nextPage.argument;
        if (!seenPages.has(nextKey) && !queue.some(x=>x.url===nextPage.url && x.target===nextPage.target && x.argument===nextPage.argument)) queue.push(nextPage);
      }

      const nextAnchors = [...doc.querySelectorAll("a[href],a[onclick],button[onclick],input[onclick]")]
        .filter(el => /sonraki|ileri|next|›|»/i.test(clean(el.innerText || el.textContent) + " " + (el.title || "") + " " + (el.getAttribute("aria-label") || "")));
      for (const el of nextAnchors) {
        const handler = (el.getAttribute("href") || "") + " " + (el.getAttribute("onclick") || "");
        const postback = handler.match(/__doPostBack\(['"]([^'"]+)['"]\s*,\s*['"]([^'"]*)['"]\)/i);
        if (postback) {
          const form = doc.querySelector("form");
          const fields = form ? [...new FormData(form).entries()] : [];
          const nextPage = {url:page.url,target:postback[1],argument:postback[2],fields};
          const nextKey = nextPage.url + "|" + nextPage.target + "|" + (nextPage.argument || "");
          if (!seenPages.has(nextKey) && !queue.some(x => x.url===nextPage.url && x.target===nextPage.target && x.argument===nextPage.argument)) queue.push(nextPage);
        } else {
          const href = absolute(el.getAttribute("href"));
          if (href && !seenPages.has(href+"|") && !queue.some(x=>x.url===href)) queue.push({url:href});
        }
      }
    }
    return {items:[...links.values()].slice(0,MAX_RECORDS), pages:seenPages.size};
  }

  async function extractPdfText(pdfUrl) {
    const PDFJS = globalThis.pdfjsLib || window.pdfjsLib;
    if (!pdfUrl || !PDFJS) return "";
    try {
      PDFJS.GlobalWorkerOptions.workerSrc = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js";
      const url = new URL(pdfUrl, location.href);
      if (url.protocol !== "https:" || url.hostname !== "kamuilan.sbb.gov.tr") return "";
      const response = await fetch(url.href, {credentials:"include", cache:"no-store"});
      if (!response.ok) return "";
      const bytes = new Uint8Array(await response.arrayBuffer());
      if (bytes.byteLength > 18 * 1024 * 1024) return "";
      const task = PDFJS.getDocument({data:bytes, isEvalSupported:false, useSystemFonts:true});
      const pdf = await task.promise;
      const pages = [];
      for (let i=1; i<=Math.min(pdf.numPages,80); i++) {
        const page = await pdf.getPage(i);
        const content = await page.getTextContent();
        pages.push(content.items.map(item => item.str || "").join(" "));
      }
      return clean(pages.join("\n")).slice(0,60000);
    } catch { return ""; }
  }

  async function collectDetail(item) {
    const responseHtml = await requestText(item.url);
    const doc = new DOMParser().parseFromString(responseHtml, "text/html");
    const title = clean(doc.querySelector("h1, h2, .ilanBaslik, .page-title")?.innerText ||
      item.title || doc.title.replace(/\s*[-|–].*$/, ""));
    const text = clean(doc.body?.innerText || doc.body?.textContent || "");
    const pdfCandidates = [...doc.querySelectorAll("a[href], iframe[src], embed[src], object[data]")]
      .map(el => absolute(el.getAttribute("href") || el.getAttribute("src") || el.getAttribute("data")))
      .filter(Boolean);
    const pdfAnchor = [...doc.querySelectorAll("a[href]")].find(a =>
      /pdf|ilan dosyası|ilan metni|doküman|ek\s*\d+/i.test(clean(a.innerText || a.textContent) + " " + (a.title || "")));
    const pdfUrl = pdfCandidates.find(url => /\.pdf(?:[?#]|$)/i.test(url)) ||
      pdfCandidates.find(url => /pdf|dokuman|belge|ek/i.test(url)) ||
      (pdfAnchor ? absolute(pdfAnchor.getAttribute("href")) : null);
    const pdfText = await extractPdfText(pdfUrl);
    const institutionMatch = text.match(/(?:Kurum Adı|İlan Sahibi|Kurum|İdare)\s*[:：-]\s*([^\n]+)/i);
    return {
      title,
      institution: institutionMatch ? clean(institutionMatch[1]) : "",
      source_url: item.url,
      text: text.slice(0,30000),
      pdf_url: pdfUrl || null,
      pdf_text: pdfText.slice(0,20000)
    };
  }

  function postRecords(records, scanId, batchIndex, batchCount, totalRecords, finalize=false, failedDetails=0) {
    return new Promise((resolve,reject) => GM_xmlhttpRequest({
      method:"POST", url:INGEST_URL,
      headers:{"Content-Type":"application/json","Authorization":"Bearer "+INGEST_TOKEN},
      data:JSON.stringify({records, scan_id:scanId, batch_index:batchIndex, batch_count:batchCount, total_records:totalRecords, finalize, browser_failed:failedDetails}),
      timeout:300000,
      onload:r => {
        if (r.status < 200 || r.status >= 300) return reject(new Error("Aktarım HTTP "+r.status+": "+(r.responseText||"").slice(0,240)));
        try { resolve(JSON.parse(r.responseText)); } catch { reject(new Error("API yanıtı JSON değil")); }
      },
      onerror:() => reject(new Error("KamuPusula API bağlantısı kurulamadı")),
      ontimeout:() => reject(new Error("Aktarım zaman aşımına uğradı"))
    }));
  }

  GM_addStyle("#kp-sbb-transfer{position:fixed;right:18px;bottom:18px;z-index:2147483647;background:#12314d;color:white;border:0;border-radius:14px;padding:14px 18px;font:700 14px system-ui;box-shadow:0 8px 28px #0004;cursor:pointer}#kp-sbb-transfer:disabled{opacity:.7;cursor:wait}");
  function mount() {
    if (document.getElementById("kp-sbb-transfer")) return;
    const button=document.createElement("button");
    button.id="kp-sbb-transfer"; button.textContent="KamuPusula'ya SBB ilanlarını aktar";
    button.addEventListener("click",async()=>{
      if (!INGEST_TOKEN || INGEST_TOKEN==="PASTE_TOKEN_HERE") {
        alert("Aktarım anahtarı betiğe eklenmemiş. KamuPusula yönetim panelinden SBB aktarım betiğini indir.");
        return;
      }
      button.disabled=true;
      try {
        button.textContent="SBB ilan sayfaları taranıyor…";
        const {items,pages}=await collectPages();
        if (!items.length) throw new Error("Bu sayfada ilanDetay.aspx bağlantısı bulunamadı. SBB ilan listesini açıp tekrar deneyin.");
        const batchSize=12;
        const batchCount=Math.ceil(items.length/batchSize);
        const scanId=(crypto.randomUUID ? crypto.randomUUID() : String(Date.now())+"-"+Math.random().toString(36).slice(2));
        let failed=0, collected=0, result=null;
        for (let start=0; start<items.length; start+=batchSize) {
          const batch=[];
          const end=Math.min(start+batchSize,items.length);
          for (let i=start;i<end;i++) {
            button.textContent="İlan ayrıntıları: "+(i+1)+"/"+items.length;
            try { batch.push(await collectDetail(items[i])); } catch { failed++; }
            if (i%4===3) await sleep(120);
          }
          if (batch.length) {
            button.textContent="KamuPusula'ya aktarılıyor: "+Math.min(end,items.length)+"/"+items.length;
            result=await postRecords(batch,scanId,Math.floor(start/batchSize),batchCount,items.length,end===items.length,failed);
            collected+=batch.length;
          } else if (end===items.length && result) {
            result=await postRecords([],scanId,Math.floor(start/batchSize),batchCount,items.length,true,failed);
          }
        }
        if (!collected || !result) throw new Error("Hiçbir ilan ayrıntısı okunamadı.");
        const inserted=Number(result.inserted_pending||0);
        const duplicates=Number(result.duplicates_skipped||0);
        GM_setValue("sbbLastScan",Date.now());
        alert("SBB taraması tamamlandı.\nListe sayfası: "+pages+"\nBulunan ayrıntı: "+items.length+
          "\nAktarılan: "+Number(result.normalized||0)+"\nYeni inceleme adayı: "+inserted+
          "\nMükerrer: "+duplicates+"\nOkunamayan ayrıntı: "+failed+
          "\n\nKayıtlar yönetici onayına gönderildi; otomatik yayımlanmadı.");
        button.textContent="SBB taraması tamamlandı – yeniden tara";
      } catch(error) {
        alert("SBB aktarımı tamamlanamadı:\n"+(error.message||error));
        button.textContent="Tekrar dene – SBB ilanlarını aktar";
      } finally { button.disabled=false; }
    });
    document.body.appendChild(button);
    const last = Number(GM_getValue("sbbLastScan", 0));
    if (detailLinks(document).length && Date.now() - last > 6 * 60 * 60 * 1000) {
      setTimeout(() => {
        if (document.body.contains(button) && !button.disabled) button.click();
      }, 3500);
    }
  }
  if(document.readyState==="loading") document.addEventListener("DOMContentLoaded",mount,{once:true});
  else mount();
})();
