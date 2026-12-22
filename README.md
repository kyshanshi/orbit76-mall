# ORBIT·76 General Store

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
- Order endpoints check ownership: only the buyer and admins can view an order
- Fonts and images are served locally, so the site also works offline

## Project layout

```
backend/
  app.py          API and page hosting
  config.py       settings, read from .env
  db.py           MySQL connection helpers
  init_db.py      creates the database and loads sample data
  sql/schema.sql  tables and sample data
frontend/         pages, styles, scripts, images, fonts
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

## Run

From the `backend` folder:

```powershell
.\.venv\Scripts\python.exe app.py
```

Then open http://127.0.0.1:5000.

## Sample accounts

| Role | Username | Password |
| --- | --- | --- |
| Admin | `admin` | `admin123` |
| Member | `alex` | `123456` |

All names, phone numbers and addresses in the sample data are fictional.

## Known gaps and roadmap

The app is meant for local use. Do not deploy it publicly until these are done:

- [ ] Store passwords as salted hashes (they are currently plain text)
- [ ] CSRF protection on write requests
- [ ] Login rate limiting
- [ ] Validate avatar file contents, not just the extension
- [ ] Move inline styles into the stylesheets, so the Content Security Policy can drop `'unsafe-inline'` for styles
- [ ] Paginate the product list
- [ ] Automated tests

## Font licenses

Nunito and Righteous are licensed under the SIL Open Font License. See `frontend/assets/fonts/OFL.txt`.
