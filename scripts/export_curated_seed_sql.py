from __future__ import annotations

import json
from pathlib import Path

# Import the exact curated records used by the application. This module does not
# open a database connection during import.
from backend.app.curated_seed import LISTINGS, SEED_KEY

payload = json.dumps(LISTINGS, ensure_ascii=False, separators=(",", ":"))
if "$kp_seed$" in payload or "$kp_import$" in payload:
    raise SystemExit("SQL dollar-quote delimiter collision")

seed_key = SEED_KEY.replace("'", "''")
sql = f"""-- KamuPusula curated listings import
-- Generated from backend/app/curated_seed.py.
-- Idempotent: inserts missing records only; never deletes or overwrites listings.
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
        SELECT value
        FROM jsonb_array_elements($kp_seed$${payload}$kp_seed$::jsonb) AS x(value)
    LOOP
        source_value := COALESCE(
            NULLIF(rec->>'source_url', ''),
            NULLIF(rec#>>'{{source_details,kadro_atlasi_url}}', ''),
            'https://kadroatlasi.com.tr/ilan?durum=acik'
        );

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
            ORDER BY id
            LIMIT 1;
        ELSE
            SELECT id INTO existing_id
            FROM listings
            WHERE source_url = source_value
               OR (institution = rec->>'institution' AND title = rec->>'title')
            ORDER BY id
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
                COALESCE(rec->>'title', 'Başlıksız ilan'),
                COALESCE(rec->>'institution', 'Kamu kurumu'),
                COALESCE(rec->>'description', ''),
                source_value,
                now_value,
                rec->>'deadline',
                'approved',
                COALESCE(rec->>'source_name', 'KamuPusula editoryal araştırması'),
                COALESCE(rec->'eligibility_rules', '{{}}'::jsonb),
                rec->>'city',
                rec->>'institution_type',
                rec->>'recruitment_type',
                CASE
                    WHEN COALESCE(rec->>'vacancy_count', '') ~ '^[0-9]+$'
                    THEN (rec->>'vacancy_count')::integer
                    ELSE NULL
                END,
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
                COALESCE(rec->'source_details', '{{}}'::jsonb),
                COALESCE(rec->'editorial_article', '{{}}'::jsonb)::text,
                COALESCE(rec->>'editorial_article_status', 'ready'),
                NULL
            )
            RETURNING id INTO existing_id;
            inserted_count := inserted_count + 1;
        ELSE
            skipped_count := skipped_count + 1;
        END IF;

        INSERT INTO listing_sources (listing_id, source_url, source_name, last_checked_at)
        VALUES (
            existing_id,
            source_value,
            COALESCE(rec->>'source_name', 'Kadro Atlası / Resmî ilan'),
            now_value
        )
        ON CONFLICT (source_url) DO NOTHING;
    END LOOP;

    IF NOT EXISTS (
        SELECT 1 FROM admin_content WHERE seed_key = '{seed_key}'
    ) THEN
        INSERT INTO admin_content (content_type, title, body, active, seed_key)
        VALUES (
            'onboarding',
            'İçerik tohumu tamamlandı',
            'KamuPusula doğrulanmış ilan aktarımı.',
            FALSE,
            '{seed_key}'
        );
    END IF;

    RAISE NOTICE 'KamuPusula aktarımı tamamlandı. Eklenen: %, zaten mevcut: %',
        inserted_count, skipped_count;
END
$kp_import$;

COMMIT;
"""

out = Path("curated_listings.sql")
out.write_text(sql, encoding="utf-8")
if out.stat().st_size < 1000:
    raise SystemExit("Üretilen SQL dosyası beklenenden küçük.")
print(f"SQL export ready: {len(LISTINGS)} source records, {out.stat().st_size} bytes, seed={SEED_KEY}")
