import os
from fastapi.testclient import TestClient

os.environ["KAMUPUSULA_DB"] = "/tmp/kamupusula-test.db"
os.environ["KAMUPUSULA_ADMIN_TOKEN"] = "test-secret"

from app.main import app
from app.db import init_db, connect


def setup_function():
    with connect() as db:
        db.executescript("DELETE FROM favorites; DELETE FROM listings;")


def approved_listing(client):
    payload = {"title":"Uzman Yardımcısı Alımı", "institution":"Örnek Bakanlık", "description":"KPSS şartı", "source_url":"https://example.gov.tr/ilan", "last_checked_at":"2026-12-03T10:00:00+03:00"}
    response = client.post("/admin/listings", json=payload, headers={"X-Admin-Token":"test-secret"})
    assert response.status_code == 201
    listing_id = response.json()["id"]
    response = client.post(f"/admin/listings/{listing_id}/decision?decision=approved", headers={"X-Admin-Token":"test-secret"})
    assert response.status_code == 200
    return listing_id


def test_health_and_approval_gate():
    init_db()
    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"
        payload = {"title":"Uzman Yardımcısı Alımı", "institution":"Örnek Bakanlık", "source_url":"https://example.gov.tr/ilan", "last_checked_at":"2026-12-03T10:00:00+03:00"}
        response = client.post("/admin/listings", json=payload, headers={"X-Admin-Token":"test-secret"})
        assert response.status_code == 201
        assert client.get("/listings").json() == []
        listing_id = response.json()["id"]
        client.post(f"/admin/listings/{listing_id}/decision?decision=approved", headers={"X-Admin-Token":"test-secret"})
        assert len(client.get("/listings").json()) == 1


def test_free_favorite_limit_two():
    init_db()
    with TestClient(app) as client:
        ids = [approved_listing(client) for _ in range(3)]
        for listing_id in ids[:2]:
            assert client.post(f"/users/demo/favorites/{listing_id}").status_code == 200
        assert client.post(f"/users/demo/favorites/{ids[2]}").status_code == 409
        assert len(client.get("/users/demo/favorites").json()) == 2
