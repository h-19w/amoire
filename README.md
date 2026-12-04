# Amoire — Digital Wardrobe & Outfit Planner

A Flask and MySQL course project for cataloguing clothing, assembling outfits, logging wear history, and reviewing wardrobe use. Accounts are isolated: application lookups scope personal records to the signed-in user.

## Features

- Account registration and login with Werkzeug password hashing, CSRF tokens, and a 15-minute lock after five failed sign-in attempts.
- Clothing catalog with private photo uploads, category, colour, season, style, tags, price, search, and edit/delete.
- Outfit builder linking a user's own clothing items.
- Wear logging and a dashboard with utilisation, cost-per-wear, recent logs, most-worn items, and items idle for 90 days.
- Printable wear-frequency and outfit reports.
- MySQL views, a wear-count trigger, date/ownership trigger checks, and a cursor-based stored procedure for idle items.

## Requirements

- Python 3.10+
- MySQL 8.0 (or compatible MariaDB version with views, triggers, and stored procedures)

## Run locally

1. Create and activate a virtual environment, then install dependencies:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Create a local MySQL account/database and load the schema. The script creates the `amoire` database and starter categories:

   ```powershell
   mysql -u root -p < schema.sql
   ```

3. Copy `.env.example` to `.env`; set `SECRET_KEY` to a random secret and configure the MySQL connection values. Keep `.env` private and out of Git.

4. Start the app:

   ```powershell
   python app.py
   ```

   Open http://127.0.0.1:5000 and register an account. Uploads are stored in the local `uploads/` directory and are not publicly served; images are delivered only after ownership is checked.

## Database notes

`schema.sql` defines `USER`, `CATEGORY`, `CLOTHING_ITEM`, `OUTFIT`, `OUTFIT_ITEM`, and `WEAR_HISTORY`, plus `v_item_wear_stats`, `v_outfit_details`, and `sp_flag_unworn_items(user_id)`. Every query against a user-facing view in the application includes the authenticated `user_id`. A wear insert increments each included item's count; deleting an individual wear record decrements those counts.

For the idle-item procedure, call it in a MySQL session with `CALL sp_flag_unworn_items(<user_id>);`. It returns that user's clothing items with no wear in the last 90 days.

## Project layout

- `app.py`: routes, database access, authentication, validation, and reports
- `schema.sql`: database, constraints, views, triggers, stored procedure, starter categories
- `templates/` and `static/`: Jinja pages and CSS
- `demo_images/`: fallback/demo image assets
- `docs/screenshots/`: UI reference screenshots

This is a course demonstration app. Before production use, add deployment-grade secret management, HTTPS, database migrations, stronger upload content inspection, and automated integration coverage.
