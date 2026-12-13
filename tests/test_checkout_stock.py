"""Checkout hardening: NULL stock, stock/minimum validation order, atomicity, lifecycle."""

import itertools
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

_n = itertools.count(1)


def _register(client, role):
    email = f"{role.lower()}-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post(
        "/user",
        json={"firstname": "T", "lastname": role, "email": email, "password": "password123", "role": role},
    )
    assert r.status_code == 201, r.text
    tok = client.post("/auth/login", json={"email": email, "password": "password123"}).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture
def buyer(client):
    h = _register(client, "BUYER")
    r = client.post(
        "/addresses",
        headers=h,
        json={
            "full_name": "Asha Rao", "phone": "9876543210", "address_line_1": "12 MG Road",
            "city": "Bengaluru", "state": "Karnataka", "country": "India", "postal_code": "560001",
        },
    )
    assert r.status_code == 201, r.text
    return {"h": h, "address_id": r.json()["id"]}


@pytest.fixture
def seller(client):
    h = _register(client, "SELLER")
    assert client.post("/sellers/profile", headers=h, json={"business_name": "Seller " + uuid.uuid4().hex[:5]}).status_code == 201
    cat = client.post("/categories", headers=h, json={"domain_id": 1, "name": "Cat " + uuid.uuid4().hex[:6]})
    assert cat.status_code == 201, cat.text
    return {"h": h, "category_id": cat.json()["id"]}


def make_product(client, seller, **kw):
    body = {"category_id": seller["category_id"], "name": f"P{next(_n)}-{uuid.uuid4().hex[:4]}", "price": 10, "unit": "kg",
            "minimum_order_quantity": 1, "available_stock": 10, **kw}
    r = client.post("/products", headers=seller["h"], json=body)
    assert r.status_code == 201, r.text
    return r.json()


def add(client, buyer, product, qty):
    r = client.post("/cart/items", headers=buyer["h"], json={"product_id": product["id"], "quantity": qty})
    assert r.status_code in (200, 201), r.text


def checkout(client, buyer, address_id=None):
    return client.post("/orders/checkout", headers=buyer["h"], json={"address_id": address_id or buyer["address_id"]})


def stock(sql, pid):
    return sql("SELECT available_stock, reserved_stock FROM products WHERE id=?", (pid,))[0]


def cart_count(sql, product_ids):
    """Raw cart rows for these products (GET /cart hides deactivated products)."""
    q = ",".join("?" * len(product_ids))
    return sql(f"SELECT count(*) FROM cart_items WHERE product_id IN ({q})", tuple(product_ids))[0][0]


def orders_count(sql, product_id):
    return sql("SELECT count(*) FROM order_items WHERE product_id=?", (product_id,))[0][0]


# ── The two bug fixes ──────────────────────────────────────────────────────────


def test_null_stock_no_longer_crashes(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=None)
    add(client, buyer, p, 3)
    r = checkout(client, buyer)
    assert r.status_code == 201, r.text  # was HTTP 500 (TypeError on None - float)
    assert r.json()["orders"][0]["items"][0]["quantity"] == 3
    assert stock(sql, p["id"]) == (None, 0.0)  # untracked: nothing reserved or changed


def test_insufficient_stock_reports_stock_not_minimum(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=10, minimum_order_quantity=2)
    add(client, buyer, p, 5)
    client.patch(f"/products/{p['id']}", headers=seller["h"], json={"stock_adjustment": -7})  # stock now 3
    r = checkout(client, buyer)
    assert r.status_code == 400
    assert r.json()["detail"].startswith("Insufficient stock for")
    assert "Minimum order quantity" not in r.json()["detail"]
    assert "3.0" in r.json()["detail"]


def test_sellable_stock_accounts_for_reserved(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=10)
    other = {"h": _register(client, "BUYER")}
    other["address_id"] = client.post("/addresses", headers=other["h"], json={
        "full_name": "Other Buyer", "phone": "9876543210", "address_line_1": "1 Road", "city": "Pune",
        "state": "MH", "country": "India", "postal_code": "411001"}).json()["id"]
    add(client, other, p, 8)
    order_id = checkout(client, other).json()["orders"][0]["id"]
    assert client.patch(f"/orders/seller/{order_id}/accept", headers=seller["h"]).status_code == 200
    assert stock(sql, p["id"]) == (10.0, 8.0)
    add(client, buyer, p, 3)  # cart allows (vs physical stock); sellable is only 2
    r = checkout(client, buyer)
    assert r.status_code == 400 and r.json()["detail"].startswith("Insufficient stock")
    assert "2.0" in r.json()["detail"]


def test_below_minimum_reports_minimum(client, sql, buyer, seller):
    p = make_product(client, seller, minimum_order_quantity=1, available_stock=10)
    add(client, buyer, p, 1)
    client.patch(f"/products/{p['id']}", headers=seller["h"], json={"minimum_order_quantity": 5})
    r = checkout(client, buyer)
    assert r.status_code == 400
    assert r.json()["detail"] == f"Minimum order quantity for '{p['name']}' is 5.0."


def test_invalid_inventory_is_a_clean_error(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=10)
    add(client, buyer, p, 1)
    # Corrupt state the DB constraint normally forbids; bypass it for this check only.
    import os
    import sqlite3
    con = sqlite3.connect(os.environ["DATABASE_URL"].split("///")[1])
    con.execute("PRAGMA ignore_check_constraints=ON")
    con.execute("UPDATE products SET reserved_stock=15 WHERE id=?", (p["id"],))
    con.commit(); con.close()
    r = checkout(client, buyer)
    assert r.status_code == 409 and "unavailable" in r.json()["detail"]


# ── Preserved behaviour ────────────────────────────────────────────────────────


def test_single_seller_success_and_side_effects(client, sql, buyer, seller):
    p1, p2 = make_product(client, seller), make_product(client, seller, price=None)
    add(client, buyer, p1, 2); add(client, buyer, p2, 1)
    r = checkout(client, buyer)
    assert r.status_code == 201
    orders = r.json()["orders"]
    assert len(orders) == 1 and orders[0]["status"] == "REQUESTED"
    assert orders[0]["total_amount"] is None  # unpriced line → no total (existing rule)
    assert cart_count(sql, [p1["id"], p2["id"]]) == 0
    oid = orders[0]["id"]
    assert sql("SELECT count(*) FROM conversations WHERE order_id=?", (oid,))[0][0] == 1
    assert sql("SELECT count(*) FROM notifications WHERE reference_id=? AND notification_type='NEW_ORDER'", (oid,))[0][0] == 1
    assert stock(sql, p1["id"]) == (10.0, 0.0)  # checkout reserves nothing


def test_multi_seller_one_order_per_seller(client, sql, buyer, seller):
    s2 = {"h": _register(client, "SELLER")}
    client.post("/sellers/profile", headers=s2["h"], json={"business_name": "Second " + uuid.uuid4().hex[:5]})
    s2["category_id"] = client.post("/categories", headers=s2["h"], json={"domain_id": 1, "name": "C" + uuid.uuid4().hex[:6]}).json()["id"]
    a, b = make_product(client, seller), make_product(client, s2)
    add(client, buyer, a, 1); add(client, buyer, b, 2)
    r = checkout(client, buyer)
    assert r.status_code == 201 and len(r.json()["orders"]) == 2
    assert len({o["seller_id"] for o in r.json()["orders"]}) == 2
    for o in r.json()["orders"]:
        assert sql("SELECT count(*) FROM conversations WHERE order_id=?", (o["id"],))[0][0] == 1
        assert sql("SELECT count(*) FROM notifications WHERE reference_id=? AND notification_type='NEW_ORDER'", (o["id"],))[0][0] == 1


def test_failures_are_atomic(client, sql, buyer, seller):
    good, bad = make_product(client, seller), make_product(client, seller, available_stock=5)
    add(client, buyer, good, 1); add(client, buyer, bad, 4)
    client.patch(f"/products/{bad['id']}", headers=seller["h"], json={"stock_adjustment": -4})
    before = sql("SELECT count(*) FROM orders")[0][0]
    r = checkout(client, buyer)
    assert r.status_code == 400
    assert sql("SELECT count(*) FROM orders")[0][0] == before  # no partial orders
    assert cart_count(sql, [good["id"], bad["id"]]) == 2  # cart intact
    assert stock(sql, good["id"]) == (10.0, 0.0) and stock(sql, bad["id"])[1] == 0.0  # nothing reserved


@pytest.mark.parametrize("case", ["inactive", "bad_address", "foreign_address", "empty"])
def test_other_rejections(client, sql, buyer, seller, case):
    p = make_product(client, seller)
    if case != "empty":
        add(client, buyer, p, 1)
    addr = buyer["address_id"]
    if case == "inactive":
        sql("UPDATE products SET is_active=0 WHERE id=?", (p["id"],))  # no API sets this directly
    if case == "bad_address":
        addr = 999999
    if case == "foreign_address":
        o = _register(client, "BUYER")
        addr = client.post("/addresses", headers=o, json={"full_name": "Other Buyer", "phone": "9876543210", "address_line_1": "1 Road",
                           "city": "Pune", "state": "MH", "country": "India", "postal_code": "411001"}).json()["id"]
    before = sql("SELECT count(*) FROM orders")[0][0]
    r = checkout(client, buyer, addr)
    assert r.status_code in (400, 404)
    assert sql("SELECT count(*) FROM orders")[0][0] == before
    if case != "empty":
        assert cart_count(sql, [p["id"]]) == 1
    expected = {"inactive": "unavailable", "bad_address": "address not found", "foreign_address": "address not found", "empty": "cart is empty"}[case]
    assert expected in r.json()["detail"].lower()


def test_snapshot_survives_address_edit_and_delete(client, sql, buyer, seller):
    p = make_product(client, seller)
    add(client, buyer, p, 1)
    order = checkout(client, buyer).json()["orders"][0]
    aid = buyer["address_id"]
    client.patch(f"/addresses/{aid}", headers=buyer["h"], json={"full_name": "Changed", "city": "Elsewhere"})
    after_edit = client.get(f"/orders/{order['id']}", headers=buyer["h"]).json()
    assert after_edit["delivery_full_name"] == "Asha Rao" and after_edit["delivery_city"] == "Bengaluru"
    assert client.delete(f"/addresses/{aid}", headers=buyer["h"]).status_code == 200
    after_del = client.get(f"/orders/{order['id']}", headers=buyer["h"]).json()
    assert after_del["delivery_full_name"] == "Asha Rao" and after_del["address_id"] is None


def test_order_lifecycle_inventory(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=10)
    add(client, buyer, p, 4)
    oid = checkout(client, buyer).json()["orders"][0]["id"]
    s = seller["h"]
    assert client.patch(f"/orders/seller/{oid}/accept", headers=s).status_code == 200
    assert stock(sql, p["id"]) == (10.0, 4.0)  # reserved exactly once
    assert client.patch(f"/orders/seller/{oid}/accept", headers=s).status_code == 400
    assert stock(sql, p["id"]) == (10.0, 4.0)  # a second accept does not reserve again
    # cancel releases
    assert client.patch(f"/orders/buyer/{oid}/cancel", headers=buyer["h"]).status_code == 200
    assert stock(sql, p["id"]) == (10.0, 0.0)


# ── Receipt confirmation (stock completed exactly once) ────────────────────────


def _delivered_order(client, buyer, seller, product, qty):
    add(client, buyer, product, qty)
    oid = checkout(client, buyer).json()["orders"][0]["id"]
    for step in ("accept", "dispatch", "delivered"):
        assert client.patch(f"/orders/seller/{oid}/{step}", headers=seller["h"]).status_code == 200
    return oid


def order_status(sql, oid):
    return sql("SELECT status FROM orders WHERE id=?", (oid,))[0][0]


def test_confirm_receipt_finalizes_stock_once(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=10)
    oid = _delivered_order(client, buyer, seller, p, 4)
    assert stock(sql, p["id"]) == (10.0, 4.0)
    assert client.patch(f"/orders/buyer/{oid}/confirm-receipt", headers=buyer["h"]).status_code == 200
    assert stock(sql, p["id"]) == (6.0, 0.0)
    assert order_status(sql, oid) == "COMPLETED"
    # Repeating the confirmation is rejected and cannot decrement again.
    again = client.patch(f"/orders/buyer/{oid}/confirm-receipt", headers=buyer["h"])
    assert again.status_code == 400
    assert stock(sql, p["id"]) == (6.0, 0.0)


def test_confirm_receipt_failure_rolls_back_status_and_stock(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=10)
    other = make_product(client, seller, available_stock=10)
    add(client, buyer, p, 4); add(client, buyer, other, 2)
    oid = checkout(client, buyer).json()["orders"][0]["id"]
    for step in ("accept", "dispatch", "delivered"):
        assert client.patch(f"/orders/seller/{oid}/{step}", headers=seller["h"]).status_code == 200
    # Break the second item's reservation so finalising fails after the first item succeeded.
    sql("UPDATE products SET reserved_stock=0 WHERE id=?", (other["id"],))
    r = client.patch(f"/orders/buyer/{oid}/confirm-receipt", headers=buyer["h"])
    assert r.status_code == 409
    assert order_status(sql, oid) == "DELIVERED"  # status change rolled back
    assert stock(sql, p["id"]) == (10.0, 4.0)  # first item's completion rolled back too
    assert stock(sql, other["id"]) == (10.0, 0.0)


def test_confirm_receipt_concurrent_decrements_once(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=10)
    oid = _delivered_order(client, buyer, seller, p, 4)
    with ThreadPoolExecutor(6) as ex:
        rs = list(ex.map(lambda _: client.patch(f"/orders/buyer/{oid}/confirm-receipt", headers=buyer["h"]), range(6)))
    assert sorted(r.status_code for r in rs).count(200) == 1
    assert stock(sql, p["id"]) == (6.0, 0.0)


def test_null_stock_receipt_follows_untracked_lifecycle(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=None)
    oid = _delivered_order(client, buyer, seller, p, 2)
    assert client.patch(f"/orders/buyer/{oid}/confirm-receipt", headers=buyer["h"]).status_code == 200
    assert stock(sql, p["id"]) == (None, 0.0)
    assert order_status(sql, oid) == "COMPLETED"


# ── Concurrent checkout ────────────────────────────────────────────────────────


def _new_buyer(client):
    h = _register(client, "BUYER")
    aid = client.post("/addresses", headers=h, json={
        "full_name": "Other Buyer", "phone": "9876543210", "address_line_1": "1 Road", "city": "Pune",
        "state": "MH", "country": "India", "postal_code": "411001"}).json()["id"]
    return {"h": h, "address_id": aid}


def _parallel(fn, n):
    with ThreadPoolExecutor(n) as ex:
        return list(ex.map(lambda _: fn(), range(n)))


def test_concurrent_checkout_same_cart_creates_one_order(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=5)
    add(client, buyer, p, 5)
    rs = _parallel(lambda: checkout(client, buyer), 8)
    codes = sorted(r.status_code for r in rs)
    assert codes.count(201) == 1, codes
    assert all(c in (400, 409) for c in codes if c != 201), codes
    loser = next(r for r in rs if r.status_code != 201)
    assert loser.json()["detail"]
    assert orders_count(sql, p["id"]) == 1
    oid = next(r for r in rs if r.status_code == 201).json()["orders"][0]["id"]
    assert sql("SELECT count(*) FROM conversations WHERE order_id=?", (oid,))[0][0] == 1
    assert sql("SELECT count(*) FROM notifications WHERE reference_id=? AND notification_type='NEW_ORDER'", (oid,))[0][0] == 1
    assert cart_count(sql, [p["id"]]) == 0
    assert stock(sql, p["id"]) == (5.0, 0.0)
    # Retrying after success creates nothing new.
    retry = checkout(client, buyer)
    assert retry.status_code == 400 and "empty" in retry.json()["detail"].lower()
    assert orders_count(sql, p["id"]) == 1


def test_concurrent_checkout_multi_seller_same_cart(client, sql, buyer, seller):
    s2 = {"h": _register(client, "SELLER")}
    client.post("/sellers/profile", headers=s2["h"], json={"business_name": "Second " + uuid.uuid4().hex[:5]})
    s2["category_id"] = client.post("/categories", headers=s2["h"], json={"domain_id": 1, "name": "C" + uuid.uuid4().hex[:6]}).json()["id"]
    a, b = make_product(client, seller), make_product(client, s2)
    add(client, buyer, a, 1); add(client, buyer, b, 2)
    rs = _parallel(lambda: checkout(client, buyer), 6)
    assert sorted(r.status_code for r in rs).count(201) == 1
    assert orders_count(sql, a["id"]) == 1 and orders_count(sql, b["id"]) == 1
    win = next(r for r in rs if r.status_code == 201).json()["orders"]
    assert len(win) == 2
    for o in win:
        assert sql("SELECT count(*) FROM conversations WHERE order_id=?", (o["id"],))[0][0] == 1
        assert sql("SELECT count(*) FROM notifications WHERE reference_id=? AND notification_type='NEW_ORDER'", (o["id"],))[0][0] == 1


def test_different_buyers_check_out_independently(client, sql, seller):
    p = make_product(client, seller, available_stock=None)
    buyers = [_new_buyer(client) for _ in range(4)]
    for b in buyers:
        add(client, b, p, 1)
    with ThreadPoolExecutor(4) as ex:
        rs = list(ex.map(lambda b: checkout(client, b), buyers))
    assert [r.status_code for r in rs] == [201] * 4
    assert orders_count(sql, p["id"]) == 4


def test_rejected_checkout_leaves_cart_intact_even_concurrently(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=5)
    add(client, buyer, p, 4)
    client.patch(f"/products/{p['id']}", headers=seller["h"], json={"stock_adjustment": -3})  # now 2
    rs = _parallel(lambda: checkout(client, buyer), 6)
    assert all(r.status_code == 400 for r in rs)
    assert orders_count(sql, p["id"]) == 0
    assert cart_count(sql, [p["id"]]) == 1


def test_cart_changed_after_validation_is_not_consumed_stale(client, sql, buyer, seller):
    """claim_cart_items refuses rows whose quantity changed since they were read."""
    import asyncio

    from app.database.connection import SessionLocal
    from app.modules.orders import repository

    p = make_product(client, seller)
    add(client, buyer, p, 2)
    row = sql("SELECT id, cart_id, quantity FROM cart_items WHERE product_id=?", (p["id"],))[0]

    async def go():
        async with SessionLocal() as db:
            stale = await repository.claim_cart_items(db, row[1], [(row[0], row[2] + 1)])
            await db.rollback()
            return stale

    assert asyncio.run(go()) is False
    assert cart_count(sql, [p["id"]]) == 1


def test_lock_contention_returns_retryable_503_and_keeps_cart(client, sql, buyer, seller, monkeypatch):
    from sqlalchemy.exc import OperationalError

    from app.modules.orders import repository

    p = make_product(client, seller)
    add(client, buyer, p, 1)

    async def locked(*a, **k):
        raise OperationalError("DELETE ...", {}, Exception("database is locked"))

    monkeypatch.setattr(repository, "claim_cart_items", locked)
    r = checkout(client, buyer)
    assert r.status_code == 503 and r.headers["retry-after"] == "1"
    monkeypatch.undo()
    assert orders_count(sql, p["id"]) == 0 and cart_count(sql, [p["id"]]) == 1
    assert checkout(client, buyer).status_code == 201  # and a retry then succeeds
