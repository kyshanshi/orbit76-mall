"""
ORBIT·76 General Store - Electronics E-Commerce Backend
Stack: Python Flask + PyMySQL + MySQL 8.0
Run: python app.py   Default URL: http://127.0.0.1:5000
"""
import contextlib  # Imports: stdlib, Flask, and project modules
import hmac
import json
import mimetypes
import os
import re
import secrets
import uuid
from datetime import datetime
from decimal import Decimal
from functools import wraps

import pymysql
from flask import Flask, Response, jsonify, request, send_file, send_from_directory, session
from flask.json.provider import DefaultJSONProvider
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import safe_join

from config import Config
from db import execute, get_connection, query_all, query_one
from limits import Limiter


class AppJSONProvider(DefaultJSONProvider):  # Custom JSON encoder: keep UTF-8, format decimals as numbers, datetimes as strings
    ensure_ascii = False
    sort_keys = False

    @staticmethod
    def default(o):
        if isinstance(o, Decimal):
            return float(o)
        if isinstance(o, datetime):
            return o.strftime("%Y-%m-%d %H:%M")
        return DefaultJSONProvider.default(o)


# On Windows these types come from the registry, which other programs can change. With nosniff a wrong type
# would make browsers refuse the site's scripts and styles, so set them explicitly
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/webp", ".webp")  # Python before 3.13 does not know it

app = Flask(__name__, static_folder=None)  # Init app: JSON provider, secret key, session cookie, 4MB upload limit
app.json_provider_class = AppJSONProvider
app.json = AppJSONProvider(app)
app.config["SECRET_KEY"] = Config.SECRET_KEY
app.config["SESSION_COOKIE_HTTPONLY"] = Config.SESSION_COOKIE_HTTPONLY
app.config["SESSION_COOKIE_SAMESITE"] = Config.SESSION_COOKIE_SAMESITE
app.config["SESSION_COOKIE_SECURE"] = Config.SESSION_COOKIE_SECURE
app.config["MAX_CONTENT_LENGTH"] = 4 * 1024 * 1024

os.makedirs(Config.UPLOAD_DIR, exist_ok=True)  # Ensure upload and manual directories exist
os.makedirs(Config.FILES_DIR, exist_ok=True)

USER_FIELDS = "id, username, nickname, email, phone, avatar, address, balance, role, created_at"  # Constants: query fields, validation regexes
PRODUCT_CARD_FIELDS = (
    "p.id, p.name, p.subtitle, p.price, p.original_price, p.stock, p.sales, "
    "p.image, p.rating, p.badge, p.featured, c.name AS category_name, c.slug AS category_slug"
)
AVATAR_RE = re.compile(r"/uploads/(avatar_[0-9a-z_]+\.[a-z]+)")
PHONE_RE = re.compile(r"^\+?[0-9][0-9 -]{5,17}[0-9]$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
MANUAL_RE = re.compile(r"manual_[a-z0-9]+\.txt")
MAX_PRICE = Decimal("99999999.99")  # The most the price column can hold
MAX_STOCK = 1_000_000
ACCOUNT_LIMIT = Limiter(5, 300)  # Wrong passwords for one account from one address
ADDRESS_LIMIT = Limiter(30, 300)  # Wrong passwords from one address
SIGN_UP_LIMIT = Limiter(20, 3600)  # Sign-ups from one address
UNKNOWN_USER_HASH = generate_password_hash(uuid.uuid4().hex)  # Checked for names that do not exist, which takes as long
SECURITY_HEADERS = {  # Added to every response
    "Content-Security-Policy": "; ".join([
        "default-src 'self'",
        "script-src 'self'",  # No inline scripts: injected markup cannot run code
        "style-src 'self' 'unsafe-inline'",  # The pages still use inline style attributes
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
}


def ok(data=None, message="ok"):  # Standard success response
    return jsonify({"ok": True, "message": message, "data": data})


def fail(message, status=400):  # Standard error response with status code
    return jsonify({"ok": False, "message": message}), status


class InvalidInput(Exception):  # Ends the request with status 400 and this message
    pass


def body():  # Parse JSON request body: always a dict, and all text in it can be stored
    try:
        data = request.get_json(silent=True)
        json.dumps(data, ensure_ascii=False).encode()
    except UnicodeEncodeError:  # Half an emoji, for example
        raise InvalidInput("The text contains characters that are not valid")
    except RecursionError:
        raise InvalidInput("Invalid request")
    return data if isinstance(data, dict) else {}


def text(data, field, label, longest, default=""):  # Read a text field, checking its type and length
    value = data.get(field)
    if value is None:
        value = default
    if not isinstance(value, str):
        raise InvalidInput(f"{label} must be text")
    if len(value) > longest:
        raise InvalidInput(f"{label} cannot exceed {longest} characters")
    return value


def to_int(value, default=0):  # Safe int conversion with fallback
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


def too_many(seconds):  # Error response for a limit that was reached
    minutes = -(-seconds // 60)
    resp, status = fail(f"Too many attempts. Please try again in {minutes} minute{'s' if minutes != 1 else ''}", 429)
    resp.headers["Retry-After"] = str(seconds)
    return resp, status


@app.before_request
def refuse_other_sites():  # Browsers tell where a request comes from. Other sites must not act for a logged-in user
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return None
    site, origin = request.headers.get("Sec-Fetch-Site"), request.headers.get("Origin")
    if site:
        allowed = site in ("same-origin", "none")
    else:  # Older browsers, or a page opened without HTTPS. Programs other than browsers send neither header
        allowed = not origin or origin.partition("://")[2] == request.host
    return None if allowed else fail("Requests from other sites are not allowed", 403)


def seal(password_hash):  # Ties a session to the password it was opened with. The secret key keeps it from telling anything about the hash
    return hmac.new(app.secret_key.encode(), password_hash.encode(), "sha256").hexdigest()[:32]


def open_session(uid, password_hash):
    session.clear()
    session["uid"] = uid
    session["seal"] = seal(password_hash)


def current_user():  # Look up logged-in user by session uid. Sessions end when the password changes
    uid = session.get("uid")
    if not uid:
        return None
    user = query_one(f"SELECT {USER_FIELDS}, password_hash FROM users WHERE id = %s", (uid,))
    if not user or not hmac.compare_digest(seal(user.pop("password_hash")), str(session.get("seal"))):
        return None
    return user


def login_required(func):  # Decorator: require login
    @wraps(func)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            return fail("Please log in first", 401)
        return func(user, *args, **kwargs)

    return wrapper


def admin_required(func):  # Decorator: require admin
    @wraps(func)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            return fail("Please log in first", 401)
        if user["role"] != "admin":
            return fail("Admin console access denied", 403)
        return func(user, *args, **kwargs)

    return wrapper


def parse_specs(product):  # Parse product specs into a dict
    specs = product.get("specs")
    if isinstance(specs, str):
        try:
            product["specs"] = json.loads(specs)
        except ValueError:
            product["specs"] = {}
    elif specs is None:
        product["specs"] = {}
    return product


def new_order_no():  # Generate order number, with enough random digits for many orders in the same second
    return "NM" + datetime.now().strftime("%Y%m%d%H%M%S") + f"{secrets.randbelow(10**8):08d}"


def attach_items(orders):  # Attach line items to orders
    if not orders:
        return orders
    ids = [o["id"] for o in orders]
    placeholders = ",".join(["%s"] * len(ids))
    rows = query_all(
        f"SELECT oi.*, p.image FROM order_items oi JOIN products p ON oi.product_id = p.id "
        f"WHERE oi.order_id IN ({placeholders}) ORDER BY oi.id",
        ids,
    )
    grouped = {}
    for row in rows:
        grouped.setdefault(row["order_id"], []).append(row)
    for order in orders:
        order["items"] = grouped.get(order["id"], [])
    return orders


# ---------------------------------------------------------------- Home / Products

@app.get("/api/home")
def api_home():  # Home data: categories, featured, best sellers, announcements
    categories = query_all("SELECT * FROM categories ORDER BY id")
    featured = query_all(
        f"SELECT {PRODUCT_CARD_FIELDS} FROM products p JOIN categories c ON p.category_id = c.id "
        "WHERE p.featured = 1 ORDER BY p.sales DESC LIMIT 8"
    )
    hot = query_all(
        f"SELECT {PRODUCT_CARD_FIELDS} FROM products p JOIN categories c ON p.category_id = c.id "
        "ORDER BY p.sales DESC LIMIT 4"
    )
    announcements = query_all("SELECT * FROM announcements ORDER BY created_at DESC, id DESC LIMIT 3")
    return ok({"categories": categories, "featured": featured, "hot": hot, "announcements": announcements})


@app.get("/api/categories")
def api_categories():  # Category list with product counts
    rows = query_all(
        "SELECT c.*, COUNT(p.id) AS product_count FROM categories c "
        "LEFT JOIN products p ON p.category_id = c.id GROUP BY c.id ORDER BY c.id"
    )
    return ok(rows)


@app.get("/api/products")
def api_products():  # Product search and listing
    keyword = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    sort = request.args.get("sort", "default")
    base = f"SELECT {PRODUCT_CARD_FIELDS} FROM products p JOIN categories c ON p.category_id = c.id WHERE 1 = 1"
    # ORDER BY column comes from a fixed allowlist, never raw user input
    order_by = {
        "sales": "p.sales DESC",
        "price_asc": "p.price ASC",
        "price_desc": "p.price DESC",
        "rating": "p.rating DESC, p.sales DESC",
        "new": "p.created_at DESC, p.id DESC",
    }.get(sort, "p.featured DESC, p.sales DESC")

    sql = base
    params = []
    if keyword:
        sql += " AND (p.name LIKE %s OR p.subtitle LIKE %s)"
        params += [f"%{keyword}%", f"%{keyword}%"]
    if category:
        sql += " AND c.slug = %s"
        params.append(category)
    sql += f" ORDER BY {order_by}"
    return ok(query_all(sql, params))


@app.get("/api/products/<int:pid>")
def api_product_detail(pid):  # Product details and reviews
    product = query_one(
        "SELECT p.*, c.name AS category_name, c.slug AS category_slug FROM products p "
        "JOIN categories c ON p.category_id = c.id WHERE p.id = %s",
        (pid,),
    )
    if not product:
        return fail("Product not found or unavailable", 404)
    parse_specs(product)
    reviews = query_all(
        "SELECT r.id, r.nickname, r.rating, r.content, r.created_at, u.avatar FROM reviews r "
        "JOIN users u ON r.user_id = u.id WHERE r.product_id = %s ORDER BY r.created_at DESC, r.id DESC",
        (pid,),
    )
    return ok({"product": product, "reviews": reviews})


@app.post("/api/products/<int:pid>/reviews")
@login_required
def api_add_review(user, pid):  # Post a review
    data = body()
    content = text(data, "content", "Review", 2000).strip()
    rating = to_int(data.get("rating", 5))
    if not query_one("SELECT id FROM products WHERE id = %s", (pid,)):
        return fail("Product not found", 404)
    if not 1 <= rating <= 5:
        return fail("Rating must be between 1 and 5 stars")
    if not 5 <= len(content) <= 500:
        return fail("Review must be between 5 and 500 characters")
    execute(
        "INSERT INTO reviews (product_id, user_id, username, nickname, rating, content) VALUES (%s, %s, %s, %s, %s, %s)",
        (pid, user["id"], user["username"], user["nickname"], rating, content),
    )
    execute(
        "UPDATE products SET rating = (SELECT ROUND(AVG(rating), 1) FROM reviews WHERE product_id = %s) WHERE id = %s",
        (pid, pid),
    )
    return ok(message="Review posted. Thank you for sharing")


@app.get("/api/products/<int:pid>/manual")
def api_product_manual(pid):  # Download manual
    product = query_one("SELECT manual_file FROM products WHERE id = %s", (pid,))
    name = product and product["manual_file"] or ""
    path = safe_join(Config.FILES_DIR, name) if MANUAL_RE.fullmatch(name) else None  # Nothing but manuals
    if not path or not os.path.isfile(path):
        return fail("No digital manual available for this product", 404)
    return send_file(path, as_attachment=True)


@app.get("/api/announcements")
def api_announcements():  # Announcements list
    return ok(query_all("SELECT * FROM announcements ORDER BY created_at DESC, id DESC"))


# ---------------------------------------------------------------- Account

@app.post("/api/auth/register")
def api_register():  # Sign up
    data = body()
    username = text(data, "username", "Username", 64).strip()
    password = text(data, "password", "Password", 256)
    nickname = text(data, "nickname", "Nickname", 64).strip() or username
    email = text(data, "email", "Email", 120).strip()
    phone = text(data, "phone", "Phone number", 32).strip()
    if not USERNAME_RE.match(username):
        return fail("Username must be 3-20 letters, numbers, or underscores")
    if len(password) < 6:
        return fail("Password must be at least 6 characters")
    if not EMAIL_RE.match(email):
        return fail("Please enter a valid email address")
    if phone and not PHONE_RE.match(phone):
        return fail("Please enter a valid phone number")
    if len(nickname) > 20:
        return fail("Nickname cannot exceed 20 characters")
    if seconds := SIGN_UP_LIMIT.wait(request.remote_addr):
        return too_many(seconds)
    if query_one("SELECT id FROM users WHERE username = %s", (username,)):
        return fail("Username is already taken")
    password_hash = generate_password_hash(password)
    try:
        _, uid = execute(
            "INSERT INTO users (username, password_hash, nickname, email, phone) VALUES (%s, %s, %s, %s, %s)",
            (username, password_hash, nickname, email, phone),
        )
    except pymysql.err.IntegrityError:  # Somebody else took the name in the meantime
        return fail("Username is already taken")
    open_session(uid, password_hash)
    return ok(current_user(), "Account created. Your welcome credit has been added")


@app.post("/api/auth/login")
def api_login():  # Log in
    data = body()
    username = text(data, "username", "Username", 64).strip()
    password = text(data, "password", "Password", 256)
    if not username or not password:
        return fail("Please enter your username and password")
    if not USERNAME_RE.match(username):  # MySQL would take some of these for an existing name, past the limit below
        return fail("Invalid username or password", 401)

    address, account = request.remote_addr, (request.remote_addr, username.lower())
    if seconds := ACCOUNT_LIMIT.wait(account) or ADDRESS_LIMIT.wait(address):
        return too_many(seconds)
    row = query_one("SELECT id, password_hash FROM users WHERE username = %s", (username,))
    if not check_password_hash(row["password_hash"] if row else UNKNOWN_USER_HASH, password) or not row:
        return fail("Invalid username or password", 401)
    ACCOUNT_LIMIT.forget(account)  # Only wrong passwords count
    ADDRESS_LIMIT.take_back(address)
    open_session(row["id"], row["password_hash"])
    return ok(current_user(), "Logged in successfully")


@app.post("/api/auth/logout")
def api_logout():  # Log out
    session.clear()
    return ok(message="Logged out")


@app.get("/api/auth/me")
def api_me():  # Current logged-in user info
    user = current_user()
    cart_count = 0
    if user:
        row = query_one("SELECT COALESCE(SUM(quantity), 0) AS n FROM cart_items WHERE user_id = %s", (user["id"],))
        cart_count = int(row["n"])
    return ok({"user": user, "cart_count": cart_count})


@app.put("/api/profile")
@login_required
def api_update_profile(user):  # Update profile
    data = body()
    nickname = text(data, "nickname", "Nickname", 64, user["nickname"]).strip()
    email = text(data, "email", "Email", 120, user["email"]).strip()
    phone = text(data, "phone", "Phone number", 32, user["phone"]).strip()
    address = text(data, "address", "Shipping address", 200, user["address"]).strip()
    if not 1 <= len(nickname) <= 20:
        return fail("Nickname must be 1-20 characters")
    if not EMAIL_RE.match(email):
        return fail("Please enter a valid email address")
    if phone and not PHONE_RE.match(phone):
        return fail("Please enter a valid phone number")
    execute(
        "UPDATE users SET nickname = %s, email = %s, phone = %s, address = %s WHERE id = %s",
        (nickname, email, phone, address, user["id"]),
    )
    execute("UPDATE reviews SET nickname = %s WHERE user_id = %s", (nickname, user["id"]))
    return ok(current_user(), "Profile saved")


@app.post("/api/profile/password")
@login_required
def api_change_password(user):  # Change password
    data = body()
    old_password = text(data, "old_password", "Current password", 256)
    new_password = text(data, "new_password", "New password", 256)
    account = (request.remote_addr, user["username"].lower())
    if seconds := ACCOUNT_LIMIT.wait(account):
        return too_many(seconds)
    row = query_one("SELECT password_hash FROM users WHERE id = %s", (user["id"],))
    if not check_password_hash(row["password_hash"], old_password):
        return fail("Current password is incorrect")
    ACCOUNT_LIMIT.forget(account)
    if len(new_password) < 6:
        return fail("New password must be at least 6 characters")
    password_hash = generate_password_hash(new_password)
    execute("UPDATE users SET password_hash = %s WHERE id = %s", (password_hash, user["id"]))
    open_session(user["id"], password_hash)  # Every other session of this account ends here
    return ok(message="Password updated")


def image_type(data):  # The extension that fits the content of an image file, or None if it is not a complete image
    if data.startswith(b"\x89PNG\r\n\x1a\n") and data[12:16] == b"IHDR" and b"IEND" in data:
        return "png"
    if data.startswith(b"\xff\xd8\xff") and b"\xff\xd9" in data:
        return "jpg"
    if data.startswith((b"GIF87a", b"GIF89a")) and b";" in data[-64:]:
        return "gif"
    if data.startswith(b"RIFF") and data[8:15] == b"WEBPVP8" and len(data) >= int.from_bytes(data[4:8], "little"):
        return "webp"
    return None


@app.post("/api/profile/avatar")
@login_required
def api_upload_avatar(user):  # Upload avatar
    file = request.files.get("avatar")
    if not file or not file.filename:
        return fail("Please select an avatar image to upload")
    data = file.read()
    ext = image_type(data)  # The name of the file does not matter, only what is in it
    if not ext:
        return fail("Only PNG, JPG, GIF, and WEBP images are supported")
    filename = f"avatar_{user['id']}_{uuid.uuid4().hex[:10]}.{ext}"
    with open(os.path.join(Config.UPLOAD_DIR, filename), "wb") as out:
        out.write(data)
    avatar = f"/uploads/{filename}"
    execute("UPDATE users SET avatar = %s WHERE id = %s", (avatar, user["id"]))
    if old := AVATAR_RE.fullmatch(user["avatar"] or ""):  # Otherwise uploads could fill the disk
        with contextlib.suppress(OSError):
            os.remove(os.path.join(Config.UPLOAD_DIR, old[1]))
    return ok({"avatar": avatar}, "Avatar updated")


# ---------------------------------------------------------------- Cart

@app.get("/api/cart")
@login_required
def api_cart(user):  # View cart
    rows = query_all(
        "SELECT ci.product_id, ci.quantity, p.name, p.subtitle, p.price, p.original_price, p.stock, p.image "
        "FROM cart_items ci JOIN products p ON ci.product_id = p.id WHERE ci.user_id = %s ORDER BY ci.created_at DESC",
        (user["id"],),
    )
    return ok(rows)


@app.post("/api/cart")
@login_required
def api_cart_add(user):  # Add to cart
    data = body()
    pid = to_int(data.get("product_id"))
    quantity = to_int(data.get("quantity", 1))
    product = query_one("SELECT id, stock FROM products WHERE id = %s", (pid,))
    if not product:
        return fail("Product not found", 404)
    if not 1 <= quantity <= 99:
        return fail("Quantity must be between 1 and 99")
    existing = query_one(
        "SELECT quantity FROM cart_items WHERE user_id = %s AND product_id = %s", (user["id"], pid)
    )
    total = quantity + (existing["quantity"] if existing else 0)
    if total > product["stock"]:
        return fail(f"Not enough stock, only {product['stock']} left")
    execute(
        "INSERT INTO cart_items (user_id, product_id, quantity) VALUES (%s, %s, %s) "
        "ON DUPLICATE KEY UPDATE quantity = %s",
        (user["id"], pid, total, total),
    )
    return ok(message="Added to cart")


@app.put("/api/cart/<int:pid>")
@login_required
def api_cart_update(user, pid):  # Update cart item quantity
    quantity = to_int(body().get("quantity", 1))
    product = query_one("SELECT stock FROM products WHERE id = %s", (pid,))
    if not product:
        return fail("Product not found", 404)
    if not 1 <= quantity <= 99:
        return fail("Quantity must be between 1 and 99")
    if quantity > product["stock"]:
        return fail(f"Not enough stock, only {product['stock']} left")
    execute(
        "UPDATE cart_items SET quantity = %s WHERE user_id = %s AND product_id = %s",
        (quantity, user["id"], pid),
    )
    return ok(message="Quantity updated")


@app.delete("/api/cart/<int:pid>")
@login_required
def api_cart_remove(user, pid):  # Remove item from cart
    execute("DELETE FROM cart_items WHERE user_id = %s AND product_id = %s", (user["id"], pid))
    return ok(message="Removed from cart")


# ---------------------------------------------------------------- Orders

@app.post("/api/orders")
@login_required
def api_create_order(user):  # Create order (transaction + row locks)
    data = body()
    name = text(data, "shipping_name", "Recipient name", 64).strip()
    phone = text(data, "shipping_phone", "Phone number", 32).strip()
    address = text(data, "shipping_address", "Shipping address", 200).strip()
    note = text(data, "note", "Order note", 200).strip()
    buy_now = data.get("buy_now")
    if buy_now and not isinstance(buy_now, dict):
        return fail("Invalid request")
    if not name or not address:  # (1) Validate shipping info
        return fail("Please enter both recipient name and shipping address")
    if not PHONE_RE.match(phone):
        return fail("Please enter a valid recipient phone number")

    conn = get_connection()  # (2) Dedicated connection for the full transaction
    try:
        conn.begin()  # Start transaction: changes stay uncommitted until commit
        with conn.cursor() as cur:
            if buy_now:  # (3) Buy now: fetch this single product
                pid = to_int(buy_now.get("product_id"))
                qty = to_int(buy_now.get("quantity", 1))
                if not 1 <= qty <= 99:
                    conn.rollback()
                    return fail("Quantity must be between 1 and 99")
                cur.execute("SELECT id, name, price, stock FROM products WHERE id = %s FOR UPDATE", (pid,))  # Row lock to prevent overselling
                product = cur.fetchone()
                lines = [dict(product, quantity=qty)] if product else []
            else:  # (3) Cart checkout: fetch all cart items
                cur.execute(
                    "SELECT p.id, p.name, p.price, p.stock, ci.quantity FROM cart_items ci "
                    "JOIN products p ON ci.product_id = p.id WHERE ci.user_id = %s FOR UPDATE",  # Row lock on cart products
                    (user["id"],),
                )
                lines = cur.fetchall()
            if not lines:  # (4) Validate: no items
                conn.rollback()
                return fail("No items to check out")
            for line in lines:  # (4) Validate: check stock for each item
                if line["quantity"] > line["stock"]:
                    conn.rollback()
                    return fail(f"“{line['name']}” is low on stock, only {line['stock']} left")
            total = sum(Decimal(line["price"]) * line["quantity"] for line in lines)  # Compute total using Decimal for exact math
            cur.execute("SELECT balance FROM users WHERE id = %s FOR UPDATE", (user["id"],))  # Row lock on user balance
            balance = cur.fetchone()["balance"]
            if balance < total:  # (4) Validate: insufficient balance
                conn.rollback()
                return fail(f"Insufficient wallet balance (need ${total:.2f}, available ${balance:.2f}). Please top up first", 402)

            order_no = new_order_no()  # (5) Insert order
            cur.execute(
                "INSERT INTO orders (order_no, user_id, total_amount, status, shipping_name, shipping_phone, "
                "shipping_address, note, receipt_file) VALUES (%s, %s, %s, 'Paid', %s, %s, %s, %s, %s)",
                (order_no, user["id"], total, name, phone, address, note, f"receipt_{order_no}.txt"),
            )
            order_id = cur.lastrowid  # Get new order id
            for line in lines:  # (5) Per item: insert order item, decrement stock, increment sales
                cur.execute(
                    "INSERT INTO order_items (order_id, product_id, product_name, unit_price, quantity) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (order_id, line["id"], line["name"], line["price"], line["quantity"]),
                )
                cur.execute(
                    "UPDATE products SET stock = stock - %s, sales = sales + %s WHERE id = %s",
                    (line["quantity"], line["quantity"], line["id"]),
                )
            cur.execute("UPDATE users SET balance = balance - %s WHERE id = %s", (total, user["id"]))  # (5) Deduct balance
            if not buy_now:  # (5) Clear cart after cart checkout
                cur.execute("DELETE FROM cart_items WHERE user_id = %s", (user["id"],))
        conn.commit()  # (6) All succeeded: commit transaction
    except Exception:  # (6) Any step failed
        conn.rollback()  # Roll back all changes in this transaction
        raise
    finally:  # Always close connection
        conn.close()
    return ok({"order_id": order_id, "order_no": order_no, "total": total}, "Payment successful")


@app.get("/api/orders")
@login_required
def api_orders(user):  # List my orders
    status = request.args.get("status", "").strip()
    sql = "SELECT * FROM orders WHERE user_id = %s"
    params = [user["id"]]
    if status:
        sql += " AND status = %s"
        params.append(status)
    sql += " ORDER BY created_at DESC, id DESC"
    return ok(attach_items(query_all(sql, params)))


def load_order_for(user, oid):  # Load order with auth check: owner or admin only
    order = query_one("SELECT * FROM orders WHERE id = %s", (oid,))
    if not order or (order["user_id"] != user["id"] and user["role"] != "admin"):
        return None
    return order


@app.get("/api/orders/<int:oid>")
@login_required
def api_order_detail(user, oid):  # Order details
    order = load_order_for(user, oid)
    if not order:
        return fail("Order not found", 404)
    attach_items([order])
    return ok(order)


@app.post("/api/orders/<int:oid>/confirm")
@login_required
def api_order_confirm(user, oid):  # Confirm receipt
    order = load_order_for(user, oid)
    if not order or order["user_id"] != user["id"]:
        return fail("Order not found", 404)
    if order["status"] != "Shipped":
        return fail("Cannot confirm receipt for this order status")
    execute("UPDATE orders SET status = 'Completed' WHERE id = %s", (oid,))
    return ok(message="Receipt confirmed. Feel free to leave a review")


@app.post("/api/orders/<int:oid>/cancel")
@login_required
def api_order_cancel(user, oid):  # Cancel order (transaction: refund and restock)
    order = load_order_for(user, oid)
    if not order or order["user_id"] != user["id"]:
        return fail("Order not found", 404)
    if order["status"] != "Paid":
        return fail("Order has already shipped and cannot be cancelled. Please request support after delivery")
    conn = get_connection()
    try:
        conn.begin()
        with conn.cursor() as cur:
            cur.execute("UPDATE orders SET status = 'Cancelled' WHERE id = %s AND status = 'Paid'", (oid,))
            if not cur.rowcount:  # Shipped or cancelled since it was looked up above, so there is nothing to refund
                conn.rollback()
                return fail("The status of this order has just changed. Please refresh the page", 409)
            cur.execute("SELECT product_id, quantity FROM order_items WHERE order_id = %s", (oid,))
            for item in cur.fetchall():
                cur.execute(
                    "UPDATE products SET stock = stock + %s, sales = GREATEST(sales - %s, 0) WHERE id = %s",
                    (item["quantity"], item["quantity"], item["product_id"]),
                )
            cur.execute("UPDATE users SET balance = balance + %s WHERE id = %s", (order["total_amount"], user["id"]))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return ok(message="Order cancelled. Refund returned to your wallet")


# ---------------------------------------------------------------- Admin console

@app.get("/api/admin/orders")
@admin_required
def api_admin_orders(user):  # Admin: all orders
    rows = query_all(
        "SELECT o.*, u.username, u.nickname FROM orders o JOIN users u ON o.user_id = u.id "
        "ORDER BY o.created_at DESC, o.id DESC"
    )
    return ok(attach_items(rows))


@app.post("/api/admin/orders/<int:oid>/ship")
@admin_required
def api_admin_ship(user, oid):  # Admin: ship order
    affected, _ = execute("UPDATE orders SET status = 'Shipped' WHERE id = %s AND status = 'Paid'", (oid,))
    if not affected:
        return fail("Only Paid orders can be shipped")
    return ok(message="Order marked as shipped")


@app.get("/api/admin/products")
@admin_required
def api_admin_products(user):  # Admin: product list
    return ok(
        query_all(
            f"SELECT {PRODUCT_CARD_FIELDS} FROM products p JOIN categories c ON p.category_id = c.id ORDER BY p.id"
        )
    )


@app.put("/api/admin/products/<int:pid>")
@admin_required
def api_admin_update_product(user, pid):  # Admin: update price and stock
    data = body()
    try:
        price = Decimal(str(data.get("price")))
    except Exception:
        return fail("Invalid price format")
    stock = to_int(data.get("stock"), -1)
    badge = text(data, "badge", "Badge", 16).strip()
    featured = 1 if data.get("featured") else 0
    if not price.is_finite() or not Decimal("0.01") <= price <= MAX_PRICE:
        return fail(f"Price must be between 0.01 and {MAX_PRICE}")
    if not 0 <= stock <= MAX_STOCK:
        return fail(f"Stock must be between 0 and {MAX_STOCK}")
    if not query_one("SELECT id FROM products WHERE id = %s", (pid,)):
        return fail("Product not found", 404)
    execute(
        "UPDATE products SET price = %s, stock = %s, badge = %s, featured = %s WHERE id = %s",
        (price, stock, badge, featured, pid),
    )
    return ok(message="Product updated")


@app.post("/api/admin/announcements")
@admin_required
def api_admin_announce(user):  # Admin: publish announcement
    data = body()
    title = text(data, "title", "Title", 60).strip()
    content = text(data, "content", "Content", 5000).strip()
    if not 2 <= len(title) <= 60 or not content:
        return fail("Please enter an announcement title (2-60 characters) and content")
    execute("INSERT INTO announcements (title, content) VALUES (%s, %s)", (title, content))
    return ok(message="Announcement published")


# ---------------------------------------------------------------- Pages and static assets

@app.get("/")
def page_index():  # Serve home page index.html
    return send_from_directory(Config.FRONTEND_DIR, "index.html")


@app.get("/uploads/<path:filename>")
def uploaded_file(filename):  # Serve uploaded avatar files
    return send_from_directory(Config.UPLOAD_DIR, filename)


@app.get("/<path:path>")
def frontend_file(path):  # Serve frontend pages and static files, or 404 page if missing
    if path.startswith("api/"):
        return fail("Endpoint not found", 404)
    for name in (path, path + ".html"):
        full = safe_join(Config.FRONTEND_DIR, name)  # None for paths that lead out of the folder, so nothing is looked up there
        if full and os.path.isfile(full):
            return send_file(full)
    return send_from_directory(Config.FRONTEND_DIR, "404.html"), 404


@app.after_request
def no_cache_static(resp):  # Disable caching for HTML, JS, and CSS responses
    ctype = resp.headers.get("Content-Type", "")
    if "text/html" in ctype or "javascript" in ctype or "text/css" in ctype:
        resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return resp


@app.after_request
def set_security_headers(resp):  # Add the security headers to every response, error pages included
    for name, value in SECURITY_HEADERS.items():
        resp.headers.setdefault(name, value)
    return resp


@app.errorhandler(InvalidInput)
def handle_invalid_input(err):  # Error handler for fields with a wrong type or length
    return fail(str(err))


@app.errorhandler(pymysql.err.OperationalError)
def handle_db_error(err):  # Error handler for database connection failures
    app.logger.error("Database connection error: %s", err)
    return fail("Database connection failed. Please ensure MySQL is running and initialized", 503)


@app.errorhandler(413)
def handle_too_large(err):  # Error handler for oversized uploads (413)
    return fail("Uploaded file cannot exceed 4MB", 413)


if __name__ == "__main__":
    app.run(host=Config.FLASK_HOST, port=Config.FLASK_PORT, debug=Config.FLASK_DEBUG)
