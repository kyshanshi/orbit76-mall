"""Requests a browser would not send: too many of them, broken text, wrong types and values that are too long."""
import json
from concurrent.futures import ThreadPoolExecutor

import pymysql
import pytest
from app import app
from config import Config
from db import execute, query_one
from limits import Limiter

HALF = "\ud83d"  # One half of an emoji, sent as \ud83d in the JSON body
ROCKET = "\U0001f680"
CASEY = {"username": "casey", "password": "Casey-first-1", "nickname": "Casey", "email": "casey@example.com"}
SHIPPING = {"shipping_name": "Alex", "shipping_phone": "+1-555-0101", "shipping_address": "27 Maple Hollow St"}


def as_json(data):  # The test client itself cannot send half an emoji
    return {"data": json.dumps(data), "content_type": "application/json"}


def log_in(username, password, address="10.0.0.1"):
    return app.test_client().post("/api/auth/login", **as_json({"username": username, "password": password}),
                                  environ_base={"REMOTE_ADDR": address})


@pytest.fixture
def alex(client):
    assert client.post("/api/auth/login", json={"username": "alex", "password": "123456"}).status_code == 200
    return client


@pytest.fixture
def admin(client):
    assert client.post("/api/auth/login", json={"username": "admin", "password": "admin123"}).status_code == 200
    return client


def assert_refused(reply, status=400):
    assert reply.status_code == status, reply.get_data(as_text=True)[:200]
    assert reply.get_json()["ok"] is False and reply.get_json()["message"]


# ---------------------------------------------------------------- Too many attempts

def test_guessing_a_password_is_stopped(database):
    assert [log_in("alex", f"guess-{n}").status_code for n in range(7)] == [401] * 5 + [429] * 2
    blocked = log_in("alex", "123456")  # Not even the right password helps now
    assert_refused(blocked, 429)
    assert 0 < int(blocked.headers["Retry-After"]) <= 300


def test_other_spellings_of_a_name_count_as_the_same_account(database):
    names = ["alex", "ALEX", "Alex", " alex ", "aLEX"]
    assert [log_in(name, "guess").status_code for name in names] == [401] * 5
    assert log_in("alEx", "guess").status_code == 429
    assert log_in("\uff41lex", "123456").status_code == 401  # A full-width letter, which MySQL takes for a normal one


def test_only_the_guesser_is_stopped(database):
    for n in range(6):
        log_in("alex", f"guess-{n}")
    assert log_in("alex", "123456", "10.0.0.2").status_code == 200
    assert log_in("emily", "emily2026").status_code == 200


def test_trying_many_accounts_is_stopped(database):
    replies = [log_in(f"user{n}", "123456").status_code for n in range(35)]
    assert replies == [401] * 30 + [429] * 5


def test_logging_in_starts_the_count_again(database):
    for _ in range(3):
        assert [log_in("alex", "guess").status_code for _ in range(4)] == [401] * 4
        assert log_in("alex", "123456").status_code == 200


def test_the_block_ends(database, monkeypatch):
    import limits
    now = [1000.0]
    monkeypatch.setattr(limits.time, "monotonic", lambda: now[0])
    for n in range(6):
        log_in("alex", f"guess-{n}")
    assert log_in("alex", "123456").status_code == 429
    now[0] += 301
    assert log_in("alex", "123456").status_code == 200


def test_many_requests_at_once_do_not_slip_through():
    limiter = Limiter(5, 60)
    with ThreadPoolExecutor(32) as pool:
        assert list(pool.map(limiter.wait, ["alex"] * 200)).count(0) == 5


def test_signing_up_again_and_again_is_stopped(database):
    def sign_up(n):
        return app.test_client().post("/api/auth/register", json={**CASEY, "username": f"casey{n}"}).status_code
    replies = [sign_up(n) for n in range(22)]
    assert replies == [200] * 20 + [429] * 2


def test_guessing_the_current_password_is_stopped(alex):
    def change(old):
        return alex.post("/api/profile/password", json={"old_password": old, "new_password": "Alex-new-8"}).status_code
    assert [change(f"guess-{n}") for n in range(6)] == [400] * 5 + [429]
    assert change("123456") == 429


# ---------------------------------------------------------------- Text that is not valid

def test_half_an_emoji_gets_the_same_answer_for_every_account(database):
    known, unknown = log_in("alex", HALF), log_in("nobody", HALF)
    assert_refused(known)
    assert known.get_json() == unknown.get_json() and unknown.status_code == 400


@pytest.mark.parametrize("field", ["username", "password", "nickname", "email", "phone"])
def test_half_an_emoji_in_a_sign_up_is_refused(client, field):
    assert_refused(client.post("/api/auth/register", **as_json({**CASEY, field: "abcdef" + HALF})))
    assert not query_one("SELECT id FROM users WHERE username = 'casey'")


def test_half_an_emoji_elsewhere_is_refused(alex):
    for old, new in (("123456", "abcdef" + HALF), (HALF, "abcdef")):
        assert_refused(alex.post("/api/profile/password", **as_json({"old_password": old, "new_password": new})))
    assert_refused(alex.put("/api/profile", **as_json({"nickname": HALF})))
    assert_refused(alex.post("/api/products/1/reviews", **as_json({"content": "Nice one " + HALF})))
    assert_refused(alex.post("/api/orders", **as_json({**SHIPPING, "buy_now": {"product_id": HALF}})))
    assert log_in("alex", "123456").status_code == 200


def test_complete_emoji_still_work(client):
    password = "abcdef" + ROCKET
    assert client.post("/api/auth/register", json={**CASEY, "password": password, "nickname": ROCKET}).status_code == 200
    assert log_in("casey", password).status_code == 200
    assert log_in("casey", "abcdef").status_code == 401
    assert client.get("/api/auth/me").get_json()["data"]["user"]["nickname"] == ROCKET


def test_an_unknown_name_takes_as_much_work_as_a_known_one(database, monkeypatch):
    import app as shop
    checked = []
    check = shop.check_password_hash
    monkeypatch.setattr(shop, "check_password_hash", lambda *args: checked.append(args) or check(*args))
    assert log_in("nobody", "guess").status_code == log_in("alex", "guess").status_code == 401
    assert len(checked) == 2


# ---------------------------------------------------------------- Types and lengths

@pytest.mark.parametrize("sent", ["[1]", '"text"', "7", "null", "{broken", "", "[" * 100_000],
                         ids=["list", "text", "number", "null", "broken", "empty", "nested"])
def test_a_body_that_is_not_an_object_is_refused(client, sent):
    for path in ("/api/auth/login", "/api/auth/register"):
        assert_refused(client.post(path, data=sent, content_type="application/json"))


@pytest.mark.parametrize("change", [
    {"username": ["casey"]}, {"password": 12345678}, {"password": {"a": 1}}, {"nickname": True}, {"email": ["a@b.c"]},
    {"password": "x" * 257}, {"nickname": "x" * 21}, {"email": "x" * 120 + "@example.com"}, {"phone": "5" * 40},
], ids=str)
def test_sign_up_fields_are_checked(client, change):
    assert_refused(client.post("/api/auth/register", json={**CASEY, **change}))


@pytest.mark.parametrize("change", [{"nickname": ""}, {"nickname": 5}, {"email": "x" * 120 + "@example.com"},
                                    {"address": "x" * 201}, {"address": ["a"]}], ids=lambda c: str(c)[:30])
def test_profile_fields_are_checked(alex, change):
    assert_refused(alex.put("/api/profile", json=change))


@pytest.mark.parametrize("change", [
    {"shipping_name": "x" * 65}, {"shipping_name": ["Alex"]}, {"shipping_address": "x" * 201}, {"note": "x" * 201},
    {"note": {"a": 1}}, {"buy_now": "1"}, {"buy_now": [1]}, {"buy_now": {"product_id": 1, "quantity": 100}},
    {"buy_now": {"product_id": 1, "quantity": float("inf")}},
], ids=lambda c: str(c)[:40])
def test_order_fields_are_checked(alex, change):
    before = query_one("SELECT COUNT(*) AS orders, (SELECT stock FROM products WHERE id = 1) AS stock FROM orders")
    assert_refused(alex.post("/api/orders", json={**SHIPPING, "buy_now": {"product_id": 1, "quantity": 1}, **change}))
    assert before == query_one("SELECT COUNT(*) AS orders, (SELECT stock FROM products WHERE id = 1) AS stock FROM orders")


def test_the_longest_values_allowed_are_accepted(alex):
    order = {"shipping_name": "x" * 64, "shipping_phone": "+1-555-0101", "shipping_address": "x" * 200, "note": "x" * 200,
             "buy_now": {"product_id": 2, "quantity": 1}}
    assert alex.post("/api/orders", json=order).status_code == 200
    assert alex.put("/api/profile", json={"nickname": "x" * 20, "address": "x" * 200}).status_code == 200


@pytest.mark.parametrize("change", [
    {"price": "NaN"}, {"price": "Infinity"}, {"price": "1e20"}, {"price": "0.001"}, {"price": None}, {"price": "-1"},
    {"stock": 10 ** 12}, {"stock": float("inf")}, {"stock": -1}, {"badge": "x" * 17}, {"badge": 5},
], ids=lambda c: str(c)[:30])
def test_product_fields_are_checked(admin, change):
    before = query_one("SELECT * FROM products WHERE id = 1")
    assert_refused(admin.put("/api/admin/products/1", json={"price": "19.99", "stock": 5, "badge": "Hot", **change}))
    assert before == query_one("SELECT * FROM products WHERE id = 1")


def test_a_product_can_still_be_changed(admin):
    assert admin.put("/api/admin/products/1", json={"price": "19.99", "stock": "5", "badge": "Hot"}).status_code == 200
    assert admin.put("/api/admin/products/999999", json={"price": "19.99", "stock": "5", "badge": "Hot"}).status_code == 404
    product = query_one("SELECT price, stock, badge FROM products WHERE id = 1")
    assert (str(product["price"]), product["stock"], product["badge"]) == ("19.99", 5, "Hot")


def test_announcement_fields_are_checked(admin):
    for change in ({"title": "x"}, {"title": ["ab"]}, {"content": ""}, {"content": "x" * 5001}):
        assert_refused(admin.post("/api/admin/announcements", json={"title": "Sale", "content": "Today", **change}))


def test_two_sign_ups_with_the_same_name_at_once(client, monkeypatch):
    import app as shop

    def taken(*args):  # The name was free when it was looked up, and somebody else got it in the meantime
        raise pymysql.err.IntegrityError(1062, "Duplicate entry")
    monkeypatch.setattr(shop, "execute", taken)
    assert_refused(client.post("/api/auth/register", json=CASEY))


# ---------------------------------------------------------------- Manuals

def test_manuals_can_be_downloaded(client):
    for product in range(1, 13):
        reply = client.get(f"/api/products/{product}/manual")
        assert reply.status_code == 200 and "attachment" in reply.headers["Content-Disposition"] and reply.data


@pytest.mark.parametrize("name", ["../app.py", "..\\app.py", "../files/manual_general.txt", "/etc/passwd", "C:\\Windows\\win.ini",
                                  "manual_missing.txt", "manual_general.txt/../../app.py", "notes.txt", "manual_general.txt\n", ""])
def test_nothing_but_manuals_can_be_downloaded(client, name, tmp_path, monkeypatch):
    folder = tmp_path / "files"
    folder.mkdir()
    for file in (tmp_path / "app.py", folder / "notes.txt", folder / "manual_general.txt"):
        file.write_text("content")
    monkeypatch.setattr(Config, "FILES_DIR", str(folder))
    execute("UPDATE products SET manual_file = %s WHERE id = 1", (name,))
    assert_refused(client.get("/api/products/1/manual"), 404)
