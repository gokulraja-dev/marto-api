"""Seller API improvements: category delete conflict, reserved_stock, seller order status filter."""

# The imported `buyer`/`seller` pytest fixtures are re-bound as test parameters.
# ruff: noqa: F811

import io
import uuid

import pytest
from PIL import Image
from test_checkout_stock import (  # noqa: F401
    _register,
    add,
    buyer,
    checkout,
    make_product,
    seller,
    stock,
)

STATUSES = ["REQUESTED", "ACCEPTED", "REJECTED", "DISPATCHED", "DELIVERED", "COMPLETED", "CANCELLED"]


def new_category(client, seller):
    r = client.post(
        "/categories",
        headers=seller["h"],
        json={"domain_id": 1, "name": "Cat " + uuid.uuid4().hex[:6]},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


# ── Categories ─────────────────────────────────────────────────────────────────


def test_delete_empty_category(client, sql, seller):
    cid = new_category(client, seller)
    r = client.delete(f"/categories/{cid}", headers=seller["h"])
    assert r.status_code == 200
    assert sql("SELECT count(*) FROM categories WHERE id = ?", (cid,))[0][0] == 0


def test_delete_category_with_products_conflicts(client, sql, seller):
    p = make_product(client, seller)
    before = sql("SELECT * FROM products WHERE id = ?", (p["id"],))
    r = client.delete(f"/categories/{seller['category_id']}", headers=seller["h"])
    assert r.status_code == 409
    detail = r.json()["detail"]
    assert "cannot be deleted" in detail and "products" in detail
    assert "FOREIGN KEY" not in detail and "sqlite" not in detail.lower()
    assert sql("SELECT count(*) FROM categories WHERE id = ?", (seller["category_id"],))[0][0] == 1
    assert sql("SELECT * FROM products WHERE id = ?", (p["id"],)) == before


def test_category_delete_recovers_after_products_removed(client, seller):
    p = make_product(client, seller)
    assert client.delete(f"/categories/{seller['category_id']}", headers=seller["h"]).status_code == 409
    assert client.delete(f"/products/{p['id']}", headers=seller["h"]).status_code == 200
    assert client.delete(f"/categories/{seller['category_id']}", headers=seller["h"]).status_code == 200


def test_other_seller_cannot_delete_category(client, sql, seller):
    other = {"h": _register(client, "SELLER")}
    client.post("/sellers/profile", headers=other["h"], json={"business_name": "O " + uuid.uuid4().hex[:5]})
    for cid in (seller["category_id"], new_category(client, seller)):
        assert client.delete(f"/categories/{cid}", headers=other["h"]).status_code == 404
        assert sql("SELECT count(*) FROM categories WHERE id = ?", (cid,))[0][0] == 1


# ── Products ───────────────────────────────────────────────────────────────────


def test_product_response_includes_reserved_stock(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=20)
    assert p["reserved_stock"] == 0
    add(client, buyer, p, 5)
    oid = checkout(client, buyer).json()["orders"][0]["id"]
    assert client.patch(f"/orders/seller/{oid}/accept", headers=seller["h"]).status_code == 200
    assert stock(sql, p["id"]) == (20.0, 5.0)
    mine = {x["id"]: x for x in client.get("/products/me", headers=seller["h"]).json()}
    assert mine[p["id"]]["reserved_stock"] == 5.0
    assert mine[p["id"]]["available_stock"] == 20.0
    patched = client.patch(f"/products/{p['id']}", headers=seller["h"], json={"price": 12})
    assert patched.status_code == 200 and patched.json()["reserved_stock"] == 5.0
    adj = client.patch(f"/products/{p['id']}", headers=seller["h"], json={"stock_adjustment": 10})
    assert adj.json()["available_stock"] == 30.0 and adj.json()["reserved_stock"] == 5.0
    assert stock(sql, p["id"]) == (30.0, 5.0)  # adjustment arithmetic unchanged


def test_untracked_inventory_stays_null(client, sql, seller):
    p = make_product(client, seller, available_stock=None)
    assert p["available_stock"] is None and p["reserved_stock"] == 0
    assert stock(sql, p["id"]) == (None, 0.0)
    r = client.patch(f"/products/{p['id']}", headers=seller["h"], json={"name": "Renamed " + uuid.uuid4().hex[:4]})
    assert r.status_code == 200 and r.json()["available_stock"] is None


def test_reserved_stock_not_client_settable(client, sql, seller):
    p = make_product(client, seller, available_stock=10)
    client.patch(f"/products/{p['id']}", headers=seller["h"], json={"reserved_stock": 7})
    assert stock(sql, p["id"]) == (10.0, 0.0)


def test_product_images_unaffected_and_public_views_compatible(client, seller, monkeypatch, tmp_path):
    from app.utils import storage

    monkeypatch.setattr(storage, "MEDIA_ROOT", tmp_path)  # never write into the real media dir
    buf = io.BytesIO()
    Image.new("RGB", (2, 2), "green").save(buf, "PNG")
    png = buf.getvalue()
    p = make_product(client, seller)
    up = client.post(f"/products/{p['id']}/images", headers=seller["h"], files=[("files", ("a.png", png, "image/png"))])
    assert up.status_code in (200, 201), up.text
    imgs = client.get(f"/products/{p['id']}/images", headers=seller["h"])
    assert imgs.status_code == 200 and imgs.json()[0]["is_primary"] is True
    d = client.get(f"/discovery/products/{p['id']}")
    assert d.status_code == 200 and d.json()["id"] == p["id"]
    assert "reserved_stock" not in d.json()  # public schema unchanged
    assert client.get("/discovery/products").status_code == 200


# ── Seller orders: status filter ───────────────────────────────────────────────


@pytest.fixture
def seeded(client, sql, buyer, seller):
    """Seven orders for one seller, one per status, created through the real flow."""
    p = make_product(client, seller, available_stock=1000)
    ids = {}
    for st in STATUSES:
        add(client, buyer, p, 1)
        ids[st] = checkout(client, buyer).json()["orders"][0]["id"]
    h = seller["h"]
    for st, steps in {
        "ACCEPTED": ["accept"],
        "REJECTED": ["reject"],
        "DISPATCHED": ["accept", "dispatch"],
        "DELIVERED": ["accept", "dispatch", "delivered"],
    }.items():
        for s in steps:
            assert client.patch(f"/orders/seller/{ids[st]}/{s}", headers=h).status_code == 200
    # No seller action yields COMPLETED/CANCELLED here; set directly on the throwaway DB.
    sql("UPDATE orders SET status='COMPLETED' WHERE id=?", (ids["COMPLETED"],))
    sql("UPDATE orders SET status='CANCELLED' WHERE id=?", (ids["CANCELLED"],))
    return ids


def test_no_filter_returns_everything(client, seller, seeded):
    r = client.get("/orders/seller?limit=100", headers=seller["h"])
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"items", "total", "page", "limit", "total_pages"}
    assert body["total"] == 7 and {o["id"] for o in body["items"]} == set(seeded.values())


@pytest.mark.parametrize("st", STATUSES)
def test_each_status_filters(client, seller, seeded, st):
    r = client.get(f"/orders/seller?status={st}", headers=seller["h"])
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1 and body["total_pages"] == 1
    assert [o["id"] for o in body["items"]] == [seeded[st]]
    assert body["items"][0]["status"] == st


def test_filter_applies_before_pagination_and_keeps_order(client, buyer, seller, sql):
    p = make_product(client, seller, available_stock=1000)
    ids = []
    for _ in range(5):
        add(client, buyer, p, 1)
        ids.append(checkout(client, buyer).json()["orders"][0]["id"])
    for oid in ids[:3]:
        assert client.patch(f"/orders/seller/{oid}/accept", headers=seller["h"]).status_code == 200
    for n, oid in enumerate(ids):  # distinct timestamps so newest-first is deterministic
        sql("UPDATE orders SET created_at = ? WHERE id = ?", (f"2030-01-01 00:00:0{n}", oid))
    p1 = client.get("/orders/seller?status=ACCEPTED&limit=2&page=1", headers=seller["h"]).json()
    p2 = client.get("/orders/seller?status=ACCEPTED&limit=2&page=2", headers=seller["h"]).json()
    assert (p1["total"], p1["total_pages"], p2["total"]) == (3, 2, 3)
    assert [o["id"] for o in p1["items"]] == [ids[2], ids[1]]  # newest first
    assert [o["id"] for o in p2["items"]] == [ids[0]]
    assert client.get("/orders/seller?status=ACCEPTED&limit=2&page=3", headers=seller["h"]).json()["items"] == []
    assert client.get("/orders/seller?status=CANCELLED", headers=seller["h"]).json()["total"] == 0
    assert client.get("/orders/seller?status=REQUESTED", headers=seller["h"]).json()["total"] == 2


@pytest.mark.parametrize("bad", ["bogus", "accepted", "", "REQUESTED,ACCEPTED"])
def test_invalid_status_is_422(client, seller, bad):
    assert client.get(f"/orders/seller?status={bad}", headers=seller["h"]).status_code == 422


def test_other_seller_sees_only_own_filtered_orders(client, seller, seeded):
    other = {"h": _register(client, "SELLER")}
    assert client.post("/sellers/profile", headers=other["h"], json={"business_name": "O " + uuid.uuid4().hex[:5]}).status_code == 201
    for q in ("", "?status=ACCEPTED"):
        r = client.get(f"/orders/seller{q}", headers=other["h"])
        assert r.status_code == 200 and r.json()["total"] == 0 and r.json()["items"] == []


def test_filter_authorization(client, buyer, seller):
    assert client.get("/orders/seller?status=ACCEPTED").status_code == 401
    assert client.get("/orders/seller?status=ACCEPTED", headers=buyer["h"]).status_code == 403
    nop = {"h": _register(client, "SELLER")}
    assert client.get("/orders/seller?status=ACCEPTED", headers=nop["h"]).status_code == 404


def test_transitions_unchanged(client, buyer, seller):
    p = make_product(client, seller, available_stock=10)
    add(client, buyer, p, 1)
    oid = checkout(client, buyer).json()["orders"][0]["id"]
    h = seller["h"]
    assert client.patch(f"/orders/seller/{oid}/dispatch", headers=h).status_code == 400
    for s in ("accept", "dispatch", "delivered"):
        assert client.patch(f"/orders/seller/{oid}/{s}", headers=h).status_code == 200
    assert client.get("/orders/seller?status=DELIVERED", headers=h).json()["total"] == 1
