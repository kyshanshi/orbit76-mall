"""Attacks the app has to withstand: injection, stored markup, paths, other people's data and missing headers."""
import io
import os
import re
import struct
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from app import app, new_order_no
from config import Config
from db import execute, query_all, query_one

FRONTEND = Path(Config.FRONTEND_DIR)
MARKUP = "<img src=x onerror=alert(1)>"
SHIPPING = {"shipping_name": "Alex", "shipping_phone": "+1-555-0101", "shipping_address": "27 Maple Hollow St"}
PUBLIC = {"/api/home", "/api/categories", "/api/products", "/api/products/<int:pid>", "/api/products/<int:pid>/manual",
          "/api/announcements", "/api/auth/register", "/api/auth/login", "/api/auth/logout", "/api/auth/me"}
ENDPOINTS = sorted((rule.rule, method) for rule in app.url_map.iter_rules() for method in rule.methods - {"HEAD", "OPTIONS"}
                   if rule.rule.startswith("/api/") and rule.rule not in PUBLIC)


def log_in(username, password):
    client = app.test_client()
    assert client.post("/api/auth/login", json={"username": username, "password": password}).status_code == 200
    return client


@pytest.fixture
def alex(database):
    return log_in("alex", "123456")


@pytest.fixture
def admin(database):
    return log_in("admin", "admin123")


# ---------------------------------------------------------------- SQL injection

def test_search_is_not_part_of_the_query(client):
    for attack in ("' OR '1'='1", "' OR 1=1 -- ", "zzz') OR 1=1 -- ", "zzz' UNION SELECT username, password_hash FROM users -- ",
                   "\\' OR 1=1 -- ", "zzz%' OR SLEEP(1) -- "):
        for field in ("q", "category"):
            reply = client.get("/api/products", query_string={field: attack})
            assert reply.status_code == 200 and reply.get_json()["data"] == [], attack


def test_only_known_sort_orders_are_used(client):
    normal = client.get("/api/products").get_json()["data"]
    for attack in ("price; DROP TABLE users", "(SELECT password_hash FROM users)", "p.price ASC"):
        assert client.get("/api/products", query_string={"sort": attack}).get_json()["data"] == normal != []


def test_quotes_do_not_help_to_log_in(client):
    for name in ("admin' -- ", "admin'#", "' OR role='admin' -- "):
        for sent in ({"username": name, "password": "x"}, {"username": "admin", "password": name}):
            assert client.post("/api/auth/login", json=sent).status_code == 401


def test_text_with_quotes_is_stored_as_it_is(alex):
    attack = "x', role='admin' -- "
    assert alex.put("/api/profile", json={"nickname": attack}).status_code == 200
    assert query_one("SELECT nickname, role FROM users WHERE username = 'alex'") == {"nickname": attack.strip(), "role": "user"}
    assert alex.get("/api/orders", query_string={"status": "' OR 1=1 -- "}).get_json()["data"] == []


# ---------------------------------------------------------------- Stored cross-site scripting

def test_markup_is_only_sent_as_json(alex):
    assert alex.put("/api/profile", json={"nickname": MARKUP[:20]}).status_code == 200
    assert alex.post("/api/products/1/reviews", json={"rating": 5, "content": MARKUP}).status_code == 200
    reply = alex.get("/api/products/1")
    assert MARKUP in [review["content"] for review in reply.get_json()["data"]["reviews"]]
    assert reply.content_type == "application/json" and reply.headers["X-Content-Type-Options"] == "nosniff"


def test_scripts_escape_all_text_they_put_into_a_page():
    fields = ("name|product_name|category_name|nickname|username|email|phone|address|avatar|image|badge|subtitle|description|title|content|note|"
              "shipping_name|shipping_phone|shipping_address|message|specs")
    unsafe = []
    for script in sorted(FRONTEND.glob("js/**/*.js")):
        for number, line in enumerate(script.read_text("utf-8").splitlines(), 1):
            if "document.title" not in line and re.search(rf"\$\{{\s*[\w.]+\.({fields})\s*(\|\|[^}}]*)?\}}", line):
                unsafe.append(f"{script.name}:{number}")
    assert unsafe == []


def test_pages_work_without_inline_scripts():
    pages = sorted(FRONTEND.glob("*.html"))
    assert len(pages) > 5
    for page in pages:
        html = page.read_text("utf-8")
        assert not re.search(r"<script(?![^>]*\bsrc=)|\son\w+\s*=|javascript:", html, re.I), page.name


# ---------------------------------------------------------------- Paths

OUTSIDE = ["..%2fbackend/config.py", "..%2f..%2fREADME.md", "..%5cbackend%5cconfig.py", "%2e%2e/backend/config.py", "js/..%2f..%2fbackend/config.py",
           Path(__file__).resolve().as_posix(), "%2f" + Path(__file__).resolve().as_posix(), "%5c%5chost.invalid%5cshare%5cfile", "%00", "index.html%00"]


@pytest.mark.parametrize("path", OUTSIDE)
def test_nothing_outside_the_site_is_served_or_even_looked_up(path, monkeypatch):
    looked_up = []
    real = os.path.isfile
    monkeypatch.setattr(os.path, "isfile", lambda name: looked_up.append(os.fspath(name)) or not name.startswith("\\\\") and real(name))
    client = app.test_client()
    missing = client.get("/no-such-page")
    reply = client.get(f"/{path}")
    assert (reply.status_code, reply.data) == (404, missing.data)     # The same page, whether the file exists or not
    assert all(os.path.abspath(name).startswith(os.path.abspath(FRONTEND) + os.sep) for name in looked_up)
    assert client.get(f"/uploads/{path}").status_code == 404


def test_pages_can_be_opened_with_and_without_their_extension():
    client = app.test_client()
    page = client.get("/cart.html")
    assert page.status_code == 200 and page.content_type.startswith("text/html")
    assert client.get("/cart").data == page.data == (FRONTEND / "cart.html").read_bytes()
    assert client.get("/js/common.js").content_type.startswith("text/javascript")


# ---------------------------------------------------------------- Other people's data

def url(rule):
    return re.sub(r"<int:\w+>", "1", rule)


@pytest.mark.parametrize("rule, method", ENDPOINTS)
def test_visitors_have_to_log_in(rule, method):  # Without a database: nothing may be read before the check
    assert app.test_client().open(url(rule), method=method, json={}).status_code == 401


def everything():
    return [query_all(f"SELECT * FROM {table} ORDER BY id") for table in ("users", "products", "orders", "announcements", "reviews", "cart_items")]


def test_members_cannot_use_the_admin_console(alex):
    before = everything()
    rules = [e for e in ENDPOINTS if "/admin/" in e[0]]
    assert len(rules) >= 5
    for rule, method in rules:
        assert alex.open(url(rule), method=method, json={"price": 1, "stock": 1, "title": "x", "content": "x"}).status_code == 403, rule
    assert everything() == before


def test_orders_of_others_look_like_missing_ones(alex):
    missing = alex.get("/api/orders/999999")
    for order in (2, 3):
        reply = alex.get(f"/api/orders/{order}")
        assert (reply.status_code, reply.get_json()) == (404, missing.get_json())
        for action in ("confirm", "cancel"):
            assert alex.post(f"/api/orders/{order}/{action}").status_code == 404
    assert [row["status"] for row in query_all("SELECT status FROM orders ORDER BY id")] == ["Completed", "Shipped", "Paid"]
    assert {order["user_id"] for order in alex.get("/api/orders").get_json()["data"]} == {2}


def test_nobody_can_give_themselves_more_rights_or_money(client, alex):
    extra = {"role": "admin", "balance": 1_000_000, "id": 1, "avatar": "http://example.com/x", "password_hash": "x"}
    new = {"username": "casey", "password": "Casey-first-1", "nickname": "Casey", "email": "casey@example.com", **extra}
    assert client.post("/api/auth/register", json=new).status_code == 200
    assert alex.put("/api/profile", json={"nickname": "Alex", **extra}).status_code == 200
    assert query_one("SELECT COUNT(*) AS n FROM users WHERE role = 'admin'")["n"] == 1
    assert query_one("SELECT balance FROM users WHERE username = 'alex'")["balance"] == 8500
    assert query_one("SELECT balance FROM users WHERE username = 'casey'")["balance"] < 1_000_000
    assert query_one("SELECT COUNT(*) AS n FROM users WHERE avatar LIKE 'http%%' OR password_hash = 'x'")["n"] == 0


def test_the_price_comes_from_the_shop(alex):
    order = {**SHIPPING, "total": 1, "buy_now": {"product_id": 1, "quantity": 1, "price": 1, "unit_price": 1}}
    price = query_one("SELECT price FROM products WHERE id = 1")["price"]
    assert alex.post("/api/orders", json=order).status_code == 200
    assert query_one("SELECT balance FROM users WHERE username = 'alex'")["balance"] == 8500 - price


# ---------------------------------------------------------------- Requests from other sites

WRITES = sorted((rule.rule, method) for rule in app.url_map.iter_rules() for method in rule.methods - {"GET", "HEAD", "OPTIONS"})


@pytest.mark.parametrize("headers", [
    {"Sec-Fetch-Site": "cross-site", "Origin": "https://example.com"}, {"Sec-Fetch-Site": "same-site", "Origin": "http://localhost:3000"},
    {"Origin": "https://example.com"}, {"Origin": "http://localhost:3000"}, {"Origin": "null"},
], ids=lambda headers: " ".join(headers.values()))
def test_other_sites_cannot_change_anything(admin, headers):
    before = everything()
    assert len(WRITES) > 10
    for rule, method in WRITES:
        sent = {"product_id": 1, "quantity": 1, "price": 1, "stock": 1, "title": "x", "content": "a new text", "nickname": "x"}
        assert admin.open(url(rule), method=method, json=sent, headers=headers).status_code == 403, rule
    assert everything() == before and admin.get("/api/cart", headers=headers).status_code == 200


@pytest.mark.parametrize("headers", [{"Sec-Fetch-Site": "same-origin", "Origin": "http://localhost"}, {"Origin": "http://localhost"}, {}])
def test_the_shop_itself_and_programs_can(alex, headers):
    assert alex.post("/api/cart", json={"product_id": 1, "quantity": 1}, headers=headers).status_code == 200


# ---------------------------------------------------------------- Sessions

def test_a_new_password_ends_the_other_sessions(alex):
    other, someone_else = log_in("alex", "123456"), log_in("emily", "emily2026")
    assert other.get("/api/orders").status_code == 200
    assert alex.post("/api/profile/password", json={"old_password": "123456", "new_password": "Changed-1"}).status_code == 200
    assert [c.get("/api/orders").status_code for c in (alex, other, someone_else)] == [200, 401, 200]
    assert other.get("/api/auth/me").get_json()["data"] == {"user": None, "cart_count": 0}


def test_a_session_does_not_contain_the_hash(alex):
    stored = query_one("SELECT password_hash FROM users WHERE username = 'alex'")["password_hash"]
    with alex.session_transaction() as session:
        assert set(session) == {"uid", "seal"} and session["seal"] not in stored
        session["seal"] = "0" * 32
    assert alex.get("/api/orders").status_code == 401
    with alex.session_transaction() as session:
        del session["seal"]     # As in a session from before this check existed
    assert alex.get("/api/orders").status_code == 401


# ---------------------------------------------------------------- Uploads

def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


PNG = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"\0\0")) + chunk(b"IEND", b"")
GIF = b"GIF89a\1\0\1\0\x80\0\0\0\0\0\xff\xff\xff,\0\0\0\0\1\0\1\0\0\2\2D\1\0;"
JPG = b"\xff\xd8\xff\xe0\0\x10JFIF\0\1\1\0\0\1\0\1\0\0\xff\xd9"     # Only the frame of a file, which is all the app looks at
WEBP = b"RIFF" + struct.pack("<I", 20) + b"WEBPVP8 " + bytes(12)
PAGE = b"<!doctype html><script>alert(1)</script>"


@pytest.fixture
def uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(Config, "UPLOAD_DIR", str(tmp_path))
    return tmp_path


def upload(client, name, data):
    return client.post("/api/profile/avatar", data={"avatar": (io.BytesIO(data), name)}, content_type="multipart/form-data")


def test_images_can_be_uploaded_whatever_they_are_called(alex, uploads):
    for name, data, kind in (("me.png", PNG, "png"), ("me.png", JPG, "jpeg"), ("me.html", GIF, "gif"), ("me", WEBP, "webp")):
        avatar = upload(alex, name, data).get_json()["data"]["avatar"]
        reply = alex.get(avatar)
        assert reply.data == data and reply.content_type == f"image/{kind}"
        reply.close()      # Windows does not delete a file that is still open
        assert alex.get("/api/auth/me").get_json()["data"]["user"]["avatar"] == avatar
        assert [file.name for file in uploads.iterdir()] == [avatar.rsplit("/", 1)[1]]       # The old one is gone


def test_other_files_cannot_be_uploaded(alex, uploads):
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>'
    for name, data in (("me.png", PAGE), ("me.svg", svg), ("me.png", svg), ("me.png", b""), ("me.png", PNG[:40]), ("me.png", PNG[:8] + PAGE),
                       ("me.webp", b"RIFF\xff\xff\0\0WEBPVP8 " + PAGE), ("../me.png", PAGE)):
        reply = upload(alex, name, data)
        assert reply.status_code == 400 and reply.get_json()["message"], data
    assert list(uploads.iterdir()) == []
    assert upload(alex, "me.png", PNG + bytes(5 * 1024 * 1024)).status_code == 413


# ---------------------------------------------------------------- Many requests at once

def at_once(count, send):
    with ThreadPoolExecutor(count) as pool:
        return sorted(reply.status_code for reply in pool.map(lambda _: send(), range(count)))


def test_money_and_stock_cannot_be_spent_twice(database):
    execute("UPDATE products SET price = 100, stock = 3 WHERE id = 1")
    execute("UPDATE users SET balance = 250 WHERE username = 'alex'")
    clients = iter([log_in("alex", "123456") for _ in range(6)])
    order = {**SHIPPING, "buy_now": {"product_id": 1, "quantity": 1}}
    assert at_once(6, lambda: next(clients).post("/api/orders", json=order)) == [200, 200, 402, 402, 402, 402]
    assert query_one("SELECT balance FROM users WHERE username = 'alex'")["balance"] == 50
    assert query_one("SELECT stock FROM products WHERE id = 1")["stock"] == 1


def test_orders_in_the_same_second_get_different_numbers():
    numbers = {new_order_no() for _ in range(50)}
    assert len(numbers) == 50 and all(re.fullmatch(r"NM\d{22}", number) for number in numbers)


def test_an_order_is_refunded_once(alex):
    order = alex.post("/api/orders", json={**SHIPPING, "buy_now": {"product_id": 1, "quantity": 1}}).get_json()["data"]["order_id"]
    clients = iter([log_in("alex", "123456") for _ in range(6)])
    assert at_once(6, lambda: next(clients).post(f"/api/orders/{order}/cancel")).count(200) == 1
    assert query_one("SELECT balance FROM users WHERE username = 'alex'")["balance"] == 8500


def test_no_refund_is_promised_for_an_order_that_has_just_shipped(alex, monkeypatch):
    order = alex.post("/api/orders", json={**SHIPPING, "buy_now": {"product_id": 1, "quantity": 1}}).get_json()["data"]["order_id"]
    paid = query_one("SELECT * FROM orders WHERE id = %s", (order,))
    balance = query_one("SELECT balance FROM users WHERE username = 'alex'")
    monkeypatch.setattr("app.load_order_for", lambda user, oid: paid)  # Looked up right before the order was shipped
    execute("UPDATE orders SET status = 'Shipped' WHERE id = %s", (order,))
    reply = alex.post(f"/api/orders/{order}/cancel")
    assert reply.status_code == 409 and "refund" not in reply.get_json()["message"].lower()
    assert query_one("SELECT status FROM orders WHERE id = %s", (order,))["status"] == "Shipped"
    assert query_one("SELECT balance FROM users WHERE username = 'alex'") == balance


# ---------------------------------------------------------------- Headers and cookies

def test_every_answer_carries_the_security_headers(client):
    for path, status in (("/", 200), ("/js/common.js", 200), ("/api/products", 200), ("/api/cart", 401), ("/no-such-page", 404),
                         ("/uploads/no-such-file.png", 404), ("/api/no-such-thing", 404)):
        reply = client.get(path)
        policy = dict(part.split(" ", 1) for part in reply.headers["Content-Security-Policy"].split("; "))
        assert reply.status_code == status
        assert policy["script-src"] == policy["default-src"] == "'self'" and policy["frame-ancestors"] == policy["object-src"] == "'none'"
        assert reply.headers["X-Content-Type-Options"] == "nosniff" and reply.headers["X-Frame-Options"] == "DENY"
        assert reply.headers["Referrer-Policy"] == "same-origin"


def test_scripts_and_other_sites_cannot_use_the_session_cookie(client):
    reply = client.post("/api/auth/login", json={"username": "alex", "password": "123456"})
    cookie = reply.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie
    assert "Access-Control-Allow-Origin" not in reply.headers


def test_errors_do_not_show_how_the_app_works(client, monkeypatch):
    monkeypatch.setitem(app.config, "PROPAGATE_EXCEPTIONS", False)
    monkeypatch.setattr("app.query_all", lambda *args: 1 / 0)
    reply = client.get("/api/categories")
    assert reply.status_code == 500
    assert not re.search(r"ZeroDivision|Traceback|\.py|SELECT", reply.get_data(as_text=True))
