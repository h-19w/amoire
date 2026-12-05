# ARMOIRE — a wardrobe that keeps its own count

A multi-user web application where each person photographs their clothes,
classifies them (category, colour, season, style, tags), builds outfits from
them, and logs what they wore on which day. The app then reports what the
wardrobe is actually doing: what gets worn, what has gone quiet, and what a
pair of shoes has seen in its life.

Built for **CPS 3740 — Database Systems**, as a final project.
Python (Flask) + MySQL, no ORM: the SQL is written by hand.

**Collaborators** — Kirschy · Ray · Hadassah · Bacy

---

## What it does

- **Sign in** with Argon2id hashes, a lockout after repeated failures, rate
  limiting, CSRF on every POST, and session regeneration on login.
- **Catalog a piece** with five fields and a photo. A plain-background
  photograph is cut out on upload, so the closet reads as objects rather than
  snapshots.
- **Build outfits** from your own closet. A composite foreign key keeps an
  outfit and its pieces with one owner.
- **Log a wear** in one tap. A trigger raises the count on every piece in that
  outfit; future dates are refused by the form and by the table.
- **See the numbers**: utilisation, dormant pieces after ninety days, wear
  frequency, a month calendar, and distributions by category and colour. Both
  reports print.

## Design

One accent, one typeface, one width. The interface is white, the garments carry
the colour, and structure comes from hairlines and space rather than cards.
There is a night theme that only swaps token values.

## Running it locally

```bash
python3.12 -m venv venv312
./venv312/bin/pip install -r requirements.txt

cp .env.example .env          # then set DATABASE_PASSWORD and FLASK_SECRET_KEY
mysql -u root -p < sql/schema.sql
mysql -u root -p amoire < sql/views.sql
mysql -u root -p amoire < sql/routines.sql
mysql -u root -p amoire < sql/seed.sql
mysql -u root -p amoire < sql/seed_demo_wardrobe.sql

./venv312/bin/python app.py    # http://127.0.0.1:5000
```

Demo account: `demo_user_4` / `DemoPass!2026` — twelve pieces, five outfits,
thirteen wear records.

## Project layout

```
app.py              routes, sessions, uploads, the suggestion rule
sql/                schema, views, routines, seed data, the query set
templates/          Jinja pages (no logic in the templates)
static/             one stylesheet, one script, the demo imagery
tools/              security tests, query screenshots, the report builder
docs/               the report, its figures, and the design notes
```

## Deployment

The application needs a running MySQL instance, so the public URL today serves
the interface only; the demo itself runs locally. The address goes here once
the database is hosted.

## Notes

The security tests in `tools/security_tests.py` cover IDOR, CSRF, session
replay, SQL injection through the filters, upload validation and the lockout;
they write `docs/security-test-results.md`.

Queued work is listed in `docs/design-system.md` and the pull requests.
