"""
ORBIT·76 General Store database initialization script
Connects to local MySQL 8.0, creates the database and tables (using MYSQL_DATABASE, resetting on re-runs), and seeds initial products, users, orders, and reviews.
"""
import getpass
import os
import re
import sys
import pymysql
from werkzeug.security import generate_password_hash
from config import BASE_DIR, Config

# Sample accounts for trying out the shop. Only salted hashes of these go into the database
SAMPLE_PASSWORDS = {"admin": "admin123", "alex": "123456", "emily": "emily2026", "ryan": "ryan1234"}


def update_env_password(password: str):
    env_path = os.path.join(BASE_DIR, ".env")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        updated = False
        new_lines = []
        for line in lines:
            if line.startswith("MYSQL_PASSWORD="):
                new_lines.append(f"MYSQL_PASSWORD={password}\n")
                updated = True
            else:
                new_lines.append(line)
        if not updated:
            new_lines.append(f"MYSQL_PASSWORD={password}\n")
        with open(env_path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
    else:
        example_path = os.path.join(BASE_DIR, ".env.example")
        with open(example_path, "r", encoding="utf-8") as f:
            content = f.read()
        content = content.replace("MYSQL_PASSWORD=", f"MYSQL_PASSWORD={password}", 1)
        with open(env_path, "w", encoding="utf-8") as f:
            f.write(content)


def main():
    host = Config.MYSQL_HOST
    port = Config.MYSQL_PORT
    user = Config.MYSQL_USER
    password = Config.MYSQL_PASSWORD
    database = Config.MYSQL_DATABASE
    if not re.fullmatch(r"[A-Za-z0-9_]+", database):
        sys.exit("MYSQL_DATABASE may only contain letters, numbers, and underscores")

    if not password and "--no-prompt" not in sys.argv:
        print(f"Connecting to MySQL ({user}@{host}:{port})")
        entered = getpass.getpass("Enter local MySQL root password (press Enter if none): ")
        password = entered
        save = input("Save password to backend/.env for automatic backend loading? [Y/n]: ").strip().lower()
        if save in ("", "y", "yes"):
            update_env_password(password)
            print("Saved to backend/.env")

    schema_path = os.path.join(BASE_DIR, "sql", "schema.sql")
    with open(schema_path, "r", encoding="utf-8") as f:
        sql_script = f.read()

    conn = pymysql.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        charset="utf8mb4",
        autocommit=True,
        client_flag=pymysql.constants.CLIENT.MULTI_STATEMENTS,
    )
    try:
        with conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            cur.execute(f"USE `{database}`")
            cur.execute(sql_script)
            while cur.nextset():
                pass
            for username, sample_password in SAMPLE_PASSWORDS.items():
                cur.execute("UPDATE users SET password_hash = %s WHERE username = %s",
                            (generate_password_hash(sample_password), username))
        print(f"[OK] Database {database} initialized! Imported 5 categories, 12 products, 4 accounts, 7 reviews, and 3 past orders.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
