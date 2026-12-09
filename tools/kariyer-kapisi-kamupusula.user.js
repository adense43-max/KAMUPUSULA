// ==UserScript==
// @name         KamuPusula – Kariyer Kapısı Aktarım
// @namespace    https://kamupusula.onrender.com/
// @version      1.0.0
// @description  Kariyer Kapısı'nın herkese açık ilanlarını KamuPusula yönetici inceleme kuyruğuna aktarır.
// @match        https://kariyerkapisi.gov.tr/isealim*
// @grant        GM_xmlhttpRequest
// @grant        GM_addStyle
// @grant        GM_getValue
// @grant        GM_setValue
// @connect      api.kariyerkapisi.gov.tr
// @connect      kamupusula-api.onrender.com
// ==/UserScript==

(() => {
  "use strict";

  const API = "https://api.kariyerkapisi.gov.tr/api";
  const INGEST_URL = "https://kamupusula-api.onrender.com/ingest/kariyer-kapisi/browser";
  // Keep this key private. Paste the one-time key supplied by KamuPusula here.
  const INGEST_TOKEN = "PASTE_TOKEN_HERE";
  const HEADERS = {
    "Content-Type": "application/json",
    "Origin": "https://kariyerkapisi.gov.tr",
    "Referer": "https://kariyerkapisi.gov.tr/isealim",
    "Accept": "application/json, text/plain, */*"
  };

  function postJson(url, payload, extraHeaders = {}) {
    return new Promise((resolve, reject) => {
      GM_xmlhttpRequest({
        method: "POST",
        url,
        headers: { ...HEADERS, ...extraHeaders },
        data: JSON.stringify(payload),
        timeout: 30000,
        anonymous: true,
        onload: response => {
          if (response.status === 204) return resolve(null);
          if (response.status < 200 || response.status >= 300) {
            return reject(new Error("HTTP " + response.status + " – " + (response.responseText || "").slice(0, 180)));
          }
          try {
            resolve(JSON.parse(response.responseText || "null"));
          } catch {
            reject(new Error("Servis geçerli JSON döndürmedi."));
          }
        },
        onerror: () => reject(new Error("Ağ bağlantısı kurulamadı.")),
        ontimeout: () => reject(new Error("İstek zaman aşımına uğradı."))
      });
    });
  }

  function isActive(listing) {
    if (!listing?.bitTarih) return true;
    const end = new Date(listing.bitTarih);
    if (Number.isNaN(end.getTime())) return true;
    end.setHours(23, 59, 59, 999);
    return end >= new Date();
  }

  async function collectOne(listing) {
    const guid = String(listing?.guid || "");
    if (!guid) throw new Error("İlan GUID değeri bulunamadı.");
    let detail = {};
    let positions = [];
    try {
      detail = await postJson(API + "/ilan/GetIlanPreviewPublic", { ilanGuid: guid }) || {};
    } catch (error) {
      detail = { _readError: String(error).slice(0, 160) };
    }
    try {
      positions = await postJson(API + "/altilan/GetAltIlanInfoByIlanIdPublic", { ilanGuid: guid }) || [];
      if (!Array.isArray(positions)) positions = [];
    } catch (error) {
      detail._positionsReadError = String(error).slice(0, 160);
      positions = [];
    }
    return { listing, detail, positions };
  }

  async function collectAll(listings, onProgress) {
    const results = new Array(listings.length);
    let cursor = 0;
    let completed = 0;
    const worker = async () => {
      while (true) {
        const index = cursor++;
        if (index >= listings.length) return;
        try {
          results[index] = await collectOne(listings[index]);
        } catch (error) {
          results[index] = { listing: listings[index], detail: {}, positions: [], _error: String(error) };
        }
        completed++;
        onProgress(completed, listings.length);
      }
    };
    await Promise.all(Array.from({ length: 4 }, worker));
    return results.filter(Boolean);
  }

  async function upload(records, onProgress) {
    onProgress(0, 1);
    const response = await postJson(INGEST_URL, { records }, {
      "Authorization": "Bearer " + INGEST_TOKEN
    });
    onProgress(1, 1);
    return [response || {}];
  }

  GM_addStyle("#kp-kamupusula-bridge{position:fixed;right:18px;bottom:18px;z-index:2147483647;border:0;border-radius:14px;padding:14px 18px;background:#102b46;color:#fff;font:700 14px/1.3 system-ui,sans-serif;box-shadow:0 8px 28px rgba(0,0,0,.25);cursor:pointer;max-width:310px;text-align:left}#kp-kamupusula-bridge:disabled{opacity:.75;cursor:wait}");

  function addButton() {
    if (document.getElementById("kp-kamupusula-bridge")) return;
    const button = document.createElement("button");
    button.id = "kp-kamupusula-bridge";
    button.type = "button";
    button.textContent = "KamuPusula'ya ilanları aktar";
    button.addEventListener("click", async () => {
      if (!INGEST_TOKEN || INGEST_TOKEN === "PASTE_TOKEN_HERE") {
        alert("Önce userscript içindeki INGEST_TOKEN alanına KamuPusula aktarım anahtarını yapıştır.");
        return;
      }
      button.disabled = true;
      try {
        button.textContent = "Kariyer Kapısı ilan listesi alınıyor…";
        const response = await postJson(API + "/ilan/GetIseAlimPage", {
          krM_ID: 0, searchText: "", il: "0", ilanTuru: "0"
        });
        if (!response || !Array.isArray(response.searchIlan)) {
          throw new Error("Kariyer Kapısı ilan listesi beklenen biçimde dönmedi.");
        }
        const active = response.searchIlan.filter(isActive);
        if (!active.length) throw new Error("Doğrulanmış aktif ilan bulunamadı.");
        button.textContent = "İlan ayrıntıları okunuyor: 0/" + active.length;
        const records = await collectAll(active, (done, total) => {
          button.textContent = "İlan ayrıntıları okunuyor: " + done + "/" + total;
        });
        button.textContent = "KamuPusula'ya gönderiliyor…";
        const uploaded = await upload(records, (done, total) => {
          button.textContent = "Aktarım: " + done + "/" + total + " paket";
        });
        const normalized = uploaded.reduce((n, x) => n + Number(x.normalized || 0), 0);
        const inserted = uploaded.reduce((n, x) => n + Number(x.inserted_pending || 0), 0);
        const duplicates = uploaded.reduce((n, x) => n + Number(x.duplicates_skipped || 0), 0);
        GM_setValue("lastSuccessfulScan", Date.now());
        alert(
          "KamuPusula aktarımı tamamlandı.\n" +
          "Aktif ilan: " + active.length + "\n" +
          "İşlenen kayıt: " + normalized + "\n" +
          "Yeni kayıt: " + inserted + "\n" +
          "Mükerrer: " + duplicates + "\n\n" +
          "İlanlar otomatik yayımlanmaz; yönetici inceleme kuyruğuna alınır."
        );
        button.textContent = "Aktarım tamamlandı – yeniden tara";
      } catch (error) {
        alert("Aktarım tamamlanamadı:\n" + (error?.message || error));
        button.textContent = "Tekrar dene – KamuPusula'ya aktar";
      } finally {
        button.disabled = false;
      }
    });
    document.body.appendChild(button);
    const last = Number(GM_getValue("lastSuccessfulScan", 0));
    if (Date.now() - last > 6 * 60 * 60 * 1000) {
      setTimeout(() => {
        if (document.body.contains(button) && !button.disabled) button.click();
      }, 5000);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", addButton, { once: true });
  } else {
    addButton();
  }
})();
