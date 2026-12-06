"""Persistent retry queue for official-notice AI summaries."""
import asyncio
import time
from urllib.parse import urlparse
from .db import connect
from .ai_parser import ai_enabled, summarize_notice_detailed

def seed_missing_summary_jobs():
    with connect() as db:
        # Recover jobs left in "processing" if the API process was restarted.
        db.execute("""UPDATE ai_summary_jobs SET status='queued',next_attempt_at=0,locked_at=NULL,
            last_error=COALESCE(last_error,'İşçi yeniden başladı; ilan tekrar kuyruğa alındı.'),
            updated_at=CURRENT_TIMESTAMP
            WHERE status='processing' AND (locked_at IS NULL OR locked_at<?)""",(time.time()-1200,))
        cur=db.execute("""INSERT INTO ai_summary_jobs(listing_id,status,attempts,next_attempt_at)
            SELECT id,'queued',0,0 FROM listings WHERE COALESCE(ai_readable_content,'')=''
            ON CONFLICT(listing_id) DO NOTHING""")
        return max(0,cur.rowcount or 0)

def summary_queue_stats():
    with connect() as db:
        missing=db.execute("SELECT COUNT(*) AS n FROM listings WHERE COALESCE(ai_readable_content,'')=''").fetchone()["n"]
        rows=db.execute("SELECT status,COUNT(*) AS n,SUM(CASE WHEN attempts>0 THEN 1 ELSE 0 END) AS retried FROM ai_summary_jobs GROUP BY status").fetchall()
    counts={row["status"]:int(row["n"]) for row in rows}
    return {"missing_summaries":int(missing),"queued":counts.get("queued",0),"processing":counts.get("processing",0),
            "completed":counts.get("completed",0),"retrying":sum(int(row["retried"] or 0) for row in rows),
            "ai_configured":bool(ai_enabled())}

def _claim_job():
    now=time.time()
    from .db import USE_POSTGRES
    with connect() as db:
        if USE_POSTGRES:
            row=db.execute("""UPDATE ai_summary_jobs SET status='processing',locked_at=?,updated_at=CURRENT_TIMESTAMP
                WHERE id=(SELECT id FROM ai_summary_jobs WHERE status='queued' AND next_attempt_at<=?
                ORDER BY next_attempt_at,id LIMIT 1 FOR UPDATE SKIP LOCKED)
                RETURNING id,listing_id,attempts""",(now,now)).fetchone()
        else:
            row=db.execute("""UPDATE ai_summary_jobs SET status='processing',locked_at=?,updated_at=CURRENT_TIMESTAMP
                WHERE id=(SELECT id FROM ai_summary_jobs WHERE status='queued' AND next_attempt_at<=?
                ORDER BY next_attempt_at,id LIMIT 1)
                RETURNING id,listing_id,attempts""",(now,now)).fetchone()
        return dict(row) if row else None

def _official_text_for_listing(listing):
    from .sources.official import _get_pdf,_get_official_notice_text,_find_official_pdf,_detail
    pdf_url=str(listing.get("pdf_url") or "").strip()
    source_url=str(listing.get("source_url") or "").strip()
    links=listing.get("_source_links") or []
    urls=list(dict.fromkeys([source_url,*[str(x.get("source_url") or "") for x in links]]))
    if pdf_url:
        try:
            text=_get_pdf(pdf_url)
            if len(text.strip())>=120:return text,"pdf"
        except Exception:
            pass
    for url in urls:
        parsed=urlparse(url);host=(parsed.hostname or "").lower()
        if parsed.scheme!="https":continue
        if parsed.path.casefold().endswith(".pdf"):
            try:
                text=_get_pdf(url)
                if len(text.strip())>=120:return text,"pdf"
            except Exception:continue
        if host.endswith((".gov.tr",".edu.tr",".bel.tr",".k12.tr")):
            text,_blocks=_get_official_notice_text(url)
            if len(text.strip())>=120:return text,"html"
            pdf=_find_official_pdf(url)
            if pdf:
                try:
                    text=_get_pdf(pdf)
                    if len(text.strip())>=120:return text,"pdf"
                except Exception:pass
    for url in urls:
        parsed=urlparse(url)
        if parsed.scheme=="https" and parsed.hostname in {"memurobotu.com","www.memurobotu.com"} and parsed.path.startswith("/ilan/"):
            try:
                detail=_detail(url);kind=detail.get("summary_source")
                text=str(detail.get("description") or "").strip()
                if kind in {"pdf","official_html"} and len(text)>=120:return text,kind
            except Exception:continue
    source_name=str(listing.get("source_name") or "").casefold()
    stored=str(listing.get("description") or "").strip()
    if any(term in source_name for term in ("resmî","resmi","pdf","kurum duyurusu")) and len(stored)>=120:
        return stored,"pdf" if "pdf" in source_name else "html"
    raise ValueError("Resmî PDF veya kurum ilan sayfasından yeterli metin alınamadı")

def _process_one_job():
    job=_claim_job()
    if not job:return False
    job_id,listing_id=job["id"],job["listing_id"]
    try:
        with connect() as db:
            row=db.execute("SELECT * FROM listings WHERE id=?",(listing_id,)).fetchone()
            if not row:
                db.execute("DELETE FROM ai_summary_jobs WHERE id=?",(job_id,));return True
            listing=dict(row)
            source_rows=db.execute("SELECT source_url,source_name FROM listing_sources WHERE listing_id=? ORDER BY id",(listing_id,)).fetchall()
            listing["_source_links"]=[dict(item) for item in source_rows]
        if not ai_enabled():raise RuntimeError("Gemini/Groq API anahtarı henüz yapılandırılmamış")
        source_text,source_kind=_official_text_for_listing(listing)
        candidate={key:listing.get(key) for key in ("title","institution","announcement_start_date","application_start_date",
            "application_end_date","deadline","vacancy_count","positions","city","recruitment_type","eligibility_rules","application_method")}
        summary,error=summarize_notice_detailed(candidate,source_text,timeout=60)
        if not summary:raise RuntimeError(error or "Yapay zekâ kullanılabilir bir özet üretmedi")
        label="Resmî PDF" if source_kind=="pdf" else "Resmî kurum ilan sayfası"
        with connect() as db:
            db.execute("UPDATE listings SET ai_readable_content=? WHERE id=?",(f"Kaynak: {label}\\n\\n{summary}",listing_id))
            db.execute("UPDATE ai_summary_jobs SET status='completed',locked_at=NULL,last_error=NULL,updated_at=CURRENT_TIMESTAMP WHERE id=?",(job_id,))
    except Exception as exc:
        attempts=int(job.get("attempts") or 0)+1
        delay=min(21600,30*(2**min(attempts-1,10)))
        reason=str(exc).strip()[:500] or type(exc).__name__
        with connect() as db:
            db.execute("""UPDATE ai_summary_jobs SET status='queued',attempts=?,next_attempt_at=?,locked_at=NULL,
                last_error=?,updated_at=CURRENT_TIMESTAMP WHERE id=?""",(attempts,time.time()+delay,reason,job_id))
    return True

async def summary_queue_worker():
    last_seed=0.0
    while True:
        now=time.monotonic()
        if now-last_seed>=60:
            try:await asyncio.to_thread(seed_missing_summary_jobs)
            except Exception:pass
            last_seed=now
        if not ai_enabled():
            await asyncio.sleep(30);continue
        try:processed=await asyncio.to_thread(_process_one_job)
        except Exception:processed=False
        await asyncio.sleep(1 if processed else 10)
