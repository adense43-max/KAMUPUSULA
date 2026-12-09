import os
from fastapi.testclient import TestClient

os.environ["KAMUPUSULA_DB"] = "/tmp/kamupusula-test.db"
os.environ["KAMUPUSULA_ADMIN_TOKEN"] = "test-secret"
os.environ["KAMUPUSULA_ADMIN_PASSWORD"] = "admin-test-password"
os.environ["KAMUPUSULA_ENABLE_UNAUTHENTICATED_USER_ROUTES"] = "true"

from app.main import app
from app.db import init_db, connect


def setup_function():
    init_db()
    with connect() as db:
        db.executescript("DELETE FROM reminders; DELETE FROM applications; DELETE FROM saved_searches; DELETE FROM user_profiles; DELETE FROM favorites; DELETE FROM admin_catalog; DELETE FROM admin_content; DELETE FROM listings;")


def approved_listing(client, eligibility_rules=None):
    payload = {
        "title": "Uzman Yardımcısı Alımı",
        "institution": "Örnek Bakanlık",
        "description": "KPSS şartı",
        "source_url": "https://example.gov.tr/ilan",
        "last_checked_at": "2026-12-03T10:00:00+03:00",
        "eligibility_rules": eligibility_rules or {},
    }
    response = client.post("/admin/listings", json=payload, headers={"X-Admin-Token": "test-secret"})
    assert response.status_code == 201
    listing_id = response.json()["id"]
    assert response.json()["eligibility_rules"] == (eligibility_rules or {})
    response = client.post(
        f"/admin/listings/{listing_id}/decision?decision=approved",
        headers={"X-Admin-Token": "test-secret"},
    )
    assert response.status_code == 200
    return listing_id


def test_health_and_approval_gate():
    with TestClient(app) as client:
        health = client.get("/health").json()
        assert health["status"] == "ok"
        assert isinstance(health["automatic_source_scan_enabled"], bool)
        assert health["scan_interval_seconds"] >= 3600
        payload = {
            "title": "Uzman Yardımcısı Alımı",
            "institution": "Örnek Bakanlık",
            "source_url": "https://example.gov.tr/ilan",
            "last_checked_at": "2026-12-03T10:00:00+03:00",
            "announcement_start_date": "2026-12-01",
            "application_start_date": "2026-12-02",
            "application_end_date": "2026-12-10",
            "positions": ["2 Mühendis", "3 Büro Personeli"],
        }
        response = client.post("/admin/listings", json=payload, headers={"X-Admin-Token": "test-secret"})
        assert response.status_code == 201
        assert response.json()["announcement_start_date"] == "2026-12-01"
        assert response.json()["application_start_date"] == "2026-12-02"
        assert response.json()["application_end_date"] == "2026-12-10"
        assert response.json()["positions"] == ["2 Mühendis", "3 Büro Personeli"]
        assert client.get("/listings").json() == []
        listing_id = response.json()["id"]
        client.post(
            f"/admin/listings/{listing_id}/decision?decision=approved",
            headers={"X-Admin-Token": "test-secret"},
        )
        assert len(client.get("/listings").json()) == 1



def test_cross_source_duplicate_links_one_card_but_separate_recruitment_rounds():
    from app.main import _find_duplicate
    headers = {"X-Admin-Token": "test-secret"}
    with TestClient(app) as client:
        listing_id = approved_listing(client)
        with connect() as db:
            db.execute(
                "UPDATE listings SET announcement_start_date=?,application_end_date=? WHERE id=?",
                ("2026-12-01", "2026-12-20", listing_id),
            )
            db.execute(
                "INSERT INTO listing_sources(listing_id,source_url,source_name,last_checked_at) VALUES(?,?,?,?)",
                (listing_id, "https://other-source.gov.tr/ilan/123", "Diğer kamu kaynağı", "2026-12-05T10:00:00+03:00"),
            )
            duplicate = _find_duplicate(db, {
                "title": "Uzman Yardımcısı Alımı",
                "institution": "Örnek Bakanlık",
                "source_reference_url": "https://third-source.gov.tr/duyuru/456",
                "source_url": "https://third-source.gov.tr/duyuru/456",
                "announcement_start_date": "2026-12-02",
                "application_end_date": "2026-12-20",
                "city": None,
            })
            assert duplicate["id"] == listing_id

            different_round = _find_duplicate(db, {
                "title": "Uzman Yardımcısı Alımı",
                "institution": "Örnek Bakanlık",
                "source_reference_url": "https://third-source.gov.tr/duyuru/789",
                "source_url": "https://third-source.gov.tr/duyuru/789",
                "announcement_start_date": "2027-03-15",
                "application_end_date": "2027-04-01",
                "city": None,
            })
            assert different_round is None

        response = client.get("/listings")
        assert response.status_code == 200
        assert len(response.json()) == 1
        links = response.json()[0]["source_links"]
        assert any(x["source_url"] == "https://other-source.gov.tr/ilan/123" for x in links)
        assert any(x["source_url"] == "https://example.gov.tr/ilan" for x in links)


def test_free_favorite_limit_two():
    with TestClient(app) as client:
        ids = [approved_listing(client) for _ in range(3)]
        for listing_id in ids[:2]:
            assert client.post(f"/users/demo/favorites/{listing_id}").status_code == 200
        assert client.post(f"/users/demo/favorites/{ids[2]}").status_code == 409
        assert len(client.get("/users/demo/favorites").json()) == 2


def test_eligibility_endpoint_uses_approved_listing_rules_and_does_not_store_profile():
    rules = {
        "age_max": 28,
        "age_as_of": "2026-12-03",
        "education_levels": ["Lisans"],
        "kpss_score_types": ["P3"],
        "kpss_exam_years": [2024],
        "kpss_min_score": 80,
    }
    with TestClient(app) as client:
        listing_id = approved_listing(client, rules)
        profile = {
            "birth_date": "1998-12-04",
            "education_level": "Lisans",
            "kpss_scores": [{"score_type": "P3", "exam_year": 2024, "score": 82.5}],
        }
        result = client.post(f"/listings/{listing_id}/eligibility", json=profile)
        assert result.status_code == 200
        assert result.json()["status"] == "eligible"
        with connect() as db:
            row = db.execute("SELECT eligibility_rules FROM listings WHERE id=?", (listing_id,)).fetchone()
            assert "1998-12-04" not in row["eligibility_rules"]


def test_eligibility_remains_available_for_an_expired_approved_listing():
    with TestClient(app) as client:
        listing_id = approved_listing(client, {"education_levels": ["Lisans"]})
        with connect() as db:
            db.execute(
                "UPDATE listings SET application_end_date=?, deadline=? WHERE id=?",
                ("2026-12-01", "2026-12-01", listing_id),
            )
        response = client.post(
            f"/listings/{listing_id}/eligibility",
            json={"education_level": "Lisans"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "eligible"


def test_eligibility_not_available_for_pending_listing():
    with TestClient(app) as client:
        response = client.post(
            "/admin/listings",
            json={
                "title": "Uzman Yardımcısı Alımı",
                "institution": "Örnek Bakanlık",
                "source_url": "https://example.gov.tr/ilan",
                "last_checked_at": "2026-12-03T10:00:00+03:00",
                "eligibility_rules": {"age_max": 30, "age_as_of": "2026-12-03"},
            },
            headers={"X-Admin-Token": "test-secret"},
        )
        assert response.status_code == 201
        assert client.post(
            f"/listings/{response.json()['id']}/eligibility",
            json={"birth_date": "2000-01-01"},
        ).status_code == 404


def test_memurobotu_ingestion_creates_pending_only_and_skips_duplicates(monkeypatch):
    from app import main
    monkeypatch.setattr(main, "source_status", lambda: [{
        "last_result": "success", "candidates_found": 1, "total_count": 1,
        "pages_checked": 1, "pages_expected": 1, "error": None,
    }])
    monkeypatch.setattr(main, "fetch_memurobotu_announcements", lambda progress_callback=None: [{
        "title": "Kamu-Akademik Personel Alımı",
        "institution": "İlan sahibi kurum incelemede doğrulanacak",
        "description": "MemuRobotu ilan listesinden tespit edildi.",
        "source_url": "https://memurobotu.com/ilan/test-ilan-001",
        "source_name": "MemuRobotu – Tüm kamu personel ilanları",
        "pdf_url": None,
        "eligibility_rules": {"kpss_score_types": ["P3"], "kpss_min_score": 70},
        "announcement_start_date": None,
        "application_start_date": None,
        "application_end_date": None,
        "positions": [],
    }])
    headers = {"X-Admin-Token": "test-secret"}
    with TestClient(app) as client:
        first = client.post("/admin/ingest/memurobotu", headers=headers)
        assert first.status_code == 202
        assert first.json()["status"] == "started"
        first_status = client.get("/admin/ingest/memurobotu/status", headers=headers)
        assert first_status.status_code == 200
        assert first_status.json()["status"] == "completed"
        assert first_status.json()["progress"] == 100
        assert first_status.json()["stage"] == "completed"
        assert first_status.json()["result"]["inserted_pending"] == 1
        assert first_status.json()["result"]["approval_required"] is True
        assert client.get("/listings").json() == []
        pending = client.get("/admin/listings/pending", headers=headers).json()
        assert len(pending) == 1
        assert pending[0]["source_name"] == "MemuRobotu – Tüm kamu personel ilanları"
        assert pending[0]["pdf_url"] is None
        assert pending[0]["announcement_start_date"] is None
        assert pending[0]["positions"] == []
        assert pending[0]["eligibility_rules"]["kpss_min_score"] == 70
        monkeypatch.setattr(main, "fetch_memurobotu_announcements", lambda progress_callback=None: [{
            "title": "Kamu-Akademik Personel Alımı",
            "institution": "İlan sahibi kurum incelemede doğrulanacak",
            "description": "MemuRobotu ilan listesinden tespit edildi.",
            "source_url": "https://memurobotu.com/ilan/test-ilan-001",
            "source_name": "MemuRobotu – Tüm kamu personel ilanları",
            "pdf_url": "https://memurobotu.com/files/test.pdf",
            "eligibility_rules": {"kpss_score_types": ["P3"], "kpss_min_score": 70},
            "announcement_start_date": "2026-12-01",
            "application_start_date": "2026-12-02",
            "application_end_date": "2026-12-10",
            "positions": ["2 Mühendis", "3 Büro Personeli"],
        }])
        second = client.post("/admin/ingest/memurobotu", headers=headers)
        assert second.status_code == 202
        second_status = client.get("/admin/ingest/memurobotu/status", headers=headers)
        assert second_status.status_code == 200
        assert second_status.json()["status"] == "completed"
        assert second_status.json()["result"]["inserted_pending"] == 0
        assert second_status.json()["result"]["duplicates_skipped"] == 1
        refreshed = client.get("/admin/listings/pending", headers=headers).json()[0]
        assert refreshed["pdf_url"] == "https://memurobotu.com/files/test.pdf"
        assert refreshed["announcement_start_date"] == "2026-12-01"
        assert refreshed["application_start_date"] == "2026-12-02"
        assert refreshed["application_end_date"] == "2026-12-10"
        assert refreshed["positions"] == ["2 Mühendis", "3 Büro Personeli"]



def test_ingestion_rolls_back_failed_candidate_and_continues(monkeypatch):
    from app import main
    original = main._find_duplicate

    def fail_one_candidate(db, item):
        if item["source_url"].endswith("/bad"):
            raise RuntimeError("simulated candidate failure")
        return original(db, item)

    monkeypatch.setattr(main, "_find_duplicate", fail_one_candidate)
    candidates = [
        {
            "title": "Başarılı Personel Alımı",
            "institution": "Örnek Kurum",
            "description": "Okunabilir ilan metni",
            "source_url": "https://memurobotu.com/ilan/good",
            "source_name": "MemuRobotu",
            "eligibility_rules": {},
            "positions": [],
        },
        {
            "title": "Hatalı Personel Alımı",
            "institution": "Başka Kurum",
            "description": "Hatalı kayıt",
            "source_url": "https://memurobotu.com/ilan/bad",
            "source_name": "MemuRobotu",
            "eligibility_rules": {},
            "positions": [],
        },
    ]
    result = main._ingest_candidates(candidates, "MemuRobotu")
    assert result["inserted_pending"] == 1
    assert result["duplicates_skipped"] == 0
    assert result["failed_candidates"] == 1
    assert "simulated candidate failure" in result["failure_samples"][0]["error"]
    with connect() as db:
        row = db.execute("SELECT title FROM listings WHERE source_url=?", (
            "https://memurobotu.com/ilan/good",
        )).fetchone()
        assert row is not None
        assert row["title"] == "Başarılı Personel Alımı"


def test_memurobotu_ingestion_requires_admin_token():
    with TestClient(app) as client:
        assert client.post("/admin/ingest/memurobotu").status_code == 401


def test_admin_dashboard_is_served():
    with TestClient(app) as client:
        response = client.get("/admin")
        assert response.status_code == 200
        assert "KamuPusula" in response.text
        assert "Genel Bakış" in response.text
        assert "Onay Kuyruğu" in response.text
        assert "dashboard-stats" in response.text
        assert "Yönetici girişi" in response.text
        assert 'type="password"' in response.text
        assert "X-Admin-Token" not in response.text
        assert 'id="new-form"' in response.text
        assert 'id="source-run"' in response.text
        assert 'data-view="audit"' in response.text


def test_source_catalog_is_visible():
    with TestClient(app) as client:
        rows = client.get("/sources").json()
        assert len(rows) == 1
        assert rows[0]["key"] == "MEMUROBOTU"
        assert rows[0]["name"] == "MemuRobotu – Tüm kamu personel ilanları"
        assert "memurobotu.com/ilanlar/tumu" in rows[0]["url"]
        assert "MemuRobotu" in rows[0]["name"]


def test_profile_personalized_feed_saved_search_application_and_reminder():
    with TestClient(app) as client:
        listing_id = approved_listing(client, {
            "education_levels": ["Lisans"],
            "departments": ["Bilgisayar Mühendisliği"],
            "kpss_score_types": ["P3"],
        })
        profile = {
            "city": "İstanbul",
            "education_level": "Lisans",
            "department": "Bilgisayar Mühendisliği",
            "kpss_score_type": "P3",
        }
        assert client.put("/users/demo/profile", json=profile).status_code == 200
        assert client.get("/users/demo/profile").json()["city"] == "İstanbul"
        feed = client.get("/users/demo/feed").json()
        assert feed["profile_required"] is False
        assert len(feed["listings"]) == 1

        saved = client.post("/users/demo/saved-searches", json={
            "name": "İstanbul belediye lise",
            "city": "İstanbul",
            "institution_type": "Belediye",
            "education_level": "Lise",
        })
        assert saved.status_code == 201
        assert len(client.get("/users/demo/saved-searches").json()) == 1

        application = client.post("/users/demo/applications", json={
            "listing_id": listing_id, "status": "applied", "note": "Belgeleri teslim ettim",
            "result_date": "2027-01-15",
        })
        assert application.status_code == 201
        assert client.get("/users/demo/applications").json()[0]["note"] == "Belgeleri teslim ettim"

        reminder = client.post("/users/demo/reminders", json={
            "listing_id": listing_id, "kind": "result",
            "remind_at": "2027-01-15T09:00:00+03:00", "note": "Sonucu kontrol et",
        })
        assert reminder.status_code == 201
        assert client.get("/users/demo/reminders").json()[0]["kind"] == "result"



def test_public_listing_filters_by_city_institution_and_recruitment_type():
    with TestClient(app) as client:
        headers = {"X-Admin-Token": "test-secret"}
        payloads = [
            {"title": "Lise Memur Alımı", "institution": "İstanbul Belediyesi",
             "source_url": "https://example.gov.tr/istanbul", "last_checked_at": "2026-12-03T10:00:00+03:00",
             "city": "İstanbul", "institution_type": "Belediye", "recruitment_type": "KPSS"},
            {"title": "Teknisyen Alımı", "institution": "Ankara Üniversitesi",
             "source_url": "https://example.gov.tr/ankara", "last_checked_at": "2026-12-03T10:00:00+03:00",
             "city": "Ankara", "institution_type": "Üniversite", "recruitment_type": "Sözleşmeli"},
        ]
        for payload in payloads:
            created = client.post("/admin/listings", json=payload, headers=headers)
            assert created.status_code == 201
            assert client.post(
                f"/admin/listings/{created.json()['id']}/decision?decision=approved",
                headers=headers,
            ).status_code == 200
        istanbul = client.get("/listings", params={"city": "İstanbul"}).json()
        assert len(istanbul) == 1
        assert istanbul[0]["institution"] == "İstanbul Belediyesi"
        belediye = client.get("/listings", params={"institution_type": "Belediye"}).json()
        assert len(belediye) == 1
        kpss = client.get("/listings", params={"recruitment_type": "KPSS"}).json()
        assert len(kpss) == 1
        search = client.get("/listings", params={"q": "Ankara"}).json()
        assert len(search) == 1



def test_user_data_routes_can_be_disabled_before_public_deployment(monkeypatch):
    from app import main
    monkeypatch.setattr(main, "DEV_USER_ROUTES_ENABLED", False)
    with TestClient(app) as client:
        response = client.get("/users/demo/profile")
        assert response.status_code == 503
        assert "kimlik doğrulaması" in response.json()["detail"]


def test_admin_can_edit_listing_and_bulk_delete_pending():
    with TestClient(app) as client:
        login = client.post("/admin/login", json={"password": "admin-test-password"})
        assert login.status_code == 200
        headers = {"X-Admin-Token": "test-secret"}
        first = client.post("/admin/listings", json={
            "title": "Düzenlenecek İlan",
            "institution": "Örnek Kurum",
            "description": "İlk ilan metni",
            "source_url": "https://example.gov.tr/first",
            "last_checked_at": "2026-12-03T10:00:00+03:00",
        }, headers=headers)
        second = client.post("/admin/listings", json={
            "title": "Silinecek Bekleyen İlan",
            "institution": "Örnek Kurum",
            "description": "İkinci ilan metni",
            "source_url": "https://example.gov.tr/second",
            "last_checked_at": "2026-12-03T10:00:00+03:00",
        }, headers=headers)
        assert first.status_code == 201 and second.status_code == 201
        updated = first.json()
        updated.update({
            "title": "Güncellenmiş İlan Başlığı",
            "description": "İlan metninin tamamı güncellendi.",
        })
        response = client.put(f"/admin/listings/{first.json()['id']}", json=updated, headers=headers)
        assert response.status_code == 200
        assert response.json()["title"] == "Güncellenmiş İlan Başlığı"
        assert response.json()["description"] == "İlan metninin tamamı güncellendi."
        deleted = client.delete("/admin/listings/pending", headers=headers)
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] == 2
        assert client.get("/admin/listings/pending", headers=headers).json() == []
        assert len(client.get("/admin/listings", headers=headers).json()) == 0



def test_admin_dashboard_stats_counts_profiles_and_listing_statuses():
    with TestClient(app) as client:
        pending = client.post("/admin/listings", json={
            "title": "Bekleyen İlan", "institution": "Örnek Kurum",
            "description": "", "source_url": "https://example.gov.tr/pending",
            "last_checked_at": "2026-12-03T10:00:00+03:00",
        }, headers={"X-Admin-Token": "test-secret"})
        assert pending.status_code == 201
        approved_listing(client)
        client.put("/users/dashboard-user/profile", json={
            "city": "Bursa", "education_level": "Lisans",
            "department": "İşletme", "kpss_score_type": "P3",
        })
        assert client.get("/admin/dashboard/stats").status_code == 401
        client.post("/admin/login", json={"password": "admin-test-password"})
        stats = client.get("/admin/dashboard/stats", headers={"X-Admin-Token": "test-secret"})
        assert stats.status_code == 200
        assert stats.json()["total_listings"] == 2
        assert stats.json()["pending_listings"] == 1
        assert stats.json()["approved_listings"] == 1
        assert stats.json()["rejected_listings"] == 0
        assert stats.json()["user_profiles"] == 1
        assert stats.json()["account_registration_available"] is False


def test_admin_can_unpublish_and_republish_existing_listing():
    with TestClient(app) as client:
        headers = {"X-Admin-Token": "test-secret"}
        listing_id = approved_listing(client)
        assert len(client.get("/listings").json()) == 1
        unpublished = client.post(
            f"/admin/listings/{listing_id}/status?status=pending",
            headers=headers,
        )
        assert unpublished.status_code == 200
        assert unpublished.json()["status"] == "pending"
        assert client.get("/listings").json() == []
        republished = client.post(
            f"/admin/listings/{listing_id}/status?status=approved",
            headers=headers,
        )
        assert republished.status_code == 200
        assert republished.json()["status"] == "approved"
        assert len(client.get("/listings").json()) == 1


def test_admin_login_checks_configured_email(monkeypatch):
    from app import main
    monkeypatch.setattr(main, "ADMIN_EMAIL", "admin@example.com")
    with TestClient(app) as client:
        wrong = client.post("/admin/login", json={"email": "other@example.com", "password": "admin-test-password"})
        assert wrong.status_code == 401
        correct = client.post("/admin/login", json={"email": "ADMIN@example.com", "password": "admin-test-password"})
        assert correct.status_code == 200


def test_memurobotu_components_page_is_served_in_turkish():
    with TestClient(app) as client:
        response = client.get("/admin/memurobotu-components")
        assert response.status_code == 200
        assert 'lang="tr"' in response.text
        assert "MemuRobotu canlı tarama ve ilan inceleme" in response.text
        assert 'id="live-listings"' in response.text
        assert "api('/admin/listings?limit=5000')" in response.text
        assert "data-review" in response.text
        assert "38 yeni ilan bulundu" not in response.text
        assert "İzmir Büyükşehir Belediyesi" not in response.text



def test_admin_catalog_and_content_crud_are_persistent_and_protected():
    headers = {"X-Admin-Token": "test-secret"}
    with TestClient(app) as client:
        assert client.get("/admin/catalog").status_code == 401
        created = client.post("/admin/catalog", headers=headers, json={
            "kind": "institution", "value": "Sağlık Bakanlığı", "description": "Merkez teşkilatı"
        })
        assert created.status_code == 201
        entry = created.json()
        assert entry["value"] == "Sağlık Bakanlığı"
        assert client.post("/admin/catalog", headers=headers, json={
            "kind": "institution", "value": "Sağlık Bakanlığı"
        }).status_code == 409
        updated = client.put(f"/admin/catalog/{entry['id']}", headers=headers, json={
            "value": "Türkiye Sağlık Bakanlığı", "description": "Güncel ad", "active": True
        })
        assert updated.status_code == 200
        assert updated.json()["value"] == "Türkiye Sağlık Bakanlığı"
        assert len(client.get("/admin/catalog", headers=headers).json()) == 1
        assert client.delete(f"/admin/catalog/{entry['id']}", headers=headers).status_code == 200
        assert client.get("/admin/catalog", headers=headers).json() == []

        content = client.post("/admin/content", headers=headers, json={
            "content_type": "faq", "title": "KPSS P3 nedir?", "body": "Lisans düzeyi puan türüdür."
        })
        assert content.status_code == 201
        content_id = content.json()["id"]
        assert content.json()["content_type"] == "faq"
        changed = client.put(f"/admin/content/{content_id}", headers=headers, json={
            "title": "KPSS P3 puanı nedir?", "body": "Güncellenmiş açıklama.", "active": True
        })
        assert changed.status_code == 200
        assert changed.json()["body"] == "Güncellenmiş açıklama."
        assert any(row["title"] == "KPSS P3 puanı nedir?" for row in client.get("/admin/content", headers=headers).json())
        assert client.delete(f"/admin/content/{content_id}", headers=headers).status_code == 200
        assert all(row["id"] != content_id for row in client.get("/admin/content", headers=headers).json())


def test_public_guide_content_is_seeded():
    with TestClient(app) as client:
        rows = client.get('/content').json()
        assert {row['content_type'] for row in rows} == {'term', 'faq', 'onboarding'}
        assert len([row for row in rows if row['content_type'] == 'term']) >= 8
        assert len([row for row in rows if row['content_type'] == 'faq']) >= 6
        assert len([row for row in rows if row['content_type'] == 'onboarding']) >= 4
        assert client.get('/content?content_type=invalid').status_code == 422
        assert client.get('/admin/content').status_code == 401


def test_memurobotu_rescan_keeps_rejected_status_and_matches_source_reference():
    from app.main import _ingest_candidates
    with TestClient(app) as client:
        headers = {"X-Admin-Token": "test-secret"}
        created = client.post("/admin/listings", headers=headers, json={
            "title": "MemuRobotu örnek ilan",
            "institution": "Örnek Belediye",
            "description": "İlk açıklama",
            "source_url": "https://memurobotu.com/ilan/ornek-ilan",
            "last_checked_at": "2026-12-04T10:00:00+03:00",
        })
        assert created.status_code == 201
        listing_id = created.json()["id"]
        rejected = client.post(
            f"/admin/listings/{listing_id}/status?status=rejected", headers=headers
        )
        assert rejected.status_code == 200
        result = _ingest_candidates([{
            "title": "MemuRobotu örnek ilan güncellendi",
            "institution": "Örnek Belediye",
            "description": "Güncel kaynak açıklaması",
            "source_url": "https://kurum.gov.tr/basvuru/ornek",
            "source_reference_url": "https://memurobotu.com/ilan/ornek-ilan",
            "source_name": "MemuRobotu",
            "eligibility_rules": {},
            "positions": [],
        }], "MemuRobotu")
        rows = client.get("/admin/listings?limit=5000", headers=headers).json()
        assert len(rows) == 1
        assert rows[0]["id"] == listing_id
        assert rows[0]["status"] == "rejected"
        assert rows[0]["title"] == "MemuRobotu örnek ilan güncellendi"
        assert result["inserted_pending"] == 0
        assert result["refreshed_existing"] == 1
        assert result["status_counts"]["rejected"] == 1


def test_admin_notification_drafts_can_be_saved_sent_and_polled():
    headers = {"X-Admin-Token": "test-secret"}
    with TestClient(app) as client:
        assert client.get("/admin/notifications").status_code == 401
        draft = client.post("/admin/notifications", headers=headers, json={
            "title": "Yeni kamu ilanları",
            "body": "Yeni personel alımları KamuPusula'da yayında.",
        })
        assert draft.status_code == 201
        notification_id = draft.json()["id"]
        assert draft.json()["status"] == "draft"
        assert client.get("/notifications").json() == []
        changed = client.put(f"/admin/notifications/{notification_id}", headers=headers, json={
            "title": "Güncel kamu ilanları",
            "body": "Yeni ilanları şimdi inceleyin.",
        })
        assert changed.status_code == 200
        sent = client.post(f"/admin/notifications/{notification_id}/send", headers=headers)
        assert sent.status_code == 200
        assert sent.json()["notification"]["status"] == "sent"
        feed = client.get("/notifications?after_id=0").json()
        assert len(feed) == 1
        assert feed[0]["id"] == notification_id
        assert feed[0]["title"] == "Güncel kamu ilanları"
        assert client.put(f"/admin/notifications/{notification_id}", headers=headers, json={
            "title": "Değiştirilmemeli", "body": "Yayınlanan mesaj değiştirilemez."
        }).status_code == 404
        assert client.get(f"/notifications?after_id={notification_id}").json() == []


def test_admin_notification_length_validation():
    with TestClient(app) as client:
        response = client.post("/admin/notifications", headers={"X-Admin-Token": "test-secret"}, json={
            "title": "x" * 51, "body": "Bildirim metni"
        })
        assert response.status_code == 422


def test_admin_listing_filter_all_returns_each_review_state():
    with TestClient(app) as client:
        headers = {"X-Admin-Token": "test-secret"}
        pending = client.post("/admin/listings", headers=headers, json={
            "title": "Bekleyen", "institution": "Kurum", "source_url": "https://example.gov.tr/pending-state",
            "last_checked_at": "2026-12-04T10:00:00+03:00",
        }).json()
        approved = approved_listing(client)
        rejected = client.post("/admin/listings", headers=headers, json={
            "title": "Reddedilen", "institution": "Kurum", "source_url": "https://example.gov.tr/rejected-state",
            "last_checked_at": "2026-12-04T10:00:00+03:00",
        }).json()
        client.post(f"/admin/listings/{rejected['id']}/status?status=rejected", headers=headers)
        rows = client.get("/admin/listings?limit=5000", headers=headers).json()
        states = {row["id"]: row["status"] for row in rows}
        assert states[pending["id"]] == "pending"
        assert states[approved] == "approved"
        assert states[rejected["id"]] == "rejected"



def test_expired_listings_disappear_after_turkey_local_end_of_day(monkeypatch):
    from app import main

    # The application compares calendar dates in Europe/Istanbul. The closing
    # date itself remains visible until 23:59:59; it disappears the next day.
    monkeypatch.setattr(main, "_istanbul_today", lambda: "2026-12-04")
    with TestClient(app) as client:
        expired_id = approved_listing_with_dates(client, "2026-12-03")
        today_id = approved_listing_with_dates(client, "2026-12-04")
        future_id = approved_listing_with_dates(client, "2026-12-10")
        unknown_id = approved_listing_with_dates(client, None)

        public_ids = {item["id"] for item in client.get("/listings").json()}
        assert expired_id not in public_ids
        assert {today_id, future_id, unknown_id}.issubset(public_ids)

        assert client.post(
            f"/listings/{expired_id}/eligibility",
            json={"education_level": "Lisans"},
        ).status_code == 404

        # The administrator still retains the expired listing for history.
        admin_ids = {
            item["id"] for item in client.get(
                "/admin/listings",
                headers={"X-Admin-Token": "test-secret"},
            ).json()
        }
        assert expired_id in admin_ids


def approved_listing_with_dates(client, end_date):
    payload = {
        "title": "Tarihli Personel Alımı",
        "institution": "Örnek Kurum",
        "description": "Başvuru şartları resmî ilandadır.",
        "source_url": f"https://example.gov.tr/ilan/{end_date or 'tarihsiz'}",
        "last_checked_at": "2026-12-03T10:00:00+03:00",
        "application_end_date": end_date,
        "deadline": end_date,
    }
    response = client.post(
        "/admin/listings",
        json=payload,
        headers={"X-Admin-Token": "test-secret"},
    )
    assert response.status_code == 201
    listing_id = response.json()["id"]
    decision = client.post(
        f"/admin/listings/{listing_id}/decision?decision=approved",
        headers={"X-Admin-Token": "test-secret"},
    )
    assert decision.status_code == 200
    return listing_id



def test_listing_text_removes_only_trailing_standalone_navigation_labels():
    from app.text_cleaning import clean_listing_text

    raw = (
        "Keşfet başlığı açıklama içinde cümle olarak geçer.\n\n"
        "Yasal düzenlemeye göre başvuru yapılır.\n\n"
        "Destek personeli alımı için başvurun.\n\n"
        "Keşfet\n\nYasal\n\nDestek"
    )
    cleaned = clean_listing_text(raw)
    assert "Keşfet başlığı açıklama içinde cümle olarak geçer." in cleaned
    assert "Yasal düzenlemeye göre başvuru yapılır." in cleaned
    assert "Destek personeli alımı için başvurun." in cleaned
    assert not cleaned.rstrip().endswith("Keşfet")
    assert not cleaned.rstrip().endswith("Yasal")
    assert not cleaned.rstrip().endswith("Destek")
    assert "MemuRobotu bir kamu kurumu sitesi değildir" not in clean_listing_text(
        "İlan metni.\n\nMemuRobotu bir kamu kurumu sitesi değildir."
    )


def test_admin_listing_input_and_output_strip_source_navigation_text():
    with TestClient(app) as client:
        payload = {
            "title": "Uzman Yardımcısı Alımı",
            "institution": "Örnek Bakanlık",
            "description": (
                "Başvuru şartları\n\nMemuRobotu bir kamu kurumu sitesi değildir.\n\n"
                "Keşfet\n\nYasal\n\nDestek"
            ),
            "source_url": "https://example.gov.tr/ilan/clean-text",
            "last_checked_at": "2026-12-06T10:00:00+03:00",
        }
        response = client.post(
            "/admin/listings", json=payload,
            headers={"X-Admin-Token": "test-secret"},
        )
        assert response.status_code == 201
        description = response.json()["description"]
        assert "MemuRobotu bir kamu kurumu sitesi değildir" not in description
        assert description.strip() == "Başvuru şartları"



def test_candidate_sanitizer_rejects_contradictory_publication_date_and_aggregator_as_portal():
    from app.main import _sanitize_candidate_facts

    candidate = {
        "announcement_start_date": "2026-12-24",
        "application_end_date": "2026-12-07",
        "deadline": "2026-12-07",
        "application_method": "https://kamuilan.sbb.gov.tr/",
    }
    _sanitize_candidate_facts(candidate)
    assert candidate["announcement_start_date"] is None
    assert candidate["_invalid_announcement_start_date"] is True
    assert candidate["application_method"] is None


def test_public_listing_source_links_include_only_primary_source():
    client = TestClient(app)
    listing_id = approved_listing(client)
    with connect() as db:
        db.execute(
            "INSERT INTO listing_sources(listing_id,source_url,source_name,last_checked_at) VALUES(?,?,?,?)",
            (listing_id, "https://memurobotu.com/ilan/unrelated", "MemuRobotu", "2026-12-06T10:00:00Z"),
        )
    response = client.get("/listings")
    assert response.status_code == 200
    item = next(x for x in response.json() if x["id"] == listing_id)
    assert len(item["source_links"]) == 1
    assert item["source_links"][0]["source_url"] == "https://example.gov.tr/ilan"

def test_historical_refresh_parameterizes_archived_url_pattern_and_updates_publication_date(monkeypatch):
    from app import main

    source_url = "https://memurobotu.com/ilan/regression-publication-date-2026"
    headers = {"X-Admin-Token": "test-secret"}
    with TestClient(app) as client:
        created = client.post(
            "/admin/listings",
            json={
                "title": "Yayın Tarihi Güncelleme Test İlanı",
                "institution": "Örnek Kurum",
                "description": "Resmî duyuru metni",
                "source_url": source_url,
                "last_checked_at": "2026-12-01T10:00:00+03:00",
            },
            headers=headers,
        )
        assert created.status_code == 201
        listing_id = created.json()["id"]
        assert created.json()["announcement_start_date"] is None

        monkeypatch.setattr(main, "fetch_memurobotu_announcements", lambda: [])
        monkeypatch.setattr(main, "_detail", lambda url: {
            "title": "Yayın Tarihi Güncelleme Test İlanı",
            "institution": "Örnek Kurum",
            "description": "Resmî duyuru metni",
            "source_url": url,
            "source_reference_url": url,
            "source_name": "MemuRobotu",
            "pdf_url": None,
            "eligibility_rules": {},
            "city": None,
            "deadline": None,
            "announcement_start_date": "2026-12-04",
            "application_start_date": None,
            "application_end_date": None,
            "positions": [],
            "recruitment_type": None,
            "vacancy_count": None,
            "application_method": None,
            "last_checked_at": "2026-12-06T10:00:00+03:00",
        })

        started = client.post("/admin/refresh/memurobotu", headers=headers)
        assert started.status_code == 202
        status = client.get("/admin/refresh/memurobotu/status", headers=headers)
        assert status.status_code == 200
        assert status.json()["status"] == "completed"
        assert status.json()["result"]["refreshed_existing"] == 1

        with connect() as db:
            row = db.execute(
                "SELECT announcement_start_date FROM listings WHERE id=?",
                (listing_id,),
            ).fetchone()
        assert row["announcement_start_date"] == "2026-12-04"
