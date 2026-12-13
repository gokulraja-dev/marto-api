"""Order status transitions are conditional: concurrent operations cannot both win."""

# The imported `buyer`/`seller` pytest fixtures are intentionally re-bound as test
# parameters, which is how pytest injects them; ruff reports that as F811.
# ruff: noqa: F811

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy.exc import OperationalError

# Fixtures and helpers shared with the checkout tests.
from test_checkout_stock import add, buyer, checkout, make_product, seller, stock  # noqa: F401

from app.modules.orders import repository


def demand(sql, pid):
    """Stock that live (reserving) orders legitimately hold."""
    return sql(
        "SELECT coalesce(sum(i.quantity), 0) FROM order_items i JOIN orders o ON o.id = i.order_id "
        "WHERE i.product_id = ? AND o.status IN ('ACCEPTED', 'DISPATCHED', 'DELIVERED')",
        (pid,),
    )[0][0]


def status_of(sql, oid):
    return sql("SELECT status FROM orders WHERE id = ?", (oid,))[0][0]


def notif_count(sql, oid, kind):
    return sql(
        "SELECT count(*) FROM notifications WHERE reference_id = ? AND notification_type = ?",
        (oid, kind),
    )[0][0]


def new_order(client, buyer, seller, product, qty, steps=()):
    add(client, buyer, product, qty)
    oid = checkout(client, buyer).json()["orders"][0]["id"]
    for step in steps:
        assert client.patch(f"/orders/seller/{oid}/{step}", headers=seller["h"]).status_code == 200
    return oid


def slow(monkeypatch, name, delay=0.6, first_only=False):
    """Delay a repository read so the order can change between the check and the write."""
    original = getattr(repository, name)
    calls = {"n": 0}

    async def wrapped(*args, **kwargs):
        result = await original(*args, **kwargs)
        index = calls["n"]
        calls["n"] += 1
        if not first_only or index == 0:
            await asyncio.sleep(delay)
        return result

    monkeypatch.setattr(repository, name, wrapped)


def race(first, second, gap=0.25):
    """Start `first`, then `second` shortly after, while `first` is still mid-request."""
    with ThreadPoolExecutor(2) as ex:
        f = ex.submit(first)
        time.sleep(gap)
        g = ex.submit(second)
        return f.result(), g.result()


def cancel(client, buyer, oid):
    return lambda: client.patch(f"/orders/buyer/{oid}/cancel", headers=buyer["h"])


def seller_act(client, seller, oid, action):
    return lambda: client.patch(f"/orders/seller/{oid}/{action}", headers=seller["h"])


# ── Concurrent cancellation ────────────────────────────────────────────────────


@pytest.mark.parametrize("deterministic", [True, False])
def test_concurrent_cancel_releases_once_and_spares_sibling(client, sql, buyer, seller, monkeypatch, deterministic):
    p = make_product(client, seller, available_stock=100)
    first = new_order(client, buyer, seller, p, 4, ("accept",))
    sibling = new_order(client, buyer, seller, p, 4, ("accept",))
    assert stock(sql, p["id"]) == (100.0, 8.0)
    if deterministic:
        slow(monkeypatch, "get_buyer_order", delay=0.5)  # all 8 read ACCEPTED before any writes
    with ThreadPoolExecutor(8) as ex:
        rs = list(ex.map(lambda _: cancel(client, buyer, first)(), range(8)))
    codes = sorted(r.status_code for r in rs)
    assert codes.count(200) == 1, codes
    assert all(c in (400, 409) for c in codes if c != 200), codes
    assert status_of(sql, first) == "CANCELLED"
    assert stock(sql, p["id"]) == (100.0, 4.0)  # released once; sibling's 4 untouched
    assert status_of(sql, sibling) == "ACCEPTED"
    assert demand(sql, p["id"]) == 4.0
    assert notif_count(sql, first, "ORDER_CANCELLED") == 1  # side effects not duplicated


# ── Cancel versus accept (REQUESTED) ───────────────────────────────────────────


def test_cancel_loses_to_accept(client, sql, buyer, seller, monkeypatch):
    p = make_product(client, seller, available_stock=50)
    oid = new_order(client, buyer, seller, p, 3)
    slow(monkeypatch, "get_buyer_order", first_only=True)  # cancel read REQUESTED, then accept lands
    c, a = race(cancel(client, buyer, oid), seller_act(client, seller, oid, "accept"))
    assert (c.status_code, a.status_code) == (409, 200), (c.text, a.text)
    assert status_of(sql, oid) == "ACCEPTED"
    assert stock(sql, p["id"]) == (50.0, 3.0)  # reservation intact


def test_accept_loses_to_cancel_and_leaves_no_reservation(client, sql, buyer, seller, monkeypatch):
    p = make_product(client, seller, available_stock=50)
    oid = new_order(client, buyer, seller, p, 3)
    slow(monkeypatch, "get_seller_order", first_only=True)  # accept read REQUESTED, then cancel lands
    a, c = race(seller_act(client, seller, oid, "accept"), cancel(client, buyer, oid))
    assert (a.status_code, c.status_code) == (409, 200), (a.text, c.text)
    assert status_of(sql, oid) == "CANCELLED"
    assert stock(sql, p["id"]) == (50.0, 0.0)  # no reservation survives a cancelled order
    assert demand(sql, p["id"]) == 0.0


# ── Cancel versus dispatch (ACCEPTED) ──────────────────────────────────────────


def test_cancel_loses_to_dispatch(client, sql, buyer, seller, monkeypatch):
    p = make_product(client, seller, available_stock=50)
    oid = new_order(client, buyer, seller, p, 3, ("accept",))
    slow(monkeypatch, "get_buyer_order", first_only=True)
    c, d = race(cancel(client, buyer, oid), seller_act(client, seller, oid, "dispatch"))
    assert (c.status_code, d.status_code) == (409, 200), (c.text, d.text)
    assert status_of(sql, oid) == "DISPATCHED"
    assert stock(sql, p["id"]) == (50.0, 3.0)  # reservation intact, nothing released


def test_dispatch_loses_to_cancel_and_seller_is_not_told_it_succeeded(client, sql, buyer, seller, monkeypatch):
    p = make_product(client, seller, available_stock=50)
    oid = new_order(client, buyer, seller, p, 3, ("accept",))
    slow(monkeypatch, "get_seller_order", first_only=True)
    d, c = race(seller_act(client, seller, oid, "dispatch"), cancel(client, buyer, oid))
    assert (d.status_code, c.status_code) == (409, 200), (d.text, c.text)
    assert status_of(sql, oid) == "CANCELLED"
    assert stock(sql, p["id"]) == (50.0, 0.0)  # released exactly once
    assert notif_count(sql, oid, "ORDER_DISPATCHED") == 0  # buyer was never told "dispatched"


# ── Reject versus accept, and concurrent rejection ─────────────────────────────


def test_reject_loses_to_accept(client, sql, buyer, seller, monkeypatch):
    p = make_product(client, seller, available_stock=50)
    oid = new_order(client, buyer, seller, p, 2)
    slow(monkeypatch, "get_seller_order", first_only=True)
    r, a = race(seller_act(client, seller, oid, "reject"), seller_act(client, seller, oid, "accept"))
    assert (r.status_code, a.status_code) == (409, 200), (r.text, a.text)
    assert status_of(sql, oid) == "ACCEPTED"
    assert stock(sql, p["id"]) == (50.0, 2.0)
    assert notif_count(sql, oid, "ORDER_REJECTED") == 0


def test_accept_loses_to_reject_and_rejected_order_holds_no_reservation(client, sql, buyer, seller, monkeypatch):
    p = make_product(client, seller, available_stock=50)
    oid = new_order(client, buyer, seller, p, 2)
    slow(monkeypatch, "get_seller_order", first_only=True)
    a, r = race(seller_act(client, seller, oid, "accept"), seller_act(client, seller, oid, "reject"))
    assert (a.status_code, r.status_code) == (409, 200), (a.text, r.text)
    assert status_of(sql, oid) == "REJECTED"
    assert stock(sql, p["id"]) == (50.0, 0.0)
    assert notif_count(sql, oid, "ORDER_ACCEPTED") == 0


def test_concurrent_reject_has_one_winner_and_does_not_touch_sibling(client, sql, buyer, seller, monkeypatch):
    p = make_product(client, seller, available_stock=50)
    sibling = new_order(client, buyer, seller, p, 5, ("accept",))
    oid = new_order(client, buyer, seller, p, 2)
    slow(monkeypatch, "get_seller_order", delay=0.5)
    with ThreadPoolExecutor(8) as ex:
        rs = list(ex.map(lambda _: seller_act(client, seller, oid, "reject")(), range(8)))
    codes = sorted(r.status_code for r in rs)
    assert codes.count(200) == 1 and all(c in (400, 409) for c in codes if c != 200), codes
    assert status_of(sql, oid) == "REJECTED"
    assert notif_count(sql, oid, "ORDER_REJECTED") == 1
    assert stock(sql, p["id"]) == (50.0, 5.0) and status_of(sql, sibling) == "ACCEPTED"


# ── Other transitions stay consistent ──────────────────────────────────────────


def test_cancel_requested_releases_nothing(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=50)
    sibling = new_order(client, buyer, seller, p, 5, ("accept",))
    oid = new_order(client, buyer, seller, p, 2)
    assert client.patch(f"/orders/buyer/{oid}/cancel", headers=buyer["h"]).status_code == 200
    assert stock(sql, p["id"]) == (50.0, 5.0) and status_of(sql, sibling) == "ACCEPTED"


def test_null_stock_cancel_and_reject_keep_untracked_behaviour(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=None)
    a = new_order(client, buyer, seller, p, 2, ("accept",))
    b = new_order(client, buyer, seller, p, 2)
    assert client.patch(f"/orders/buyer/{a}/cancel", headers=buyer["h"]).status_code == 200
    assert client.patch(f"/orders/seller/{b}/reject", headers=seller["h"]).status_code == 200
    assert stock(sql, p["id"]) == (None, 0.0)


def test_dispatch_and_delivered_still_one_winner(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=50)
    oid = new_order(client, buyer, seller, p, 2, ("accept",))
    with ThreadPoolExecutor(6) as ex:
        rs = list(ex.map(lambda _: seller_act(client, seller, oid, "dispatch")(), range(6)))
    assert sorted(r.status_code for r in rs).count(200) == 1
    assert status_of(sql, oid) == "DISPATCHED" and stock(sql, p["id"]) == (50.0, 2.0)


# ── Failure handling ───────────────────────────────────────────────────────────


def test_cancel_failure_to_release_rolls_back_the_status(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=50)
    oid = new_order(client, buyer, seller, p, 3, ("accept",))
    sql("UPDATE products SET reserved_stock = 0 WHERE id = ?", (p["id"],))  # reservation lost
    r = client.patch(f"/orders/buyer/{oid}/cancel", headers=buyer["h"])
    assert r.status_code == 409 and "Unable to release reserved stock" in r.json()["detail"]
    assert status_of(sql, oid) == "ACCEPTED"  # the conditional update was rolled back with it
    assert notif_count(sql, oid, "ORDER_CANCELLED") == 0


def test_accept_without_enough_stock_rolls_back_the_status(client, sql, buyer, seller):
    p = make_product(client, seller, available_stock=10)
    oid = new_order(client, buyer, seller, p, 6)
    client.patch(f"/products/{p['id']}", headers=seller["h"], json={"stock_adjustment": -8})  # stock 2
    r = client.patch(f"/orders/seller/{oid}/accept", headers=seller["h"])
    assert r.status_code == 400 and "Insufficient stock" in r.json()["detail"]
    assert status_of(sql, oid) == "REQUESTED"
    assert stock(sql, p["id"]) == (2.0, 0.0)
    assert notif_count(sql, oid, "ORDER_ACCEPTED") == 0


@pytest.mark.parametrize("who", ["buyer-cancel", "seller-reject", "seller-accept"])
def test_lock_contention_returns_retryable_503_and_changes_nothing(client, sql, buyer, seller, monkeypatch, who):
    p = make_product(client, seller, available_stock=50)
    oid = new_order(client, buyer, seller, p, 2)

    async def locked(*a, **k):
        raise OperationalError("UPDATE ...", {}, Exception("database is locked"))

    monkeypatch.setattr(repository, "transition_order_status", locked)
    call = {
        "buyer-cancel": cancel(client, buyer, oid),
        "seller-reject": seller_act(client, seller, oid, "reject"),
        "seller-accept": seller_act(client, seller, oid, "accept"),
    }[who]
    r = call()
    assert r.status_code == 503 and r.headers["retry-after"] == "1"
    assert "locked" not in r.text.lower()  # no database detail leaks
    monkeypatch.undo()
    assert status_of(sql, oid) == "REQUESTED" and stock(sql, p["id"]) == (50.0, 0.0)
