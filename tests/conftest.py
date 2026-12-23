"""The tests need a MySQL server. They create a database of their own on it and drop it afterwards."""
import functools
import os
import secrets
import sys
from pathlib import Path

import pytest

DATABASE = f"orbit76_test_{secrets.token_hex(4)}"
os.environ["MYSQL_DATABASE"] = DATABASE  # Before config is imported, so that the shop's own database is never touched
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import init_db  # noqa: E402
from app import ACCOUNT_LIMIT, ADDRESS_LIMIT, SIGN_UP_LIMIT, app  # noqa: E402
from config import Config  # noqa: E402
from db import execute  # noqa: E402

# Hashing is slow on purpose, so the sample accounts keep the same hashes for all tests
init_db.generate_password_hash = functools.cache(init_db.generate_password_hash)


@pytest.fixture
def database(monkeypatch):  # A new database with the sample data for every test
    assert Config.MYSQL_DATABASE == DATABASE
    monkeypatch.setattr(sys, "argv", ["init_db.py", "--no-prompt"])
    for limit in (ACCOUNT_LIMIT, ADDRESS_LIMIT, SIGN_UP_LIMIT):
        limit.reset()
    try:
        init_db.main()
        yield
    finally:
        execute(f"DROP DATABASE IF EXISTS `{DATABASE}`")


@pytest.fixture
def client(database):
    return app.test_client()
