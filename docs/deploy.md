# Deploying to PythonAnywhere

The app needs MySQL, a writable disk for the uploads, and nothing else. That is
why PythonAnywhere suits it: the database is included and the disk is persistent,
so photographs and wear history survive a reload. A container host with an
ephemeral filesystem would drop every uploaded photo on the next deploy.

---

## 1. Account and web app

1. Register at pythonanywhere.com (the free plan is enough).
2. **Web → Add a new web app → Flask → Python 3.12**.
3. Note the address: `yourname.pythonanywhere.com`.

## 2. Database

1. **Databases → MySQL → Create**. Note the three values:
   - database name, `yourname$amoire`
   - username, `yourname`
   - host, `yourname.mysql.pythonanywhere.com`
   - and the password you set.

2. Open a **Bash console** and load the schema files, in this order:

```bash
cd ~/amoire
mysql -u yourname -h yourname.mysql.pythonanywhere.com -p 'yourname$amoire' < sql/schema.sql
mysql -u yourname -h yourname.mysql.pythonanywhere.com -p 'yourname$amoire' < sql/views.sql
mysql -u yourname -h yourname.mysql.pythonanywhere.com -p 'yourname$amoire' < sql/routines.sql
mysql -u yourname -h yourname.mysql.pythonanywhere.com -p 'yourname$amoire' < sql/seed.sql
mysql -u yourname -h yourname.mysql.pythonanywhere.com -p 'yourname$amoire' < sql/seed_demo_wardrobe.sql
```

Routines need the `log_bin_trust_function_creators` setting on some hosts. If
`sql/routines.sql` is refused, run `SET GLOBAL log_bin_trust_function_creators = 1;`
as the database user first.

## 3. Code

```bash
cd ~
git clone https://github.com/h-19w/amoire.git
cd amoire
python3.12 -m venv venv312
./venv312/bin/pip install -r requirements.txt
```

## 4. Environment

```bash
cp .env.example .env
nano .env
```

```ini
FLASK_SECRET_KEY=<a long random string>
DATABASE_HOST=yourname.mysql.pythonanywhere.com
DATABASE_PORT=3306
DATABASE_NAME=yourname$amoire
DATABASE_USER=yourname
DATABASE_PASSWORD=<the database password>
UPLOAD_DIRECTORY=uploads
SESSION_DIRECTORY=uploads/.sessions
COOKIE_SECURE=true
```

`COOKIE_SECURE=true` because the site is served over HTTPS.

## 5. Wire the web app

In **Web → Code**, set:

| Field | Value |
|---|---|
| Source code | `/home/yourname/amoire` |
| Working directory | `/home/yourname/amoire` |
| Virtualenv | `/home/yourname/amoire/venv312` |

In **Web → WSGI configuration file**, replace the contents with:

```python
import sys, os
path = "/home/yourname/amoire"
if path not in sys.path:
    sys.path.insert(0, path)
os.chdir(path)
from wsgi import application
```

`wsgi.py` in the repository creates the upload and session directories before
importing the app, which is what a fresh host needs.

## 6. Reload and check

Press **Reload**, then open `https://yourname.pythonanywhere.com`.

- the landing page should render with its garment photographs
- `demo_user_4` / `DemoPass!2026` should sign in
- add a piece with a photo: it should be cut out and appear on the plate

### If something is wrong

| Symptom | Cause |
|---|---|
| 502, "Error code: undefined" | the WSGI file still points at the default Flask app; check step 5 |
| every page 500s | `.env` is missing, or the database name has no `$` |
| login works, then you are signed out | `SESSION_DIRECTORY` is not writable |
| photographs 404 | `UPLOAD_DIRECTORY` not created; `wsgi.py` does this, check it is the file being imported |

## 7. The repository's website field

Only a repository **admin** can set it. With the `h-19w` account:

`Settings → About → Website` → `https://yourname.pythonanywhere.com`
