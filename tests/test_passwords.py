"""Passwords are stored as salted hashes, and neither a password nor a hash ever leaves the server."""
import logging
import re
from pathlib import Path

import pytest
from app import app
from db import execute, query_all, query_one

SAMPLE = {"admin": "admin123", "alex": "123456", "emily": "emily2026", "ryan": "ryan1234"}
FIRST, SECOND, WRONG = "Casey-first-1", "Casey-second-2", "Casey-wrong-3"
CASEY = {"username": "casey", "password": FIRST, "nickname": "Casey", "email": "casey@example.com"}
FRONTEND = Path(__file__).resolve().parent.parent / "frontend"


def log_in(username, password):  # In a new browser, so that no earlier session helps
    return app.test_client().post("/api/auth/login", json={"username": username, "password": password}).status_code


def stored_passwords():
    return [value for user in query_all("SELECT * FROM users") for column, value in user.items() if "password" in column]


def whole_database():
    tables = [name for row in query_all("SHOW TABLES") for name in row.values()]
    return "\n".join(str(row) for table in tables for row in query_all(f"SELECT * FROM `{table}`"))


# ---------------------------------------------------------------- Storage

def test_the_sample_accounts_are_not_stored_as_plain_text(database):
    assert not set(stored_passwords()) & set(SAMPLE.values())


def test_a_new_account_is_not_stored_as_plain_text(client):
    assert client.post("/api/auth/register", json=CASEY).status_code == 200
    assert FIRST not in whole_database()


def test_a_changed_password_is_not_stored_as_plain_text(client):
    client.post("/api/auth/register", json=CASEY)
    assert client.post("/api/profile/password", json={"old_password": FIRST, "new_password": SECOND}).status_code == 200
    assert FIRST not in whole_database() and SECOND not in whole_database()


def test_the_same_password_is_stored_differently_for_everyone(client):
    client.post("/api/auth/register", json=CASEY)
    app.test_client().post("/api/auth/register", json={**CASEY, "username": "robin"})
    assert len(set(stored_passwords())) == len(SAMPLE) + 2


# ---------------------------------------------------------------- Logging in

@pytest.mark.parametrize("username", SAMPLE)
def test_the_sample_accounts_can_log_in(database, username):
    assert log_in(username, SAMPLE[username]) == 200
    assert log_in(username, SAMPLE[username] + "x") == 401


def test_only_the_right_password_logs_in(client):
    client.post("/api/auth/register", json=CASEY)
    assert log_in("casey", FIRST) == 200
    for password in (WRONG, FIRST.lower(), FIRST[:-1], FIRST + " "):
        assert log_in("casey", password) == 401
    assert log_in("nobody", FIRST) == 401


def test_what_is_stored_does_not_work_as_a_password(client):
    client.post("/api/auth/register", json=CASEY)
    assert not any(log_in("casey", stored) == 200 for stored in stored_passwords())


def test_a_changed_password_replaces_the_old_one(client):
    client.post("/api/auth/register", json=CASEY)
    assert client.post("/api/profile/password", json={"old_password": WRONG, "new_password": SECOND}).status_code == 400
    assert log_in("casey", FIRST) == 200 and log_in("casey", SECOND) == 401
    assert client.post("/api/profile/password", json={"old_password": FIRST, "new_password": SECOND}).status_code == 200
    assert log_in("casey", FIRST) == 401 and log_in("casey", SECOND) == 200


# ---------------------------------------------------------------- Nothing gets out

def test_no_response_or_log_line_has_a_password_or_hash(client, caplog, capfd):
    caplog.set_level(logging.DEBUG)
    admin = app.test_client()
    replies = [
        client.post("/api/auth/register", json=CASEY),
        client.post("/api/auth/register", json=CASEY),  # The name is taken
        client.post("/api/auth/login", json={"username": "casey", "password": WRONG}),
        client.post("/api/auth/login", json={"username": "casey", "password": FIRST}),
        client.put("/api/profile", json={"nickname": "Casey B"}),
        client.post("/api/profile/password", json={"old_password": WRONG, "new_password": SECOND}),
        client.post("/api/profile/password", json={"old_password": FIRST, "new_password": SECOND}),
        admin.post("/api/auth/login", json={"username": "admin", "password": SAMPLE["admin"]}),
    ]
    pages = [re.sub("<int:[a-z_]+>", "1", rule.rule) for rule in app.url_map.iter_rules()
             if rule.rule.startswith("/api/") and "GET" in rule.methods]
    assert "/api/auth/me" in pages and "/api/admin/orders" in pages
    replies += [who.get(page) for who in (client, admin) for page in pages]
    stored = stored_passwords()
    execute("RENAME TABLE users TO users_gone")  # Unexpected errors are logged with a traceback
    replies += [client.post("/api/auth/login", json={"username": "casey", "password": SECOND}),
                client.post("/api/auth/register", json={**CASEY, "username": "robin"})]
    assert [reply.status_code for reply in replies[-2:]] == [500, 500] and "Traceback" in caplog.text

    seen = "\n".join([reply.get_data(as_text=True) for reply in replies] + [caplog.text, *capfd.readouterr()])
    for secret in (FIRST, SECOND, WRONG, SAMPLE["admin"], SAMPLE["emily"], SAMPLE["ryan"], *stored):
        assert secret not in seen


def test_password_forms_never_put_the_password_into_the_address():
    # Without method="post", a form that is sent before its script is ready ends up in the address and the access log
    forms = [form for file in FRONTEND.rglob("*") if file.suffix in {".html", ".js"}
             for form in re.findall(r"<form.*?</form>", file.read_text(encoding="utf-8"), re.S) if 'type="password"' in form]
    assert len(forms) == 3
    assert all('method="post"' in form.split(">")[0] for form in forms)


# ---------------------------------------------------------------- Upgrading a database with plain text passwords

@pytest.fixture
def old_database(database):  # The users table as it was before, with one password that looks like a hash
    execute("ALTER TABLE users DROP COLUMN password_hash, ADD COLUMN password VARCHAR(128) NOT NULL DEFAULT '' AFTER username")
    for username, password in {**SAMPLE, "ryan": "scrypt:32768:8:1$abc$def"}.items():
        execute("UPDATE users SET password = %s WHERE username = %s", (password, username))


def test_upgrading_hashes_the_passwords_and_keeps_everything_else(old_database, capsys):
    import migrate_passwords
    before = query_all("SELECT * FROM users ORDER BY id")
    orders = query_all("SELECT * FROM orders ORDER BY id")
    migrate_passwords.main()
    after = query_all("SELECT * FROM users ORDER BY id")
    old = {user["username"]: user.pop("password") for user in before}
    hashes = [user.pop("password_hash") for user in after]
    assert after == before and query_all("SELECT * FROM orders ORDER BY id") == orders
    assert not set(hashes) & set(old.values()) and len(set(hashes)) == len(old)
    assert all(log_in(username, password) == 200 for username, password in old.items())
    assert log_in("alex", "wrong") == 401
    assert not any(secret in capsys.readouterr().out for secret in (*old.values(), *hashes))

    migrate_passwords.main()  # Nothing left to do
    assert [user["password_hash"] for user in query_all("SELECT * FROM users ORDER BY id")] == hashes


def test_an_interrupted_upgrade_can_be_finished(old_database, monkeypatch):
    import migrate_passwords
    hash_password, calls = migrate_passwords.generate_password_hash, []

    def fail_on_the_third(password):
        calls.append(password)
        if len(calls) == 3:
            raise KeyboardInterrupt
        return hash_password(password)

    monkeypatch.setattr(migrate_passwords, "generate_password_hash", fail_on_the_third)
    with pytest.raises(KeyboardInterrupt):
        migrate_passwords.main()
    assert query_one("SELECT COUNT(password) AS kept FROM users")["kept"] == len(SAMPLE)
    monkeypatch.setattr(migrate_passwords, "generate_password_hash", hash_password)
    migrate_passwords.main()
    assert log_in("admin", SAMPLE["admin"]) == 200 and log_in("alex", SAMPLE["alex"]) == 200
    assert "password" not in query_one("SELECT * FROM users LIMIT 1")
