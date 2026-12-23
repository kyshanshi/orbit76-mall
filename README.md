# ORBIT·76 General Store

[![Tests](https://github.com/kyshanshi/orbit76-mall/actions/workflows/tests.yml/badge.svg)](https://github.com/kyshanshi/orbit76-mall/actions/workflows/tests.yml)

A retro-futuristic electronics shop, built as a personal full-stack project. The backend is Flask with MySQL 8.0; the frontend is plain HTML, CSS and JavaScript with no framework.

## Features

- **Shop**: featured products, categories and keyword search, product pages, reviews, downloadable manuals
- **Orders**: cart, buy now, wallet payment, order details, delivery confirmation, cancellation with refund and restock
- **Accounts**: sign-up and login, profile and avatar, password change
- **Admin**: ship orders, edit prices and stock, publish announcements

## How it works

- Checkout runs in a single transaction and locks product and balance rows with `SELECT ... FOR UPDATE`, so stock cannot be oversold
- User input always goes through parameterized queries, and the frontend escapes it on output
- Every response carries a Content Security Policy that blocks inline scripts, along with `X-Content-Type-Options`, `X-Frame-Options` and `Referrer-Policy`
- The session cookie is `HttpOnly` and `SameSite=Lax`; set `SESSION_COOKIE_SECURE=true` in `.env` when serving over HTTPS
- Passwords are stored as salted scrypt hashes, using Werkzeug's `generate_password_hash` and `check_password_hash`
- Logging in is limited to 5 wrong passwords per account and address, and 30 per address, within 5 minutes. Sign-ups are limited to 20 per address and hour
- The type and length of text fields are checked on the server, and prices, stock and quantities have to be within range
- Uploaded avatars have to be PNG, JPG, GIF or WEBP images by their content, whatever the file is called. A new avatar replaces the old file
- Changing the password logs out every other device
- Requests from other sites that would change something are refused, going by the `Sec-Fetch-Site` and `Origin` headers that browsers send
- Order endpoints check ownership: only the buyer and admins can view an order
- Fonts and images are served locally, so the site also works offline

## Project layout

```
backend/
  app.py          API and page hosting
  config.py       settings, read from .env
  db.py           MySQL connection helpers
  limits.py       limits for login and sign-up attempts
  init_db.py      creates the database and loads sample data
  migrate_passwords.py
                  hashes the passwords in a database from an older version
  sql/schema.sql  tables and sample data
frontend/         pages, styles, scripts, images, fonts
tests/            tests for security, passwords, login limits and input checks
```

## Setup

You need Python 3 and MySQL 8.0. The commands below are for Windows PowerShell.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe init_db.py
```

`init_db.py` asks for your MySQL password and can save it to `backend/.env`. **Running it again wipes and rebuilds the database named in `MYSQL_DATABASE` (default `orbit76`).**

### Upgrading an older database

Earlier versions stored passwords as plain text. To keep an existing database, stop the app, then run this from the `backend` folder:

```powershell
.\.venv\Scripts\python.exe migrate_passwords.py
```

It replaces every password with its hash and leaves all other data alone. Everyone can keep using their password. Old backups and MySQL binary logs may still contain the plain text, so delete the ones you no longer need.

## Run

From the `backend` folder:

```powershell
.\.venv\Scripts\python.exe app.py
```

Then open http://127.0.0.1:5000.

## Tests

The tests cover password storage, login and its limits, input checks, manual downloads, the upgrade and the attacks listed in [SECURITY.md](SECURITY.md). They need a running MySQL server and use the connection settings from `backend/.env`. They create a separate database with a random name and drop it afterwards. From the project folder:

```powershell
.\backend\.venv\Scripts\python.exe -m pip install pytest
.\backend\.venv\Scripts\python.exe -m pytest
```

## Sample accounts

| Role | Username | Password |
| --- | --- | --- |
| Admin | `admin` | `admin123` |
| Member | `alex` | `123456` |

All names, phone numbers and addresses in the sample data are fictional.

## Known gaps and roadmap

The app is meant for local use. Do not deploy it publicly until these are done:

- [ ] Share the login limits between processes: they are kept in memory, so a restart clears them. Behind a reverse proxy, all visitors would count as one address
- [ ] Move inline styles into the stylesheets, so the Content Security Policy can drop `'unsafe-inline'` for styles
- [ ] Paginate the product list
- [ ] Automated tests for the rest of the app

## Font licenses

Nunito and Righteous are licensed under the SIL Open Font License. See `frontend/assets/fonts/OFL.txt`.
