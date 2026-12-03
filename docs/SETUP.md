# Setup — run the project on your own machine

Everything below assumes you have cloned the repository and are in its root.

## 1. MySQL

You need **MySQL 8.0.31 or newer** (the schema uses `CHECK` constraints and the
queries use `INTERSECT` / `EXCEPT`).

```bash
mysql --version      # check
```

Create the database and load everything:

```bash
# 1. copy the env template and fill in your own MySQL credentials
cp .env.example .env
#    edit .env -> DB_USER / DB_PASSWORD

# 2. build schema, views, routines and demo data
./tools/setup_db.sh
```

`setup_db.sh` runs these four files in this order:

| file | what it creates |
|---|---|
| `sql/01_schema.sql` | 7 tables, constraints, indexes |
| `sql/02_views.sql` | `v_item_wear_stats`, `v_outfit_details` |
| `sql/03_routines.sql` | 3 triggers + the `sp_flag_dormant` cursor procedure |
| `sql/04_seed.sql` | demo users, items, outfits and wear history |

**Order matters**: the triggers must exist before the seed runs, because the
seed never writes `wear_count` — `trg_wear_after_insert` computes it.

## 2. Python

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## 3. Run

```bash
python app.py
```

Open <http://127.0.0.1:5000>.

## 4. Demo accounts

| username | password | data |
|---|---|---|
| `demo_a` | `DemoPass!2026` | 12 items, 5 outfits, full wear history |
| `demo_b` | `DemoPass!2026` | 3 items, 1 outfit — used for the IDOR tests |
| `admin`  | `DemoPass!2026` | role = admin |

`demo_b` exists so the security tests have a second user's data to attack.

## 5. Where the images live

| folder | committed? | contents |
|---|---|---|
| `demo_images/` | **yes** | the 12 demo photos referenced by `seed.sql` |
| `uploads/` | no (git-ignored) | real uploads, written by the application |

`seed.sql` stores `image_path = 'demo_images/item_01.jpg'`. The application
never serves a file path directly: every image goes through
`/media/<public_id>`, which checks ownership first.

## 6. Useful checks

```bash
# connection only
./tools/setup_db.sh --check

# application smoke test (25 checks, including IDOR and CSRF)
PYTHONPATH=. ./venv/bin/python tools/smoke_test.py
```

## Troubleshooting

**`Access denied for user`** — the credentials in `.env` do not match your
MySQL. Reset the root password if you have forgotten it:

```bash
brew services stop mysql
/opt/homebrew/opt/mysql/bin/mysqld_safe --skip-grant-tables &
sleep 5
mysql -u root -e "FLUSH PRIVILEGES; ALTER USER 'root'@'localhost' IDENTIFIED BY 'NewPass!';"
mysqladmin -u root -p'NewPass!' shutdown
brew services start mysql
```

**`Table 'amoire.clothing_item' doesn't exist`** — the SQL scripts were not run,
or ran in the wrong order. Run `./tools/setup_db.sh` again.

**Images do not appear** — check that `demo_images/item_01.jpg` … `item_12.jpg`
exist and that `image_path` in the database matches those names exactly.
