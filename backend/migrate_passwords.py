"""
Upgrades a database from the time when passwords were stored as plain text, and leaves all other data alone.
Replaces users.password with users.password_hash. Run it again if it was interrupted: it goes on where it stopped.
"""
import sys

from werkzeug.security import generate_password_hash

from config import Config
from db import get_connection


def main():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT column_name AS name FROM information_schema.columns "
                        "WHERE table_schema = DATABASE() AND table_name = 'users'")
            columns = {row["name"] for row in cur.fetchall()}
            if "password" not in columns:
                if "password_hash" not in columns:
                    sys.exit(f"Database {Config.MYSQL_DATABASE} has no users table to upgrade")
                print(f"[OK] Database {Config.MYSQL_DATABASE} is up to date, nothing to do")
                return
            if "password_hash" not in columns:
                cur.execute("ALTER TABLE users ADD COLUMN password_hash VARCHAR(255) NULL AFTER username")
            cur.execute("SELECT id, password FROM users WHERE password_hash IS NULL")
            users = cur.fetchall()
            for user in users:
                cur.execute("UPDATE users SET password_hash = %s WHERE id = %s",
                            (generate_password_hash(user["password"]), user["id"]))
            # Only succeeds once every account has a hash
            cur.execute("ALTER TABLE users MODIFY COLUMN password_hash VARCHAR(255) NOT NULL, DROP COLUMN password")
        print(f"[OK] Hashed {len(users)} passwords in {Config.MYSQL_DATABASE} and removed the plain text column")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
