"""Server-side rendered-page collector for the public Kariyer Kapısı listing site.

This module navigates the public website with a headless browser. It does not call
Kariyer Kapısı's JSON/API endpoints, use credentials, or access authenticated areas.
"""
from __future__ import annotations

import re
import time
import subprocess
import sys
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse, parse_qs
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from . import kariyer_kapisi as normalize


SITE_URL = "https://kariyerkapisi.gov.tr"
LIST_URL = SITE_URL + "/isealim"
MAX_LISTINGS = 1200
MAX_DETAILS = 1200
_LAST_ERROR = None


def _date_from_text(text: str, after: str | None = None):
    source = text or ""
    if after:
        match = re.search(after + r"[^\d]{0,30}(\d{1,2}[./-]\d{1,2}[./-]20\d{2})", source, re.I)
        if match:
            source = match.group(1)
    match = re.search(r"\b(\d{1,2})[./-](\d{1,2})[./-](20\d{2})\b", source)
    if not match:
        return None
    day, month, year = map(int, match.groups())
    try:
        return datetime(year, month, day).date().isoformat()
    except ValueError:
        return None


def _guid_from_href(href: str):
    parsed = urlparse(href)
    query = parse_qs(parsed.query)
    for key in ("i", "ilanGuid", "guid", "id"):
        values = query.get(key) or []
        if values and re.fullmatch(r"[0-9a-fA-F-]{16,64}", values[0]):
            return values[0]
    match = re.search(r"([0-9a-fA-F]{8}-[0-9a-fA-F-]{27,})", href or "")
    return match.group(1) if match else None


def _launch_chromium(playwright):
    try:
        return playwright.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
                  "--disable-extensions", "--disable-background-networking",
                  "--disable-features=Translate,BackForwardCache"],
        )
    except Exception as first_error:
        # Render's filesystem is ephemeral; install the browser once per live instance.
        install = subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"],
            capture_output=True, text=True, timeout=240,
        )
        if install.returncode != 0:
            raise RuntimeError(
                "Chromium kurulamadı: " + (install.stderr or install.stdout)[-900:]
            ) from first_error
        try:
            return playwright.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
                      "--disable-extensions", "--disable-background-networking"],
            )
        except Exception as browser_error:
            # Some base images need the shared OS libraries Playwright normally provisions.
            deps = subprocess.run(
                [sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"],
                capture_output=True, text=True, timeout=240,
            )
            if deps.returncode != 0:
                raise RuntimeError(
                    "Chromium sistem bağımlılıkları kurulamadı: " +
                    (deps.stderr or deps.stdout)[-900:]
                ) from browser_error
            return playwright.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
                      "--disable-extensions", "--disable-background-networking"],
            )


def _read_list_rows(page):
    return page.evaluate("""() => {
      const nodes = Array.from(document.querySelectorAll(
        'a[href],button,[role=button],[onclick],[data-href],[data-url]'
      ));
      const found = [], seen = new Set();
      for (const el of nodes) {
        const rawHref = el.getAttribute('href') || el.getAttribute('data-href') ||
          el.getAttribute('data-url') || '';
        const onclick = el.getAttribute('onclick') || '';
        const label = (el.innerText || el.textContent || '').trim();
        const combined = rawHref + ' ' + onclick + ' ' +
          (el.getAttribute('data-guid') || '') + ' ' + (el.getAttribute('data-id') || '');
        const guid = combined.match(/[0-9a-f]{8}-[0-9a-f-]{27,}/i)?.[0];
        let href = rawHref ? new URL(rawHref, location.href).href : '';
        if (!href && guid && /ilan|detail/i.test(combined + ' ' + label))
          href = new URL('/Ilanlar/UyeIlanDetay?i=' + guid, location.origin).href;
        const isDetail = /IlanDetay|ilan-detay|ilan\/detay|UyeIlan/i.test(href) ||
          /İlana Git|Detay/i.test(label) || (!!guid && /ilan/i.test(combined + ' ' + label));
        if (!isDetail || (!href && !guid)) continue;
        if (!href && guid) href = new URL('/Ilanlar/UyeIlanDetay?i=' + guid, location.origin).href;
        if (seen.has(href)) continue;
        seen.add(href);
        const row = el.closest('tr') || el.closest('[role=row]') ||
          el.closest('[class*=card]') || el.closest('[class*=ilan]') ||
          el.parentElement?.parentElement || el.parentElement;
        const rowText = (row?.innerText || row?.textContent || label).trim();
        const cells = row ? Array.from(row.querySelectorAll('td')).map(x =>
          (x.innerText || x.textContent || '').trim()).filter(Boolean) : [];
        found.push({href, linkText:label, rowText:rowText.slice(0,5000), cells});
      }
      if (!found.length) {
        for (const el of document.querySelectorAll('tr,[role=row],[data-guid],[data-id],[class*=row]')) {
          const raw = (el.innerText || el.textContent || '').trim();
          const attrs = Array.from(el.attributes || []).map(x => x.value).join(' ');
          const guid = (attrs + ' ' + raw).match(/[0-9a-f]{8}-[0-9a-f-]{27,}/i)?.[0];
          if (!guid || !raw) continue;
          const href = new URL('/Ilanlar/UyeIlanDetay?i=' + guid, location.origin).href;
          if (!seen.has(href)) {
            seen.add(href);
            const cells = Array.from(el.querySelectorAll('td')).map(x =>
              (x.innerText || x.textContent || '').trim()).filter(Boolean);
            found.push({href, linkText:'İlana Git', rowText:raw.slice(0,5000), cells});
          }
        }
      }
      return found;
    }""")

def _collect_all_list_rows(page):
    collected = {}
    for _ in range(80):
        current = _read_list_rows(page)
        before = _guid_from_href(current[0].get("href") or "") if current else None
        for row in current:
            guid = _guid_from_href(row.get("href") or "")
            if guid:
                collected.setdefault(guid, row)
        next_state = page.evaluate("""() => {
          const nodes = Array.from(document.querySelectorAll('a,button,[role=button]'));
          const el = nodes.find(x => {
            const label = [x.innerText, x.textContent, x.getAttribute('aria-label'),
              x.getAttribute('title'), x.className].filter(Boolean).join(' ').trim();
            return /sonraki|next|›|»|→/i.test(label);
          });
          if (!el) return null;
          const disabled = el.disabled || el.getAttribute('aria-disabled') === 'true' ||
            el.classList.contains('disabled') || !!el.closest('.disabled');
          return {disabled};
        }""")
        if not next_state or next_state.get("disabled"):
            break
        page.evaluate("""() => {
          const nodes = Array.from(document.querySelectorAll('a,button,[role=button]'));
          const el = nodes.find(x => {
            const label = [x.innerText, x.textContent, x.getAttribute('aria-label'),
              x.getAttribute('title'), x.className].filter(Boolean).join(' ').trim();
            return /sonraki|next|›|»|→/i.test(label);
          });
          if (el) el.click();
        }""")
        page.wait_for_timeout(900)
        after_rows = _read_list_rows(page)
        after = _guid_from_href(after_rows[0].get("href") or "") if after_rows else None
        if not after or after == before:
            break
    return list(collected.values())


def fetch_kariyer_kapisi_html_announcements(progress_callback=None):
    """Read the public list and public detail pages through Chromium-rendered HTML."""
    started = time.monotonic()
    errors = []
    candidates = []

    def report(stage, percent, completed=0, total=0, found_count=None):
        if progress_callback:
            payload = {"stage": stage, "progress": int(percent),
                       "completed": int(completed), "total": int(total)}
            if found_count is not None:
                payload["found"] = int(found_count)
            try:
                progress_callback(payload)
            except Exception:
                pass

    report("browser_start", 2)
    try:
        with sync_playwright() as p:
            browser = _launch_chromium(p)
            context = browser.new_context(
                locale="tr-TR", timezone_id="Europe/Istanbul",
                user_agent=("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                            "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"),
            )
            context.route("**/*", lambda route: route.abort()
                          if route.request.resource_type in {"image", "media", "font"}
                          else route.continue_())
            page = context.new_page()
            page.set_default_timeout(20000)
            response = page.goto(LIST_URL, wait_until="domcontentloaded", timeout=60000)
            if response and response.status >= 400:
                raise RuntimeError(f"Kariyer Kapısı ilan sayfası HTTP {response.status}")
            # The public table is populated after the visible search action.
            page.wait_for_timeout(2500)
            rows = _read_list_rows(page)
            if not rows:
                search_control = page.locator(
                    "button:has-text('Ara'), input[type=submit][value*='Ara'], "
                    "a:has-text('Ara'), [role=button]:has-text('Ara')"
                ).first
                try:
                    if search_control.count() and search_control.is_visible():
                        search_control.click(timeout=5000)
                        page.wait_for_timeout(8000)
                except Exception as search_exc:
                    print(f"[Kariyer Kapısı HTML] Arama düğmesi tetiklenemedi: {type(search_exc).__name__}: {str(search_exc)[:180]}")
            else:
                page.wait_for_timeout(1500)
            rows = _collect_all_list_rows(page)
            if not rows:
                body = page.locator("body").inner_text(timeout=5000)[:1000]
                raise RuntimeError(
                    "Kariyer Kapısı sayfası açıldı ancak ilan bağlantıları HTML içinde bulunamadı. "
                    "Sayfa metni: " + re.sub(r"\s+", " ", body)[:500]
                )
            rows = rows[:MAX_LISTINGS]
            report("listing", 15, len(rows), len(rows), len(rows))
            detail_page = context.new_page()
            for index, row in enumerate(rows):
                href = urljoin(LIST_URL, row.get("href") or "")
                guid = _guid_from_href(href)
                if not guid:
                    errors.append(f"{index + 1}. ilanın herkese açık detay bağlantısında GUID bulunamadı")
                    continue
                row_text = re.sub(r"\s+", " ", row.get("rowText") or "").strip()
                title = (row.get("linkText") or "").strip()
                if title.casefold() in {"detay", "ilana git"} or len(title) < 5:
                    parts = [x.strip() for x in re.split(r"\s{2,}|\n", row.get("rowText") or "") if x.strip()]
                    title = next((x for x in parts if len(x) > 8), "Kamu personel alım ilanı")
                cells = row.get("cells") or []
                institution = (cells[0] if len(cells) >= 2 else row_text[:180]) or "Kariyer Kapısı ilanı"
                if len(cells) >= 2:
                    title = cells[1] or title
                listing = {
                    "guid": guid,
                    "ilanBaslik": title[:240],
                    "kurumAdi": institution[:240],
                    "basTarih": _date_from_text(row_text, r"(?:başvuru\s*başlangıç|başlangıç\s*tarihi)"),
                    "bitTarih": _date_from_text(row_text, r"(?:bitiş\s*tarihi|son\s*başvuru|başvuru\s*bitiş)"),
                    "yayinTarihi": None,
                    "ilanTuru": "Kariyer Kapısı",
                }
                detail_url = urljoin(SITE_URL, "/IlanDetay?i=" + guid)
                try:
                    detail_response = detail_page.goto(detail_url, wait_until="domcontentloaded", timeout=45000)
                    if detail_response and detail_response.status >= 400:
                        raise RuntimeError(f"Detay sayfası HTTP {detail_response.status}")
                    detail_page.wait_for_timeout(1200)
                    detail_text = detail_page.locator("body").inner_text(timeout=10000)
                    detail_links = detail_page.locator("a[href]").evaluate_all(
                        "(els) => els.map(a => a.href).filter(h => h.startsWith('https://')).join('\\n')"
                    )
                    detail_text = re.sub(r"\n{3,}", "\n\n",
                                         (detail_text + "\n\n" + detail_links)).strip()[:40000]
                    if len(detail_text) < 80:
                        raise RuntimeError("İlan detay sayfasının metni okunamadı")
                    detail = {"ilanMetni": detail_text}
                    candidate = normalize._detail_to_candidate(listing, detail, [])
                    # Keep exact public detail URL and prefer readable row metadata.
                    candidate["source_url"] = detail_url
                    candidate["official_url"] = detail_url
                    if not candidate.get("deadline"):
                        candidate["deadline"] = _date_from_text(detail_text, r"(?:son\s*başvuru|başvuru\s*bitiş|bitiş\s*tarihi)")
                    if not candidate.get("application_start_date"):
                        candidate["application_start_date"] = _date_from_text(detail_text, r"(?:başvuru\s*başlangıç|başlangıç\s*tarihi)")
                    candidates.append(candidate)
                except Exception as exc:
                    errors.append(f"{guid}: {type(exc).__name__}: {str(exc)[:160]}")
                report("details", 20 + int(65 * (index + 1) / max(1, len(rows))),
                       index + 1, len(rows), len(rows))
            detail_page.close()
            context.close()
            browser.close()

        if not candidates:
            raise RuntimeError("Sayfada ilan bağlantıları bulundu ancak ilan detayları okunamadı. " +
                               " | ".join(errors[:5]))
        complete = len(candidates) == len(rows) and not errors
        normalize.mark_browser_scan_status(len(rows), len(candidates),
            None if complete else " | ".join(errors[:20]))
        report("ready", 100, len(candidates), len(candidates), len(candidates))
        print(f"[Kariyer Kapısı HTML] {len(rows)} ilan bağlantısı, {len(candidates)} detay; "
              f"{time.monotonic() - started:.1f} sn")
        return candidates
    except Exception as exc:
        normalize.mark_browser_scan_status(0, len(candidates), f"{type(exc).__name__}: {str(exc)[:700]}")
        raise
