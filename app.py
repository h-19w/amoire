"""
Amoire — Digital Wardrobe & Outfit Planner
CPS 3740 Final Project

Single-file Flask application on top of the MySQL schema in /sql.

Design notes that matter for the report:

* Every URL exposes the UUID `public_id`, never the auto-increment key.
* Every read/write is filtered by the session's user_id inside the SQL
  itself (`WHERE public_id = %s AND user_id = %s`), not fetched-then-checked.
  A row that belongs to someone else simply returns 404.
* Form fields are allow-listed per table, so `user_id`, `role` and
  `wear_count` can never be set from a request.
* All CRUD goes through one small set of helpers, mirroring the
  "one authorization helper" rule in the security specification.
"""

import os
import re
import uuid
import secrets
from datetime import datetime, timedelta, date
from functools import wraps

import pymysql
from pymysql.cursors import DictCursor
from flask import (
    Flask, g, session, request, redirect, url_for,
    render_template, flash, abort, send_from_directory,
)
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError
from PIL import Image, UnidentifiedImageError

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def load_env(path=os.path.join(BASE_DIR, ".env")):
    """Minimal .env reader so the project needs no python-dotenv dependency."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", secrets.token_hex(32))
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=30)
app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024      # 6 MB request ceiling
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "0") == "1"

UPLOAD_DIR = os.path.join(BASE_DIR, os.environ.get("UPLOAD_ROOT", "uploads"))
DEMO_DIR = os.path.join(BASE_DIR, "demo_images")
ALLOWED_EXT = {"jpg", "jpeg", "png", "webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024

ph = PasswordHasher()

SEASONS = ["Spring", "Summer", "Autumn", "Winter", "All"]
MAX_FAILED = 5
LOCK_MINUTES = 15


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

def get_db():
    if "db" not in g:
        g.db = pymysql.connect(
            host=os.environ.get("DB_HOST", "127.0.0.1"),
            port=int(os.environ.get("DB_PORT", 3306)),
            user=os.environ.get("DB_USER", "amoire_app"),
            password=os.environ.get("DB_PASSWORD", ""),
            database=os.environ.get("DB_NAME", "amoire"),
            charset="utf8mb4",
            cursorclass=DictCursor,
            autocommit=False,
        )
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, params=(), one=False):
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    return (rows[0] if rows else None) if one else rows


def execute(sql, params=()):
    db = get_db()
    with db.cursor() as cur:
        cur.execute(sql, params)
        last = cur.lastrowid
    db.commit()
    return last


# ---------------------------------------------------------------------------
# CSRF — a session token checked on every state-changing request
# ---------------------------------------------------------------------------

def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def check_csrf():
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
        if not sent or not secrets.compare_digest(sent, session.get("csrf", "")):
            abort(400, description="Missing or invalid CSRF token")


@app.after_request
def security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; "
        "form-action 'self'; frame-ancestors 'none'"
    )
    return resp


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

def current_user():
    if "user" in g:
        return g.user
    g.user = None
    uid = session.get("user_id")
    if uid:
        g.user = query(
            "SELECT user_id, public_id, username, email, role FROM app_user WHERE user_id = %s",
            (uid,), one=True,
        )
        if g.user is None:
            session.clear()
    return g.user


app.jinja_env.globals["current_user"] = current_user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            flash("Please sign in to continue.", "info")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        user = query(
            "SELECT * FROM app_user WHERE username = %s", (username,), one=True
        )
        # One generic message for every failure mode.
        generic = "Invalid username or password."
        if user is None:
            flash(generic, "error")
            return render_template("login.html"), 401
        if user["locked_until"] and user["locked_until"] > datetime.now():
            flash("This account is temporarily locked. Try again later.", "error")
            return render_template("login.html"), 401
        try:
            ph.verify(user["password_hash"], password)
            ok = True
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            ok = False
        if not ok:
            fails = user["failed_login_count"] + 1
            locked = None
            if fails >= MAX_FAILED:
                locked = datetime.now() + timedelta(minutes=LOCK_MINUTES)
            execute(
                "UPDATE app_user SET failed_login_count = %s, locked_until = %s WHERE user_id = %s",
                (fails, locked, user["user_id"]),
            )
            flash(generic, "error")
            return render_template("login.html"), 401

        execute(
            "UPDATE app_user SET failed_login_count = 0, locked_until = NULL WHERE user_id = %s",
            (user["user_id"],),
        )
        session.clear()                     # session fixation defence
        session["user_id"] = user["user_id"]
        session["csrf"] = secrets.token_urlsafe(32)
        session.permanent = True
        nxt = request.args.get("next", "")
        if nxt.startswith("/") and not nxt.startswith("//"):
            return redirect(nxt)
        return redirect(url_for("dashboard"))
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        errors = []
        if not re.fullmatch(r"[A-Za-z0-9_]{3,50}", username):
            errors.append("Username must be 3-50 letters, digits or underscores.")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}", email):
            errors.append("Enter a valid email address.")
        if len(password) < 10:
            errors.append("Password must be at least 10 characters.")
        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("register.html"), 400
        try:
            execute(
                "INSERT INTO app_user (username, email, password_hash) VALUES (%s, %s, %s)",
                (username, email, ph.hash(password)),
            )
        except pymysql.err.IntegrityError:
            flash("That username or email is already registered.", "error")
            return render_template("register.html"), 400
        flash("Account created. Please sign in.", "info")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Signed out.", "info")
    return redirect(url_for("dashboard"))


# ---------------------------------------------------------------------------
# Ownership helper — the single place authorization happens
# ---------------------------------------------------------------------------

def get_owned_or_404(table, public_id, columns="*"):
    """Return the row if it belongs to the session user, else 404."""
    user = current_user()
    if user is None:
        abort(404)
    row = query(
        f"SELECT {columns} FROM {table} WHERE public_id = %s AND user_id = %s",
        (public_id, user["user_id"]), one=True,
    )
    if row is None:
        abort(404)
    return row


# ---------------------------------------------------------------------------
# Table metadata — drives the generic list and record screens
# ---------------------------------------------------------------------------

TABLE_META = {
    "clothing_item": {
        "title": "Clothing items",
        "list_sql": """
            SELECT ci.public_id, ci.name, c.name AS category, ci.colour, ci.season,
                   ci.style, ci.price, ci.wear_count, ci.image_path
              FROM clothing_item ci
              JOIN category c ON c.category_id = ci.category_id
             WHERE ci.user_id = %s
        """,
        "search": ["ci.name", "ci.colour", "ci.tags", "ci.style"],
        "order": "ORDER BY ci.wear_count DESC, ci.name",
        "columns": [("name", "Name"), ("category", "Category"),
                    ("colour", "Colour"), ("season", "Season"),
                    ("wear_count", "Wears")],
        "new_route": "item_new",
        "edit_route": "item_edit",
        "delete_route": "item_delete",
        "view": "grid",
    },
    "outfit": {
        "title": "Outfits",
        "list_sql": """
            SELECT o.public_id, o.name, o.occasion, o.created_at,
                   COUNT(DISTINCT oi.item_id) AS pieces,
                   COUNT(DISTINCT wh.wear_id) AS times_worn
              FROM outfit o
              LEFT JOIN outfit_item oi ON oi.outfit_id = o.outfit_id
              LEFT JOIN wear_history wh ON wh.outfit_id = o.outfit_id
             WHERE o.user_id = %s
        """,
        "search": ["o.name", "o.occasion"],
        "order": "GROUP BY o.outfit_id ORDER BY o.name",
        "columns": [("name", "Name"), ("occasion", "Occasion"),
                    ("pieces", "Pieces"), ("times_worn", "Worn")],
        "new_route": "outfit_new",
        "edit_route": "outfit_edit",
        "delete_route": "outfit_delete",
        "view": "table",
    },
    "wear_history": {
        "title": "Wear history",
        "list_sql": """
            SELECT wh.public_id, wh.worn_date, o.name AS outfit, wh.notes
              FROM wear_history wh
              JOIN outfit o ON o.outfit_id = wh.outfit_id
             WHERE wh.user_id = %s
        """,
        "search": ["o.name", "wh.notes"],
        "order": "ORDER BY wh.worn_date DESC",
        "columns": [("worn_date", "Date"), ("outfit", "Outfit"), ("notes", "Notes")],
        "new_route": "wear_new",
        "edit_route": None,
        "delete_route": "wear_delete",
        "view": "table",
    },
    "category": {
        "title": "Categories",
        "list_sql": """
            SELECT category_id AS public_id, name, kind
              FROM category
        """,
        "search": ["name", "kind"],
        "order": "ORDER BY name",
        "columns": [("name", "Name"), ("kind", "Kind")],
        "new_route": None,
        "edit_route": None,
        "delete_route": None,
        "view": "table",
        "global": True,
    },
}

# Fields a record form may accept. Anything not listed here can never be
# written from a request (mass-assignment defence).
FIELD_META = {
    "clothing_item": [
        ("name", "Name", "text", True, ""),
        ("category_id", "Category", "select", True, "category"),
        ("colour", "Colour", "text", True, ""),
        ("season", "Season", "select", True, ["Spring", "Summer", "Autumn", "Winter", "All"]),
        ("style", "Style", "text", False, ""),
        ("tags", "Tags (comma separated)", "text", False, ""),
        ("price", "Price", "number", True, ""),
    ],
    "outfit": [
        ("name", "Name", "text", True, ""),
        ("occasion", "Occasion", "text", False, ""),
    ],
    "wear_history": [
        ("outfit_id", "Outfit", "select", True, "outfit"),
        ("worn_date", "Date worn", "date", True, ""),
        ("notes", "Notes", "text", False, ""),
    ],
}


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@app.route("/")
def dashboard():
    user = current_user()
    if user is None:
        return render_template("landing.html")

    uid = user["user_id"]
    kpi = query(
        """
        SELECT COUNT(*)                                   AS total_items,
               SUM(CASE WHEN wear_count > 0 THEN 1 ELSE 0 END) AS worn_items,
               ROUND(AVG(CASE WHEN wear_count > 0
                              THEN price / wear_count END), 2) AS cost_per_wear,
               SUM(wear_count)                             AS total_wears
          FROM clothing_item WHERE user_id = %s
        """, (uid,), one=True,
    ) or {}

    # Refresh the cursor output before reading it.
    with get_db().cursor() as cur:
        cur.callproc("sp_flag_dormant", (uid, 90))
    get_db().commit()

    dormant = query(
        """SELECT d.item_id, d.last_worn, d.days_idle, ci.name, ci.image_path, ci.public_id
             FROM dormant_item d
             JOIN clothing_item ci ON ci.item_id = d.item_id
            WHERE d.user_id = %s
            ORDER BY d.days_idle DESC""", (uid,),
    )
    recent = query(
        """SELECT wh.worn_date, o.name AS outfit, o.public_id
             FROM wear_history wh JOIN outfit o ON o.outfit_id = wh.outfit_id
            WHERE wh.user_id = %s ORDER BY wh.worn_date DESC LIMIT 5""", (uid,),
    )
    most_worn = query(
        """SELECT name, wear_count, public_id FROM clothing_item
            WHERE user_id = %s AND wear_count > 0
            ORDER BY wear_count DESC LIMIT 5""", (uid,),
    )
    closet = query(
        """SELECT public_id, name, image_path FROM clothing_item
            WHERE user_id = %s ORDER BY created_at DESC LIMIT 8""", (uid,),
    )
    outfit_today = query(
        """SELECT o.public_id, o.name, o.occasion,
                  COUNT(DISTINCT oi.item_id) AS pieces,
                  COUNT(DISTINCT wh.wear_id) AS times_worn
             FROM outfit o
             LEFT JOIN outfit_item oi ON oi.outfit_id = o.outfit_id
             LEFT JOIN wear_history wh ON wh.outfit_id = o.outfit_id
            WHERE o.user_id = %s GROUP BY o.outfit_id
            ORDER BY RAND() LIMIT 1""", (uid,), one=True,
    )

    total = kpi.get("total_items") or 0
    util = round(100 * (kpi.get("worn_items") or 0) / total) if total else 0

    return render_template(
        "dashboard.html", kpi=kpi, util=util, dormant=dormant,
        recent=recent, most_worn=most_worn, closet=closet,
        outfit_today=outfit_today,
    )


# ---------------------------------------------------------------------------
# Generic list view (the "continuous form" required for every table)
# ---------------------------------------------------------------------------

@app.route("/t/<table_name>")
@login_required
def table_list(table_name):
    meta = TABLE_META.get(table_name)
    if meta is None:
        abort(404)

    user = current_user()
    sql = meta["list_sql"]
    params = []
    if not meta.get("global"):
        params.append(user["user_id"])

    q = (request.args.get("q") or "").strip()
    if q:
        like = f"%{q}%"
        clauses = " OR ".join(f"{col} LIKE %s" for col in meta["search"])
        sql = sql + (" AND " if "WHERE" in sql else " WHERE ") + f"({clauses})"
        params.extend([like] * len(meta["search"]))

    sql = sql + " " + meta["order"]
    rows = query(sql, tuple(params))
    return render_template("list.html", meta=meta, rows=rows,
                           table_name=table_name, q=q)


# ---------------------------------------------------------------------------
# Clothing items — dedicated routes because of the image upload
# ---------------------------------------------------------------------------

@app.route("/items/new", methods=["GET", "POST"])
@login_required
def item_new():
    return _item_form(None)


@app.route("/items/<public_id>/edit", methods=["GET", "POST"])
@login_required
def item_edit(public_id):
    item = get_owned_or_404("clothing_item", public_id)
    return _item_form(item)


def _item_form(item):
    user = current_user()
    categories = query("SELECT category_id, name FROM category ORDER BY name")
    errors = []

    if request.method == "POST":
        data = _read_item_form(errors)
        image_path = item["image_path"] if item else None
        upload = request.files.get("image")
        if upload and upload.filename:
            image_path = _store_image(upload, errors)
        elif item is None:
            errors.append("A photo is required.")

        if not errors:
            try:
                if item is None:
                    execute(
                        """INSERT INTO clothing_item
                           (user_id, category_id, name, colour, season, style, tags, image_path, price)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                        (user["user_id"], data["category_id"], data["name"], data["colour"],
                         data["season"], data["style"], data["tags"], image_path, data["price"]),
                    )
                else:
                    execute(
                        """UPDATE clothing_item SET category_id=%s, name=%s, colour=%s,
                                  season=%s, style=%s, tags=%s, image_path=%s, price=%s
                            WHERE item_id=%s AND user_id=%s""",
                        (data["category_id"], data["name"], data["colour"], data["season"],
                         data["style"], data["tags"], image_path, data["price"],
                         item["item_id"], user["user_id"]),
                    )
                flash("Item saved.", "success")
                return redirect(url_for("table_list", table_name="clothing_item"))
            except pymysql.err.IntegrityError as exc:
                errors.append(_friendly_integrity_error(exc))

    return render_template(
        "item_form.html", item=item, categories=categories, seasons=SEASONS,
        errors=errors, form=request.form,
    ), (400 if errors and request.method == "POST" else 200)


def _read_item_form(errors):
    f = request.form
    name = (f.get("name") or "").strip()
    colour = (f.get("colour") or "").strip()
    season = f.get("season") or ""
    style = (f.get("style") or "").strip() or None
    tags = (f.get("tags") or "").strip() or None
    try:
        category_id = int(f.get("category_id") or 0)
    except ValueError:
        category_id = 0
    try:
        price = float(f.get("price") or 0)
    except ValueError:
        price = -1

    if not (1 <= len(name) <= 80):
        errors.append("Name is required (max 80 characters).")
    if not (1 <= len(colour) <= 30):
        errors.append("Colour is required.")
    if season not in SEASONS:
        errors.append("Choose a valid season.")
    if category_id <= 0:
        errors.append("Choose a category.")
    if price < 0:
        errors.append("Price must be zero or more.")

    return dict(name=name, colour=colour, season=season, style=style,
                tags=tags, category_id=category_id, price=price)


def _store_image(upload, errors):
    """Validate by content, re-encode, store with a random name."""
    raw = upload.read()
    if len(raw) > MAX_IMAGE_BYTES:
        errors.append("Image must be 5 MB or smaller.")
        return None
    try:
        img = Image.open(_bytes_io(raw))
        img.verify()
        img = Image.open(_bytes_io(raw))       # reopen after verify
    except (UnidentifiedImageError, OSError):
        errors.append("That file is not a readable image.")
        return None
    if img.format and img.format.lower() not in ("jpeg", "png", "webp"):
        errors.append("Only JPG, PNG or WebP images are accepted.")
        return None
    img = img.convert("RGB")
    img.thumbnail((1200, 1200))
    name = f"{uuid.uuid4().hex}.jpg"
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    img.save(os.path.join(UPLOAD_DIR, name), "JPEG", quality=85, optimize=True)
    return f"uploads/{name}"


def _bytes_io(raw):
    from io import BytesIO
    return BytesIO(raw)


def _friendly_integrity_error(exc):
    msg = str(exc)
    if "uq_outfit_name" in msg:
        return "You already have an outfit with that name."
    if "uq_wear_once" in msg:
        return "You already logged that outfit for that date."
    if "ck_" in msg:
        return "One of the values is outside the allowed range."
    if "foreign key" in msg.lower():
        return "A referenced record does not exist."
    return "That record could not be saved because it conflicts with an existing one."


@app.route("/items/<public_id>/delete", methods=["POST"])
@login_required
def item_delete(public_id):
    item = get_owned_or_404("clothing_item", public_id)
    execute("DELETE FROM clothing_item WHERE item_id = %s AND user_id = %s",
            (item["item_id"], current_user()["user_id"]))
    _remove_image_file(item["image_path"])
    flash("Item deleted.", "info")
    return redirect(url_for("table_list", table_name="clothing_item"))


def _remove_image_file(image_path):
    if not image_path:
        return
    full = os.path.realpath(os.path.join(BASE_DIR, image_path))
    if full.startswith(os.path.realpath(UPLOAD_DIR)) and os.path.isfile(full):
        os.remove(full)


# ---------------------------------------------------------------------------
# Media — images are never served from a public folder
# ---------------------------------------------------------------------------

@app.route("/media/<public_id>")
@login_required
def media(public_id):
    item = get_owned_or_404("clothing_item", public_id, "public_id, image_path")
    full = os.path.realpath(os.path.join(BASE_DIR, item["image_path"]))
    if not full.startswith(os.path.realpath(BASE_DIR)) or not os.path.isfile(full):
        abort(404)
    return send_from_directory(os.path.dirname(full), os.path.basename(full))


# ---------------------------------------------------------------------------
# Outfits — dedicated route because of the many-to-many selection
# ---------------------------------------------------------------------------

@app.route("/outfits/new", methods=["GET", "POST"])
@login_required
def outfit_new():
    return _outfit_form(None)


@app.route("/outfits/<public_id>/edit", methods=["GET", "POST"])
@login_required
def outfit_edit(public_id):
    outfit = get_owned_or_404("outfit", public_id)
    return _outfit_form(outfit)


def _outfit_form(outfit):
    user = current_user()
    uid = user["user_id"]
    items = query(
        """SELECT public_id, item_id, name, colour, season, image_path
             FROM clothing_item WHERE user_id = %s ORDER BY name""", (uid,),
    )
    selected = set()
    if outfit:
        selected = {r["item_public_id"] for r in query(
            """SELECT ci.public_id AS item_public_id
                 FROM outfit_item oi JOIN clothing_item ci ON ci.item_id = oi.item_id
                WHERE oi.outfit_id = %s""", (outfit["outfit_id"],),
        )}
    errors = []

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        occasion = (request.form.get("occasion") or "").strip() or None
        chosen = request.form.getlist("items")

        if not (1 <= len(name) <= 80):
            errors.append("Name is required (max 80 characters).")
        if not chosen:
            errors.append("Pick at least one item.")

        # Every submitted item must belong to this user. Reject the whole
        # request if even one does not.
        owned = {}
        if chosen:
            placeholders = ",".join(["%s"] * len(chosen))
            rows = query(
                f"""SELECT item_id, public_id FROM clothing_item
                     WHERE user_id = %s AND public_id IN ({placeholders})""",
                (uid, *chosen),
            )
            owned = {r["public_id"]: r["item_id"] for r in rows}
            if len(owned) != len(chosen):
                abort(404)

        if not errors:
            try:
                if outfit is None:
                    outfit_id = execute(
                        "INSERT INTO outfit (user_id, name, occasion) VALUES (%s,%s,%s)",
                        (uid, name, occasion),
                    )
                else:
                    outfit_id = outfit["outfit_id"]
                    execute(
                        "UPDATE outfit SET name=%s, occasion=%s WHERE outfit_id=%s AND user_id=%s",
                        (name, occasion, outfit_id, uid),
                    )
                    execute("DELETE FROM outfit_item WHERE outfit_id=%s", (outfit_id,))
                for item_id in owned.values():
                    execute("INSERT INTO outfit_item (outfit_id, item_id) VALUES (%s,%s)",
                            (outfit_id, item_id))
                flash("Outfit saved.", "success")
                return redirect(url_for("table_list", table_name="outfit"))
            except pymysql.err.IntegrityError as exc:
                errors.append(_friendly_integrity_error(exc))

    return render_template(
        "outfit_form.html", outfit=outfit, items=items,
        selected=selected, errors=errors, form=request.form,
    ), (400 if errors and request.method == "POST" else 200)


@app.route("/outfits/<public_id>/delete", methods=["POST"])
@login_required
def outfit_delete(public_id):
    outfit = get_owned_or_404("outfit", public_id)
    execute("DELETE FROM outfit WHERE outfit_id = %s AND user_id = %s",
            (outfit["outfit_id"], current_user()["user_id"]))
    flash("Outfit deleted.", "info")
    return redirect(url_for("table_list", table_name="outfit"))


# ---------------------------------------------------------------------------
# Wear log — the trigger does the counting
# ---------------------------------------------------------------------------

@app.route("/wear/new", methods=["GET", "POST"])
@login_required
def wear_new():
    user = current_user()
    uid = user["user_id"]
    outfits = query("SELECT public_id, name FROM outfit WHERE user_id = %s ORDER BY name", (uid,))
    errors = []

    if request.method == "POST":
        outfit_public = request.form.get("outfit_id") or ""
        worn = request.form.get("worn_date") or ""
        notes = (request.form.get("notes") or "").strip() or None

        outfit = query(
            "SELECT outfit_id, name FROM outfit WHERE public_id = %s AND user_id = %s",
            (outfit_public, uid), one=True,
        )
        if outfit is None:
            abort(404)
        try:
            worn_date = datetime.strptime(worn, "%Y-%m-%d").date()
        except ValueError:
            worn_date = None
            errors.append("Enter a valid date.")
        if worn_date and worn_date > date.today():
            errors.append("You cannot log a future date.")

        if not errors:
            try:
                execute(
                    "INSERT INTO wear_history (user_id, outfit_id, worn_date, notes) VALUES (%s,%s,%s,%s)",
                    (uid, outfit["outfit_id"], worn_date, notes),
                )
                flash(f"Logged “{outfit['name']}”. Wear counts updated.", "success")
                return redirect(url_for("dashboard"))
            except pymysql.err.IntegrityError as exc:
                errors.append(_friendly_integrity_error(exc))

    return render_template("wear_form.html", outfits=outfits, errors=errors,
                           today=date.today().isoformat(), form=request.form), (
        400 if errors and request.method == "POST" else 200)


@app.route("/wear/quick/<outfit_public_id>", methods=["POST"])
@login_required
def wear_quick(outfit_public_id):
    uid = current_user()["user_id"]
    outfit = query("SELECT outfit_id, name FROM outfit WHERE public_id = %s AND user_id = %s",
                   (outfit_public_id, uid), one=True)
    if outfit is None:
        abort(404)
    try:
        execute(
            "INSERT INTO wear_history (user_id, outfit_id, worn_date) VALUES (%s,%s,%s)",
            (uid, outfit["outfit_id"], date.today()),
        )
        flash(f"Logged “{outfit['name']}” for today.", "success")
    except pymysql.err.IntegrityError:
        flash("That outfit is already logged for today.", "info")
    return redirect(url_for("dashboard"))


@app.route("/wear/<public_id>/delete", methods=["POST"])
@login_required
def wear_delete(public_id):
    row = get_owned_or_404("wear_history", public_id)
    execute("DELETE FROM wear_history WHERE wear_id = %s AND user_id = %s",
            (row["wear_id"], current_user()["user_id"]))
    flash("Wear record deleted. Wear counts were not rolled back.", "info")
    return redirect(url_for("table_list", table_name="wear_history"))


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

@app.route("/reports/wear")
@login_required
def report_wear():
    uid = current_user()["user_id"]
    rows = query(
        """SELECT name, category_name, colour, season, wear_count, price,
                  last_worn, cost_per_wear
             FROM v_item_wear_stats
            WHERE user_id = %s
            ORDER BY wear_count DESC, name""", (uid,),
    )
    summary = query(
        """SELECT COUNT(*) AS total_items,
                  SUM(ever_worn) AS worn_items,
                  SUM(CASE WHEN wear_count = 0 THEN 1 ELSE 0 END) AS never_worn
             FROM v_item_wear_stats WHERE user_id = %s""", (uid,), one=True,
    )
    return render_template("report_wear.html", rows=rows, summary=summary,
                           generated=datetime.now().strftime("%Y-%m-%d %H:%M"))


@app.route("/reports/outfits")
@login_required
def report_outfits():
    uid = current_user()["user_id"]
    outfits = query(
        """SELECT o.public_id, o.name, o.occasion,
                  COUNT(DISTINCT wh.wear_id) AS times_worn
             FROM outfit o
             LEFT JOIN wear_history wh ON wh.outfit_id = o.outfit_id
            WHERE o.user_id = %s
            GROUP BY o.outfit_id ORDER BY times_worn DESC, o.name""", (uid,),
    )
    pieces = query(
        """SELECT outfit_public_id, item_name, colour, category_name, image_path, item_public_id
             FROM v_outfit_details WHERE user_id = %s
            ORDER BY outfit_name, item_name""", (uid,),
    )
    by_outfit = {}
    for p in pieces:
        by_outfit.setdefault(p["outfit_public_id"], []).append(p)
    return render_template("report_outfits.html", outfits=outfits,
                           by_outfit=by_outfit,
                           generated=datetime.now().strftime("%Y-%m-%d %H:%M"))


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------

@app.errorhandler(404)
def not_found(_):
    return render_template("404.html"), 404


@app.errorhandler(400)
def bad_request(err):
    return render_template("400.html", message=getattr(err, "description", "")), 400


if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", 5000)))
