/**
 * KamuPusula - Kariyer Kapısı otomatik ilan aktarımı
 *
 * Kurulum:
 * 1) Apps Script projesine bu dosyanın tamamını yapıştırın.
 * 2) Proje Ayarları > Komut dosyası özellikleri bölümüne:
 *    KAMUPUSULA_INGEST_TOKEN = Render'daki KARIYER_INGEST_TOKEN değeri
 *    ekleyin.
 * 3) setupKamuPusulaTrigger() fonksiyonunu bir kez çalıştırıp izin verin.
 *
 * Tetikleyici altı saatte bir çalışır. İlanlar otomatik yayınlanmaz;
 * mevcut KamuPusula yönetici inceleme kuyruğuna aktarılır.
 */
const KP_CONFIG = {
  sourceApi: 'https://api.kariyerkapisi.gov.tr/api',
  ingestUrl: 'https://kamupusula-api.onrender.com/ingest/kariyer-kapisi/browser',
  sourceOrigin: 'https://kariyerkapisi.gov.tr',
  maxRecords: 1200,
  batchSize: 15,
  maxRuntimeMs: 4.5 * 60 * 1000
};

function setupKamuPusulaTrigger() {
  const token = PropertiesService.getScriptProperties().getProperty('KAMUPUSULA_INGEST_TOKEN');
  if (!token) {
    throw new Error('KAMUPUSULA_INGEST_TOKEN komut dosyası özelliği tanımlı değil.');
  }
  // Aynı fonksiyon için yinelenen tetikleyicileri temizle.
  ScriptApp.getProjectTriggers().forEach(function (trigger) {
    if (trigger.getHandlerFunction() === 'runKamuPusulaScan') {
      ScriptApp.deleteTrigger(trigger);
    }
  });
  ScriptApp.newTrigger('runKamuPusulaScan').timeBased().everyHours(6).create();
  Logger.log('KamuPusula otomatik taraması kuruldu: 6 saatte bir.');
}

function runKamuPusulaScan() {
  const started = Date.now();
  const token = PropertiesService.getScriptProperties().getProperty('KAMUPUSULA_INGEST_TOKEN');
  if (!token) throw new Error('KAMUPUSULA_INGEST_TOKEN komut dosyası özelliği tanımlı değil.');

  const listingResponse = postSource_('/ilan/GetIseAlimPage', {
    krM_ID: 0, searchText: '', il: '0', ilanTuru: '0'
  });
  const page = unwrap_(listingResponse);
  if (!page || !Array.isArray(page.searchIlan)) {
    throw new Error('Kariyer Kapısı beklenmeyen ilan listesi yanıtı döndürdü.');
  }
  const rows = page.searchIlan;
  const reported = page.totalCount || page.totalRecords || page.total || rows.length;
  if (!rows.length) throw new Error('Kaynak boş liste döndürdü; boş tarama aktarılmadı.');
  if (rows.length > KP_CONFIG.maxRecords) throw new Error('Beklenmeyen ilan sayısı: ' + rows.length);
  Logger.log('Kaynak ilan: ' + rows.length + ' (bildirilen toplam: ' + reported + ')');

  const records = [];
  const errors = [];
  for (let offset = 0; offset < rows.length; offset += KP_CONFIG.batchSize) {
    if (Date.now() - started > KP_CONFIG.maxRuntimeMs) {
      throw new Error('Google Apps Script çalışma süresi sınırına yaklaşınca işlem durduruldu; kısmi veri aktarılmadı.');
    }
    const chunk = rows.slice(offset, offset + KP_CONFIG.batchSize);
    const requests = chunk.map(function (row) {
      const guid = String(row.guid || '').trim();
      if (!guid) throw new Error('guid alanı olmayan ilan bulundu.');
      return [
        makeSourceRequest_('/ilan/GetIlanPreviewPublic', { ilanGuid: guid }),
        makeSourceRequest_('/altilan/GetAltIlanInfoByIlanIdPublic', { ilanGuid: guid })
      ];
    });
    const flat = [];
    requests.forEach(function (pair) { flat.push(pair[0], pair[1]); });
    const responses = UrlFetchApp.fetchAll(flat);
    for (let j = 0; j < chunk.length; j++) {
      const detailResponse = parseResponse_(responses[j * 2], 'ilan ayrıntısı');
      const positionsResponse = parseResponse_(responses[j * 2 + 1], 'pozisyon bilgisi');
      const detail = unwrap_(detailResponse);
      if (!detail || typeof detail !== 'object' || Array.isArray(detail)) {
        errors.push('Ayrıntı biçimi geçersiz: ' + chunk[j].guid);
        continue;
      }
      records.push({
        listing: chunk[j],
        detail: detail,
        positions: asList_(positionsResponse)
      });
    }
  }
  if (errors.length || records.length !== rows.length) {
    throw new Error('Eksik ayrıntı nedeniyle aktarım iptal edildi. Başarılı: ' +
      records.length + '/' + rows.length + '. Hata: ' + errors.slice(0, 5).join(' | '));
  }

  const response = UrlFetchApp.fetch(KP_CONFIG.ingestUrl, {
    method: 'post',
    contentType: 'application/json',
    headers: { Authorization: 'Bearer ' + token },
    payload: JSON.stringify({ records: records }),
    muteHttpExceptions: true
  });
  const code = response.getResponseCode();
  const body = response.getContentText();
  if (code < 200 || code >= 300) {
    throw new Error('KamuPusula API aktarımı başarısız (' + code + '): ' + body.slice(0, 1200));
  }
  Logger.log('KamuPusula aktarımı başarılı: ' + body);
}

function makeSourceRequest_(path, payload) {
  return {
    url: KP_CONFIG.sourceApi + path,
    method: 'post',
    contentType: 'application/json',
    headers: {
      Origin: KP_CONFIG.sourceOrigin,
      Referer: KP_CONFIG.sourceOrigin + '/isealim',
      Accept: 'application/json, text/plain, */*'
    },
    payload: JSON.stringify(payload),
    muteHttpExceptions: true
  };
}

function postSource_(path, payload) {
  let lastError = '';
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const request = makeSourceRequest_(path, payload);
      delete request.url;
      const response = UrlFetchApp.fetch(KP_CONFIG.sourceApi + path, request);
      return parseResponse_(response, path);
    } catch (err) {
      lastError = String(err);
      Utilities.sleep(1000 * Math.pow(2, attempt));
    }
  }
  throw new Error(path + ' isteği başarısız: ' + lastError);
}

function parseResponse_(response, label) {
  const code = response.getResponseCode();
  const body = response.getContentText();
  if (code < 200 || code >= 300) {
    throw new Error(label + ' HTTP ' + code + ': ' + body.slice(0, 500));
  }
  try {
    return JSON.parse(body.replace(/^\uFEFF/, ''));
  } catch (err) {
    throw new Error(label + ' JSON olarak çözümlenemedi: ' + String(err));
  }
}

function unwrap_(value) {
  if (value && typeof value === 'object' && !Array.isArray(value)) {
    const keys = ['data', 'result', 'response'];
    for (let i = 0; i < keys.length; i++) {
      const nested = value[keys[i]];
      if (nested && typeof nested === 'object') return nested;
    }
  }
  return value;
}

function asList_(value) {
  value = unwrap_(value);
  if (Array.isArray(value)) return value;
  if (value && typeof value === 'object') {
    const keys = ['searchIlan', 'items', 'data', 'list', 'result'];
    for (let i = 0; i < keys.length; i++) {
      if (Array.isArray(value[keys[i]])) return value[keys[i]];
    }
  }
  return [];
}
