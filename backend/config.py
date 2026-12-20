import os
import secrets
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)

load_dotenv(os.path.join(BASE_DIR, ".env"))


class Config:
    MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "orbit76")

    FLASK_HOST = os.getenv("FLASK_HOST", "127.0.0.1")
    FLASK_PORT = int(os.getenv("FLASK_PORT", "5000"))
    FLASK_DEBUG = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    # Generate a random key on startup when unset: avoids hardcoded secrets, though restarts log users out
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)

    FRONTEND_DIR = os.path.join(PROJECT_ROOT, "frontend")
    UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
    FILES_DIR = os.path.join(BASE_DIR, "files")
