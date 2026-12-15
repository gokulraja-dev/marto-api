"""Regression: PATCH /domains/{id} returned 500 for every request (refresh on a non-ORM object)."""

import uuid

import pytest


@pytest.fixture
def admin(client, sql):
    email = f"admin-{uuid.uuid4().hex[:8]}@example.com"
    body = {"firstname": "A", "lastname": "Admin", "email": email, "password": "password123", "role": "BUYER"}
    assert client.post("/user", json=body).status_code == 201
    sql("UPDATE users SET role='ADMIN' WHERE email=?", (email,))  # throwaway test DB only
    tok = client.post("/auth/login", json={"email": email, "password": "password123"})
    return {"Authorization": f"Bearer {tok.json()['access_token']}"}


def new_domain(client, admin):
    r = client.post("/domains", headers=admin, json={"name": "Dom " + uuid.uuid4().hex[:6]})
    assert r.status_code == 201, r.text
    return r.json()


def test_rename_returns_full_response(client, admin):
    d = new_domain(client, admin)
    name = "Renamed " + uuid.uuid4().hex[:6]
    r = client.patch(f"/domains/{d['id']}", headers=admin, json={"name": f"  {name}  ", "description": "New"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["id"] == d["id"] and body["name"] == name and body["description"] == "New"
    assert body["slug"] != d["slug"] and "primary_image" in body
    assert client.get(f"/domains/{d['id']}", headers=admin).json()["name"] == name


def test_toggle_is_active(client, admin):
    d = new_domain(client, admin)
    r = client.patch(f"/domains/{d['id']}", headers=admin, json={"is_active": False})
    assert r.status_code == 200, r.text
    assert r.json()["is_active"] is False
    r = client.patch(f"/domains/{d['id']}", headers=admin, json={"is_active": True})
    assert r.status_code == 200 and r.json()["is_active"] is True


def test_missing_domain_is_404(client, admin):
    r = client.patch("/domains/999999", headers=admin, json={"name": "Nope"})
    assert r.status_code == 404 and r.json()["detail"] == "Domain not found"


def test_duplicate_name_is_409_and_unchanged(client, admin):
    a, b = new_domain(client, admin), new_domain(client, admin)
    r = client.patch(f"/domains/{b['id']}", headers=admin, json={"name": a["name"]})
    assert r.status_code == 409
    assert client.get(f"/domains/{b['id']}", headers=admin).json()["name"] == b["name"]


def test_empty_payload_is_400(client, admin):
    d = new_domain(client, admin)
    assert client.patch(f"/domains/{d['id']}", headers=admin, json={}).status_code == 400


def test_non_admin_forbidden(client):
    from test_checkout_stock import _register

    h = _register(client, "BUYER")
    assert client.patch("/domains/1", headers=h, json={"name": "X"}).status_code == 403
