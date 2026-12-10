from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.curated_seed import LISTINGS

payload = json.dumps(LISTINGS, ensure_ascii=False, separators=(",", ":"))
if "$kp_seed$" in payload:
    raise SystemExit("SQL dollar-quote delimiter collision")

sql = r"""-- KamuPusula curated listings import
-- Generated from backend/app/curated_seed.py. Safe to run more than once.
-- Inserts missing institution+title records; never deletes or overwrites existing listings.
BEGIN;

DO $kp_import$
DECLARE
    rec jsonb;
    existing_id bigint;
    inserted_count integer := 0;
    skipped_count integer := 0;
    source_value text;
    generic_source boolean;
    now_value text := to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"');
BEGIN
    FOR rec IN
        SELECT value FROM jsonb_array_elements($kp_seed$""" + payload + r"""$kp_seed$::jsonb) AS x(value)
    LOOP
        source_value := COALESCE(rec->>'source_url', '');
        generic_source := rtrim(source_value, '/') IN (
            'https://www.resmigazete.gov.tr',
            'https://kariyerkapisi.gov.tr/isealim',
            'https://esube.iskur.gov.tr',
            'https://kariyer.ibb.istanbul'
        );

        existing_id := NULL;
        IF generic_source THEN
            SELECT id INTO existing_id
            FROM listings
            WHERE institution = rec->>'institution'
              AND title = rec->>'title'
            LIMIT 1;
        ELSE
            SELECT id INTO existing_id
            FROM listings
            WHERE source_url = source_value
               OR (institution = rec->>'institution' AND title = rec->>'title')
            LIMIT 1;
        END IF;

        IF existing_id IS NULL THEN
            INSERT INTO listings (
                title, institution, description, source_url, last_checked_at, deadline,
                status, source_name, eligibility_rules, city, institution_type,
                recruitment_type, vacancy_count, application_method, pdf_url,
                announcement_start_date, application_start_date, application_end_date,
                positions, ai_readable_content, seo_title, seo_description, seo_keywords,
                source_details, editorial_article, editorial_article_status,
                editorial_article_word_count
            ) VALUES (
                rec->>'title',
                rec->>'institution',
                COALESCE(rec->>'description', ''),
                source_value,
                now_value,
                rec->>'deadline',
                'approved',
                'KamuPusula editoryal araştırması',
                COALESCE(rec->'eligibility_rules', '{}'::jsonb),
                rec->>'city',
                rec->>'institution_type',
                rec->>'recruitment_type',
                NULLIF(rec->>'vacancy_count', '')::integer,
                rec->>'application_method',
                rec->>'pdf_url',
                rec->>'announcement_start_date',
                rec->>'application_start_date',
                rec->>'application_end_date',
                COALESCE(rec->'positions', '[]'::jsonb),
                rec->>'ai_readable_content',
                rec->>'seo_title',
                rec->>'seo_description',
                rec->>'seo_keywords',
                COALESCE(rec->'source_details', '{}'::jsonb),
                COALESCE(rec->'editorial_article', '{}'::jsonb)::text,
                COALESCE(rec->>'editorial_article_status', 'ready'),
                NULL
            )
            RETURNING id INTO existing_id;
            inserted_count := inserted_count + 1;
        ELSE
            skipped_count := skipped_count + 1;
        END IF;

        IF existing_id IS NOT NULL AND source_value <> '' THEN
            INSERT INTO listing_sources (listing_id, source_url, source_name, last_checked_at)
            VALUES (
                existing_id,
                source_value,
                COALESCE(rec->>'source_name', 'Kadro Atlası / Resmî ilan'),
                now_value
            )
            ON CONFLICT (source_url) DO NOTHING;
        END IF;
    END LOOP;

    INSERT INTO admin_content (content_type, title, body, active, seed_key)
    VALUES (
        'onboarding',
        'İçerik tohumu tamamlandı',
        '2026-12-10 açık ilan aktarımı.',
        FALSE,
        'curated-listings-2026-12-10-v16'
    )
    ON CONFLICT (seed_key) DO NOTHING;

    RAISE NOTICE 'KamuPusula aktarımı tamamlandı. Eklenen: %, zaten mevcut: %',
        inserted_count, skipped_count;
END
$kp_import$;

COMMIT;
"""
Path("curated_listings.sql").write_text(sql, encoding="utf-8")
print(f"Exported {len(LISTINGS)} source records to curated_listings.sql")

# Workflow trigger verification.
