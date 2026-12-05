"""Flask application for Amoire; route and template names follow docs/templates-contract.md."""
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from functools import wraps
from pathlib import Path
from uuid import UUID, uuid4

import mysql.connector
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
from dotenv import load_dotenv
from flask import Flask, abort, flash, g, redirect, render_template, request, send_file, session, url_for
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_session import Session
from flask_wtf.csrf import CSRFError, CSRFProtect
from mysql.connector import IntegrityError
from PIL import Image, UnidentifiedImageError

load_dotenv()
app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("FLASK_SECRET_KEY"),
    SESSION_TYPE="filesystem",
    SESSION_FILE_DIR=os.getenv("SESSION_DIRECTORY", "uploads/.sessions"),
    SESSION_PERMANENT=True,
    SESSION_USE_SIGNER=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "false").lower() == "true",
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
    MAX_CONTENT_LENGTH=5 * 1024 * 1024 + 128 * 1024,
    UPLOAD_DIRECTORY=os.getenv("UPLOAD_DIRECTORY", "uploads"),
    DATABASE_CONFIG={
        "host": os.getenv("DATABASE_HOST", "127.0.0.1"),
        "port": int(os.getenv("DATABASE_PORT", "3306")),
        "database": os.getenv("DATABASE_NAME", "amoire"),
        "user": os.getenv("DATABASE_USER", "wardrobe_app"),
        "password": os.getenv("DATABASE_PASSWORD", ""),
        "charset": "utf8mb4",
        "use_unicode": True,
    },
)
if not app.config["SECRET_KEY"]:
    raise RuntimeError("Set FLASK_SECRET_KEY in .env.")
Path(app.config["SESSION_FILE_DIR"]).mkdir(parents=True, exist_ok=True)
UPLOAD_ROOT = Path(app.config["UPLOAD_DIRECTORY"]).resolve()
UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
DEMO_ROOT = (Path(app.root_path) / "demo_images").resolve()
Session(app)
CSRFProtect(app)
limiter = Limiter(get_remote_address, app=app, default_limits=[])
hasher = PasswordHasher()
DUMMY_HASH = hasher.hash("dummy-password-for-timing-only")
SEASONS = ["Spring", "Summer", "Autumn", "Winter", "All"]
KINDS = ["top", "bottom", "dress", "outerwear", "shoes", "accessory"]
COMMON_PASSWORDS = {"password123", "qwerty12345", "1234567890", "iloveyou123", "admin12345"}
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,50}$")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def connect_db():
    return mysql.connector.connect(**app.config["DATABASE_CONFIG"])


def one(sql, params=()):
    with connect_db() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        return cur.fetchone()


def all_rows(sql, params=()):
    with connect_db() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        return cur.fetchall()


def run(sql, params=()):
    with connect_db() as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()
        return cur.lastrowid


def run_many(sql, rows):
    with connect_db() as conn:
        cur = conn.cursor()
        cur.executemany(sql, rows)
        conn.commit()


def current_user():
    return g.get("current_user")


@app.before_request
def load_user():
    user_id = session.get("user_id")
    if user_id is None:
        g.current_user = None
        return
    if time.time() - session.get("last_seen", time.time()) > 30 * 60:
        session.clear()
        g.current_user = None
        flash("Your session expired. Please sign in again.", "error")
        return
    session["last_seen"] = time.time()
    g.current_user = one(
        "SELECT user_id, public_id, username, email, role, created_at FROM `user` WHERE user_id = %s",
        (user_id,),
    )
    if g.current_user is None:
        session.clear()


@app.context_processor
def template_globals():
    from flask_wtf.csrf import generate_csrf
    return {"current_user": current_user, "csrf_token": generate_csrf}


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user() or current_user()["role"] != "admin":
            abort(404)
        return view(*args, **kwargs)
    return wrapped


def owned(table, public_id, columns="*"):
    try:
        public_id = str(UUID(str(public_id)))
    except (ValueError, TypeError, AttributeError):
        abort(404)
    queries = {
        ("clothing_item", "*"): "SELECT * FROM clothing_item WHERE public_id = %s AND user_id = %s",
        ("clothing_item", "image_path"): "SELECT image_path FROM clothing_item WHERE public_id = %s AND user_id = %s",
        ("outfit", "*"): "SELECT * FROM outfit WHERE public_id = %s AND user_id = %s",
        ("wear_history", "*"): "SELECT * FROM wear_history WHERE public_id = %s AND user_id = %s",
    }
    sql = queries.get((table, columns))
    if not sql:
        raise ValueError("Ownership query not registered")
    row = one(sql, (public_id, current_user()["user_id"]))
    if row is None:
        app.logger.warning("authorization_denied user_id=%s path=%s", current_user()["user_id"], request.path)
        abort(404)
    return row


def text_value(value, label, limit, required=False):
    value = (value or "").strip()
    if required and not value:
        raise ValueError(label + " is required.")
    if len(value) > limit:
        raise ValueError(label + " is too long.")
    return value or None


def uuid_value(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        abort(404)


def owned_item_ids(public_ids):
    if len(public_ids) > 100:
        raise ValueError("An outfit can contain at most 100 pieces.")
    ids = [uuid_value(value) for value in public_ids]
    if len(set(ids)) != len(ids):
        raise ValueError("An item can only appear once in an outfit.")
    result = []
    for public_id in ids:
        row = one("SELECT item_id FROM clothing_item WHERE public_id = %s AND user_id = %s",
                  (public_id, current_user()["user_id"]))
        if row is None:
            abort(404)
        result.append(row["item_id"])
    return result


def _border_is_white(image, light=235, minimum_fraction=0.55):
    """True when most of the frame edge is light.

    A plain average is not enough: a garment rotated on the sheet reaches the
    edge and drags the spread down, so this looks at what share of the border
    is light instead. A photograph with a table or a wall behind it fails here.
    """
    rgb = image.convert("RGB")
    w, h = rgb.size
    step = max(1, min(w, h) // 96)
    samples = []
    for x in range(0, w, step):
        samples.append(rgb.getpixel((x, 0)))
        samples.append(rgb.getpixel((x, h - 1)))
    for y in range(0, h, step):
        samples.append(rgb.getpixel((0, y)))
        samples.append(rgb.getpixel((w - 1, y)))
    brightness = sorted((r + g + b) / 3 for r, g, b in samples)
    median = brightness[len(brightness) // 2]
    share_light = sum(1 for value in brightness if value >= light) / len(brightness)
    return median >= 225 and share_light >= minimum_fraction


def cut_out_background(image):
    """Remove the light background connected to the frame edge; RGBA or None.

    Not AI segmentation: the background is found by flooding inward from every
    light border pixel, so white inside the garment survives and a garment that
    touches the edge only blocks that one side.
    """
    from PIL import ImageChops, ImageDraw, ImageFilter

    rgb = image.convert("RGB")
    w, h = rgb.size
    sentinel = (255, 0, 255)
    work = rgb.copy()

    seeds = []
    step = max(1, min(w, h) // 64)
    for x in range(0, w, step):
        seeds += [(x, 0), (x, h - 1)]
    for y in range(0, h, step):
        seeds += [(0, y), (w - 1, y)]

    for xy in seeds:
        pixel = work.getpixel(xy)
        if pixel == sentinel:
            continue
        if sum(pixel) / 3 < 225:
            continue
        ImageDraw.floodfill(work, xy, sentinel, thresh=26)

    difference = ImageChops.difference(work, Image.new("RGB", (w, h), sentinel)).convert("L")
    alpha = difference.point(lambda value: 0 if value == 0 else 255)
    alpha = alpha.filter(ImageFilter.GaussianBlur(0.7))
    alpha = alpha.point(lambda value: 0 if value < 24 else (255 if value > 232 else value))

    box = alpha.getbbox()
    if not box:
        return None
    coverage = (box[2] - box[0]) * (box[3] - box[1]) / float(w * h)
    if coverage < 0.15:
        return None

    rgb, alpha = rgb.crop(box), alpha.crop(box)
    cw, ch = rgb.size
    side = max(cw, ch)
    margin = int(side * 0.06)
    canvas = Image.new("RGBA", (side + 2 * margin, side + 2 * margin), (0, 0, 0, 0))
    canvas.paste(rgb, ((canvas.width - cw) // 2, (canvas.height - ch) // 2), alpha)
    canvas.thumbnail((900, 900), Image.LANCZOS)
    return canvas


def save_image(upload):
    if upload is None or not upload.filename:
        return None
    raw = upload.stream.read(5 * 1024 * 1024 + 1)
    if len(raw) > 5 * 1024 * 1024:
        raise ValueError("Photo must be 5 MB or smaller.")
    try:
        from io import BytesIO
        with Image.open(BytesIO(raw)) as image:
            image.verify()
        with Image.open(BytesIO(raw)) as image:
            extensions = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
            fmt = image.format
            if fmt not in extensions:
                raise ValueError("Choose a JPG, PNG, or WebP image.")
            image = image.convert("RGB") if fmt == "JPEG" else image.convert("RGBA")
            filename = str(uuid4()) + "." + extensions[fmt]
            target = (UPLOAD_ROOT / filename).resolve()
            if UPLOAD_ROOT not in target.parents:
                raise ValueError("Invalid upload path.")
            image.save(target, format=fmt, optimize=True)

            # A white-background photograph is stored as a transparent
            # cut-out instead, so the garment reads as a sticker. Anything
            # else keeps its original file, untouched.
            if _border_is_white(image):
                cut = cut_out_background(image)
                if cut is not None:
                    cut_name = str(uuid4()) + ".webp"
                    cut_target = (UPLOAD_ROOT / cut_name).resolve()
                    if UPLOAD_ROOT in cut_target.parents:
                        cut.save(cut_target, format="WEBP", quality=85, method=6)
                        target.unlink(missing_ok=True)
                        return cut_name
            return filename
    except (UnidentifiedImageError, OSError) as error:
        raise ValueError("The selected file is not a valid image.") from error


def remove_image(relative):
    if relative:
        target = (UPLOAD_ROOT / relative).resolve()
        if UPLOAD_ROOT in target.parents and target.is_file():
            target.unlink()


def err(message):
    flash(str(message), "error")


def is_admin():
    return bool(current_user() and current_user()["role"] == "admin")


# ---------------------------------------------------------------------------
# Weather and the daily suggestion
#
# Real forecast from Open-Meteo (no API key), with a cached sample in
# static/weather_fallback.json so a demo never depends on the network.
# The suggestion itself is a rule, not a model: pick the least-worn item in
# each slot that suits today's temperature and weather.
# ---------------------------------------------------------------------------

WEATHER_FALLBACK = Path(app.root_path) / "static" / "weather_fallback.json"

SLOTS = {
    "outer":  ["Coats & Jackets"],
    "top":    ["Shirts", "Sweaters", "Tshirts", "Tops"],
    "bottom": ["Trousers"],
    "shoes":  ["Formal Shoes", "Casual Shoes"],
}

# WMO weather codes -> a word we can show
WMO = [(0, "Clear"), (1, "Mostly clear"), (2, "Partly cloudy"), (3, "Cloudy"),
       (45, "Fog"), (48, "Fog"), (51, "Drizzle"), (61, "Rain"), (63, "Rain"),
       (65, "Heavy rain"), (71, "Snow"), (80, "Showers"), (95, "Thunder")]


def _wmo_text(code):
    text = "Cloudy"
    for threshold, label in WMO:
        if code is not None and code >= threshold:
            text = label
    return text


def current_weather():
    """Live forecast if possible, cached sample otherwise."""
    try:
        url = ("https://api.open-meteo.com/v1/forecast"
               "?latitude=39.90&longitude=116.40&current=temperature_2m,weather_code")
        with urllib.request.urlopen(url, timeout=2.5) as response:
            payload = json.loads(response.read().decode("utf-8"))
        now = payload["current"]
        return {
            "city": "Beijing",
            "temp_c": round(float(now["temperature_2m"])),
            "condition": _wmo_text(now.get("weather_code")),
            "source": "live",
        }
    except Exception:
        try:
            with open(WEATHER_FALLBACK, encoding="utf-8") as fh:
                cached = json.load(fh)
            cached["source"] = "cached"
            return cached
        except Exception:
            return None


def _weather_frame(weather):
    """Shared weather reading: the season window, whether it is wet, and a phrase."""
    temp = weather.get("temp_c") or 18
    condition = (weather.get("condition") or "").lower()
    wet = condition in ("rain", "showers", "drizzle", "thunder")
    if temp >= 22:
        seasons = ("Summer", "All")
        phrase = "It is mild"
    elif temp >= 12:
        seasons = ("Spring", "Autumn", "All")
        phrase = "It is cool"
    else:
        seasons = ("Winter", "Autumn", "All")
        phrase = "It is cold"
    return temp, wet, seasons, phrase


def _outfits_for_weather(uid, seasons):
    """Every saved outfit, how much of it suits today, and what is in it."""
    rows = all_rows(
        "SELECT o.public_id AS outfit_id, o.name AS outfit_name, o.occasion, "
        "       ci.public_id AS item_public_id, ci.name AS item_name, ci.season, "
        "       ci.wear_count, ci.image_path "
        "FROM outfit o "
        "JOIN outfit_item oi ON oi.outfit_id = o.outfit_id "
        "JOIN clothing_item ci ON ci.item_id = oi.item_id "
        "WHERE o.user_id = %s ORDER BY o.outfit_id, ci.name",
        (uid,),
    )
    outfits = {}
    for row in rows:
        entry = outfits.setdefault(row["outfit_id"], {
            "name": row["outfit_name"], "occasion": row["occasion"], "items": [],
        })
        entry["items"].append({
            "public_id": row["item_public_id"], "name": row["item_name"],
            "season": row["season"], "wear_count": row["wear_count"],
            "image_path": row["image_path"],
        })
    scored = []
    for entry in outfits.values():
        fit = sum(1 for item in entry["items"] if item["season"] in seasons)
        scored.append({
            "name": entry["name"],
            "items": entry["items"],
            "fit": fit,
            "of": len(entry["items"]),
            "wears": sum(item["wear_count"] for item in entry["items"]),
        })
    # best weather fit first, then the outfit that has been worn least
    scored.sort(key=lambda e: (-e["fit"] / max(e["of"], 1), e["wears"]))
    return scored


def _assemble_for_weather(uid, temp, wet, seasons):
    """Fallback when no saved outfit fits: one least-worn piece per slot."""
    chosen = []
    slots = ["top", "bottom", "shoes"]
    if temp < 20:
        slots.insert(0, "outer")
    for slot in slots:
        names = SLOTS[slot]
        if slot == "shoes" and (wet or temp < 10):
            names = [n for n in names if n != "Casual Shoes"]
        placeholders = ",".join(["%s"] * len(names))
        row = one(
            "SELECT ci.public_id, ci.name, ci.wear_count, ci.image_path "
            "FROM clothing_item ci JOIN category c ON c.category_id = ci.category_id "
            "WHERE ci.user_id = %s AND c.name IN (" + placeholders + ") "
            "AND ci.season IN (" + ",".join(["%s"] * len(seasons)) + ") "
            "ORDER BY ci.wear_count ASC, ci.price ASC LIMIT 1",
            (uid, *names, *seasons),
        )
        if row:
            chosen.append(row)
    return chosen


def suggest_outfit(uid, weather, offset=0):
    """Prefer an outfit the user already built, and say why in two parts."""
    if not weather:
        return None
    temp, wet, seasons, phrase = _weather_frame(weather)

    usable = [e for e in _outfits_for_weather(uid, seasons) if e["fit"] >= max(1, e["of"] // 2)]
    if usable:
        pick = usable[offset % len(usable)]
        items = pick["items"]
        reason = phrase
        if wet:
            reason += " and wet"
        reason += ", and " + str(pick["fit"]) + " of the " + str(pick["of"]) + \
                  " pieces in \u201c" + pick["name"] + "\u201d suit it"
        kind, title = "outfit", pick["name"]
    else:
        items = _assemble_for_weather(uid, temp, wet, seasons)
        if not items:
            return None
        reason = phrase + " today"
        kind, title = "pieces", None

    least = min(items, key=lambda item: item["wear_count"])
    reason += ". Least worn: " + least["name"] + " (" + str(least["wear_count"]) + " wear"
    reason += "" if least["wear_count"] == 1 else "s"
    reason += ")."

    return {"kind": kind, "title": title, "pieces": items, "note": reason}


@app.get("/")
def dashboard():
    if not current_user():
        return render_template("landing.html")
    uid = current_user()["user_id"]
    kpi = one(
        "SELECT COUNT(*) AS total_items, SUM(wear_count > 0) AS worn_items, COALESCE(SUM(wear_count),0) AS total_wears "
        "FROM clothing_item WHERE user_id = %s", (uid,)
    ) or {}
    for key in ("total_items", "worn_items", "total_wears"):
        kpi[key] = kpi.get(key) or 0
    cost = one("SELECT AVG(price / NULLIF(wear_count,0)) AS cost_per_wear FROM clothing_item "
               "WHERE user_id = %s AND wear_count > 0", (uid,))
    kpi["cost_per_wear"] = cost["cost_per_wear"] if cost else None
    util = int(100 * kpi["worn_items"] / kpi["total_items"]) if kpi["total_items"] else 0
    dormant = all_rows(
        "SELECT ci.public_id, ci.name, ci.image_path, s.last_worn, "
        "DATEDIFF(CURDATE(), s.last_worn) AS days_idle FROM clothing_item ci "
        "LEFT JOIN v_item_wear_stats s ON s.item_id = ci.item_id AND s.user_id = ci.user_id "
        "WHERE ci.user_id = %s AND (s.last_worn IS NULL OR s.last_worn <= DATE_SUB(CURDATE(), INTERVAL 90 DAY)) "
        "ORDER BY s.last_worn, ci.name", (uid,)
    )
    recent = all_rows("SELECT wh.worn_date, o.name AS outfit, wh.public_id FROM wear_history wh "
                      "JOIN outfit o ON o.outfit_id = wh.outfit_id AND o.user_id = wh.user_id "
                      "WHERE wh.user_id = %s ORDER BY wh.worn_date DESC, wh.wear_id DESC LIMIT 5", (uid,))
    most_worn = all_rows("SELECT name, wear_count, public_id FROM clothing_item WHERE user_id = %s "
                         "ORDER BY wear_count DESC, name LIMIT 5", (uid,))
    closet = all_rows("SELECT public_id, name, image_path FROM clothing_item WHERE user_id = %s "
                      "ORDER BY created_at DESC LIMIT 8", (uid,))
    outfit_today = one("SELECT o.public_id, o.name, o.occasion, COUNT(DISTINCT oi.item_id) AS pieces, "
                       "(SELECT COUNT(*) FROM wear_history wh WHERE wh.outfit_id = o.outfit_id AND wh.user_id = %s) AS times_worn "
                       "FROM outfit o LEFT JOIN outfit_item oi ON oi.outfit_id = o.outfit_id WHERE o.user_id = %s "
                       "GROUP BY o.outfit_id, o.public_id, o.name, o.occasion ORDER BY times_worn DESC, o.name LIMIT 1",
                       (uid, uid))
    weather = current_weather()
    try:
        suggest_index = max(0, int(request.args.get("suggest", 0)))
    except (TypeError, ValueError):
        suggest_index = 0
    suggestion = suggest_outfit(uid, weather, suggest_index)
    return render_template("dashboard.html", kpi=kpi, util=util, dormant=dormant, recent=recent,
                           weather=weather, suggestion=suggestion, suggest_index=suggest_index,
                           most_worn=most_worn, closet=closet, outfit_today=outfit_today)


@app.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute")
@limiter.limit("5 per 15 minutes", key_func=lambda: get_remote_address() + ":" + request.form.get("username", "")[:50].lower())
def login():
    if current_user():
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username, password = request.form.get("username", "").strip(), request.form.get("password", "")
        row = one("SELECT user_id, username, email, password_hash, role, failed_login_count, locked_until "
                  "FROM `user` WHERE username = %s", (username,))
        encoded = row["password_hash"] if row else DUMMY_HASH
        try:
            hasher.verify(encoded, password)
            valid = row is not None
        except (VerifyMismatchError, VerificationError):
            valid = False
        now = datetime.now()
        locked = bool(row and row.get("locked_until") and row["locked_until"] > now)
        if not valid or locked:
            if row and not locked:
                attempts = (row.get("failed_login_count") or 0) + 1
                lock_until = now + timedelta(minutes=15) if attempts >= 5 else None
                run("UPDATE `user` SET failed_login_count = %s, locked_until = %s WHERE user_id = %s",
                    (attempts, lock_until, row["user_id"]))
            app.logger.warning("login_failure ip=%s", request.remote_addr)
            flash("Invalid username or password", "error")
            return render_template("login.html"), 401
        run("UPDATE `user` SET failed_login_count = 0, locked_until = NULL WHERE user_id = %s", (row["user_id"],))
        session.clear()
        app.session_interface.regenerate(session)
        session.update(user_id=row["user_id"], last_seen=time.time())
        session.permanent = True
        app.logger.info("login_success user_id=%s", row["user_id"])
        target = request.args.get("next", "")
        return redirect(target if target.startswith("/") and not target.startswith("//") else url_for("dashboard"))
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def register():
    if current_user():
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        try:
            if not USERNAME_RE.fullmatch(username):
                raise ValueError("Username must be 3–50 letters, digits or underscores.")
            if not EMAIL_RE.fullmatch(email) or len(email) > 254:
                raise ValueError("Enter a valid email address.")
            if len(password) < 10 or password.lower() in COMMON_PASSWORDS:
                raise ValueError("Password must be at least 10 characters and not commonly used.")
            run("INSERT INTO `user` (public_id, username, email, password_hash, role, failed_login_count) "
                "VALUES (%s, %s, %s, %s, 'user', 0)",
                (str(uuid4()), username, email, hasher.hash(password)))
        except ValueError as error:
            err(error)
            return render_template("register.html"), 400
        except IntegrityError:
            err("Unable to create account with those details.")
            return render_template("register.html"), 409
        flash("Account created. Please sign in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.post("/logout")
@login_required
def logout():
    app.logger.info("logout user_id=%s", current_user()["user_id"])
    session.clear()
    return redirect(url_for("login"))


TABLES = {
    "clothing_item": {
        "title": "Your closet", "view": "grid",
        "columns": [("name", "Name"), ("category_name", "Category"), ("colour", "Colour"), ("season", "Season"), ("wear_count", "Wears")],
        "new_route": "item_new", "edit_route": "item_edit", "delete_route": "item_delete",
        "filters": [
            {"name": "season", "label": "season", "options": SEASONS},
            {"name": "colour", "label": "colour", "options": ["Black", "White", "Navy", "Blue", "Grey", "Brown", "Beige", "Red", "Green"]},
            {"name": "style", "label": "style", "options": ["Casual", "Formal", "Smart casual"]},
        ],
    },
    "outfit": {"title": "Outfits", "view": "table", "columns": [("name", "Name"), ("occasion", "Occasion"), ("piece_count", "Pieces"), ("times_worn", "Times worn")], "new_route": "outfit_new", "edit_route": "outfit_edit", "delete_route": "outfit_delete"},
    "outfit_item": {"title": "Outfit pieces", "view": "table", "columns": [("outfit_name", "Outfit"), ("item_name", "Clothing item")], "new_route": "outfit_item_new", "edit_route": "outfit_item_edit_by_key", "delete_route": "outfit_item_delete_by_key"},
    "wear_history": {"title": "Wear history", "view": "table", "columns": [("outfit_name", "Outfit"), ("worn_date", "Date worn"), ("notes", "Notes")], "new_route": "wear_new", "edit_route": "wear_edit", "delete_route": "wear_delete"},
    "category": {"title": "Categories", "view": "table", "columns": [("name", "Name"), ("kind", "Kind")], "new_route": None, "edit_route": None, "delete_route": None},
    "user": {"title": "Your account", "view": "table", "columns": [("username", "Username"), ("email", "Email"), ("role", "Role"), ("created_at", "Member since")], "new_route": None, "edit_route": "profile", "delete_route": None},
}


@app.get("/t/<table_name>")
@login_required
def table_list(table_name):
    if table_name not in TABLES:
        abort(404)
    uid = current_user()["user_id"]
    q = request.args.get("q", "")[:100]
    pat = "%" + q + "%"
    if table_name == "clothing_item":
        rows = all_rows(
            "SELECT ci.public_id, ci.name, ci.colour, ci.season, ci.style, ci.tags, ci.image_path, ci.wear_count, ci.price, "
            "c.name AS category_name FROM clothing_item ci JOIN category c ON c.category_id = ci.category_id "
            "WHERE ci.user_id = %s AND (%s = '' OR ci.name LIKE %s OR ci.colour LIKE %s OR ci.season LIKE %s OR ci.style LIKE %s OR ci.tags LIKE %s) "
            "AND (%s = '' OR ci.season = %s) AND (%s = '' OR ci.colour = %s) AND (%s = '' OR ci.style = %s) "
            "ORDER BY ci.created_at DESC",
            (uid, q, pat, pat, pat, pat, pat, request.args.get("season", ""), request.args.get("season", ""),
             request.args.get("colour", ""), request.args.get("colour", ""), request.args.get("style", ""), request.args.get("style", "")),
        )
    elif table_name == "outfit":
        rows = all_rows(
            "SELECT o.public_id, o.name, o.occasion, COUNT(DISTINCT oi.item_id) AS piece_count, "
            "(SELECT COUNT(*) FROM wear_history wh WHERE wh.outfit_id = o.outfit_id AND wh.user_id = o.user_id) AS times_worn "
            "FROM outfit o LEFT JOIN outfit_item oi ON oi.outfit_id = o.outfit_id "
            "WHERE o.user_id = %s AND (%s = '' OR o.name LIKE %s OR o.occasion LIKE %s) "
            "GROUP BY o.outfit_id, o.public_id, o.name, o.occasion, o.user_id ORDER BY o.created_at DESC",
            (uid, q, pat, pat),
        )
    elif table_name == "outfit_item":
        rows = all_rows(
            "SELECT CONCAT(o.public_id, ':', ci.public_id) AS public_id, o.name AS outfit_name, ci.name AS item_name FROM outfit_item oi "
            "JOIN outfit o ON o.outfit_id = oi.outfit_id AND o.user_id = %s "
            "JOIN clothing_item ci ON ci.item_id = oi.item_id AND ci.user_id = %s "
            "WHERE o.name LIKE %s OR ci.name LIKE %s ORDER BY o.name, ci.name",
            (uid, uid, pat, pat),
        )
    elif table_name == "wear_history":
        rows = all_rows(
            "SELECT wh.public_id, wh.worn_date, wh.notes, o.name AS outfit_name FROM wear_history wh "
            "JOIN outfit o ON o.outfit_id = wh.outfit_id AND o.user_id = wh.user_id "
            "WHERE wh.user_id = %s AND (%s = '' OR o.name LIKE %s OR wh.notes LIKE %s) ORDER BY wh.worn_date DESC",
            (uid, q, pat, pat),
        )
    elif table_name == "user":
        rows = all_rows("SELECT public_id, username, email, role, created_at FROM `user` WHERE user_id = %s", (uid,))
    else:
        rows = all_rows("SELECT name AS public_id, category_id, name, kind FROM category WHERE (%s = '' OR name LIKE %s) ORDER BY name", (q, pat))
    meta = dict(TABLES[table_name])
    if table_name == "category" and is_admin():
        meta["new_route"] = "category_edit"
        meta["edit_route"] = "category_edit_by_key"
        meta["delete_route"] = "category_delete_by_key"
    return render_template("list.html", meta=meta, rows=rows, table_name=table_name, q=q)


@app.route("/items/new", methods=["GET", "POST"])
@login_required
def item_new():
    errors, form, image_name = [], request.form, None
    if request.method == "POST":
        try:
            name = text_value(form.get("name"), "Name", 80, True)
            colour = text_value(form.get("colour"), "Colour", 30, True)
            style, tags = text_value(form.get("style"), "Style", 30), text_value(form.get("tags"), "Tags", 255)
            season = form.get("season", "")
            if season not in SEASONS:
                raise ValueError("Choose a valid season.")
            try:
                category_id, price = int(form.get("category_id", "")), float(form.get("price", ""))
            except ValueError as error:
                raise ValueError("Choose a category and enter a valid price.") from error
            if price < 0 or not one("SELECT category_id FROM category WHERE category_id = %s", (category_id,)):
                raise ValueError("Choose a valid category and non-negative price.")
            image_name = save_image(request.files.get("image"))
            if not image_name:
                raise ValueError("Choose a photo.")
            run(
                "INSERT INTO clothing_item (public_id, user_id, category_id, name, colour, season, style, tags, image_path, price, wear_count) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0)",
                (str(uuid4()), current_user()["user_id"], category_id, name, colour, season, style, tags, image_name, price),
            )
            flash("Item added to your closet.", "success")
            return redirect(url_for("table_list", table_name="clothing_item"))
        except ValueError as error:
            remove_image(image_name)
            errors.append(str(error))
    return render_template("item_form.html", item=None, categories=all_rows("SELECT category_id, name FROM category ORDER BY name"),
                           seasons=SEASONS, errors=errors, form=form)


@app.route("/items/<public_id>/edit", methods=["GET", "POST"])
@login_required
def item_edit(public_id):
    item = owned("clothing_item", public_id)
    errors, form, new_image = [], request.form, None
    if request.method == "POST":
        try:
            name = text_value(form.get("name"), "Name", 80, True)
            colour = text_value(form.get("colour"), "Colour", 30, True)
            style, tags = text_value(form.get("style"), "Style", 30), text_value(form.get("tags"), "Tags", 255)
            season = form.get("season", "")
            if season not in SEASONS:
                raise ValueError("Choose a valid season.")
            try:
                category_id, price = int(form.get("category_id", "")), float(form.get("price", ""))
            except ValueError as error:
                raise ValueError("Choose a category and enter a valid price.") from error
            if price < 0 or not one("SELECT category_id FROM category WHERE category_id = %s", (category_id,)):
                raise ValueError("Choose a valid category and non-negative price.")
            new_image = save_image(request.files.get("image"))
            run(
                "UPDATE clothing_item SET category_id = %s, name = %s, colour = %s, season = %s, style = %s, tags = %s, price = %s "
                "WHERE public_id = %s AND user_id = %s",
                (category_id, name, colour, season, style, tags, price, public_id, current_user()["user_id"]),
            )
            if new_image:
                run("UPDATE clothing_item SET image_path = %s WHERE public_id = %s AND user_id = %s",
                    (new_image, public_id, current_user()["user_id"]))
                remove_image(item.get("image_path"))
            flash("Item updated.", "success")
            return redirect(url_for("table_list", table_name="clothing_item"))
        except ValueError as error:
            remove_image(new_image)
            errors.append(str(error))
    return render_template("item_form.html", item=item, categories=all_rows("SELECT category_id, name FROM category ORDER BY name"),
                           seasons=SEASONS, errors=errors, form=form)


@app.post("/items/<public_id>/delete")
@login_required
def item_delete(public_id):
    item = owned("clothing_item", public_id)
    run("DELETE oi FROM outfit_item oi JOIN clothing_item ci ON ci.item_id = oi.item_id WHERE ci.public_id = %s AND ci.user_id = %s",
        (public_id, current_user()["user_id"]))
    run("DELETE FROM clothing_item WHERE public_id = %s AND user_id = %s", (public_id, current_user()["user_id"]))
    remove_image(item.get("image_path"))
    flash("Item deleted.", "success")
    return redirect(url_for("table_list", table_name="clothing_item"))


def outfit_form(outfit=None, selected=None, errors=None, form=None):
    items = all_rows("SELECT public_id, name, image_path FROM clothing_item WHERE user_id = %s ORDER BY name",
                     (current_user()["user_id"],))
    return render_template("outfit_form.html", outfit=outfit, items=items, selected=set(selected or []),
                           errors=errors or [], form=form if form is not None else request.form)


@app.route("/outfits/new", methods=["GET", "POST"])
@login_required
def outfit_new():
    if request.method == "GET":
        return outfit_form()
    try:
        name = text_value(request.form.get("name"), "Outfit name", 80, True)
        occasion = text_value(request.form.get("occasion"), "Occasion", 40)
        item_ids = owned_item_ids(request.form.getlist("items"))
        outfit_id = run("INSERT INTO outfit (public_id, user_id, name, occasion) VALUES (%s, %s, %s, %s)",
                        (str(uuid4()), current_user()["user_id"], name, occasion))
        if item_ids:
            run_many("INSERT INTO outfit_item (outfit_id, item_id) VALUES (%s, %s)", [(outfit_id, item_id) for item_id in item_ids])
        flash("Outfit saved.", "success")
        return redirect(url_for("table_list", table_name="outfit"))
    except ValueError as error:
        return outfit_form(errors=[str(error)]), 400


@app.route("/outfits/<public_id>/edit", methods=["GET", "POST"])
@login_required
def outfit_edit(public_id):
    outfit = owned("outfit", public_id)
    links = all_rows("SELECT ci.public_id FROM outfit_item oi JOIN clothing_item ci ON ci.item_id = oi.item_id AND ci.user_id = %s "
                     "WHERE oi.outfit_id = %s", (current_user()["user_id"], outfit["outfit_id"]))
    selected = [row["public_id"] for row in links]
    if request.method == "GET":
        return outfit_form(outfit, selected)
    try:
        name = text_value(request.form.get("name"), "Outfit name", 80, True)
        occasion = text_value(request.form.get("occasion"), "Occasion", 40)
        item_ids = owned_item_ids(request.form.getlist("items"))
        with connect_db() as conn:
            cur = conn.cursor()
            cur.execute("UPDATE outfit SET name = %s, occasion = %s WHERE public_id = %s AND user_id = %s",
                        (name, occasion, public_id, current_user()["user_id"]))
            cur.execute("DELETE FROM outfit_item WHERE outfit_id = %s", (outfit["outfit_id"],))
            if item_ids:
                cur.executemany("INSERT INTO outfit_item (outfit_id, item_id) VALUES (%s, %s)",
                                [(outfit["outfit_id"], item_id) for item_id in item_ids])
            conn.commit()
        flash("Outfit updated.", "success")
        return redirect(url_for("table_list", table_name="outfit"))
    except ValueError as error:
        return outfit_form(outfit, request.form.getlist("items"), [str(error)]), 400


@app.post("/outfits/<public_id>/delete")
@login_required
def outfit_delete(public_id):
    outfit = owned("outfit", public_id)
    run("DELETE FROM wear_history WHERE outfit_id = %s AND user_id = %s", (outfit["outfit_id"], current_user()["user_id"]))
    run("DELETE FROM outfit_item WHERE outfit_id = %s", (outfit["outfit_id"],))
    run("DELETE FROM outfit WHERE public_id = %s AND user_id = %s", (public_id, current_user()["user_id"]))
    flash("Outfit deleted.", "success")
    return redirect(url_for("table_list", table_name="outfit"))


@app.route("/wear/new", methods=["GET", "POST"])
@login_required
def wear_new():
    today = date.today().isoformat()
    outfits = all_rows("SELECT public_id, name FROM outfit WHERE user_id = %s ORDER BY name", (current_user()["user_id"],))
    form, errors = request.form, []
    if request.method == "POST":
        try:
            outfit_pid = uuid_value(form.get("outfit_id"))
            outfit = one("SELECT outfit_id FROM outfit WHERE public_id = %s AND user_id = %s",
                         (outfit_pid, current_user()["user_id"]))
            if outfit is None:
                abort(404)
            worn_date = date.fromisoformat(form.get("worn_date", ""))
            if worn_date > date.today():
                raise ValueError("Date worn cannot be in the future.")
            notes = text_value(form.get("notes"), "Notes", 255)
            run("INSERT INTO wear_history (public_id, user_id, outfit_id, worn_date, notes) VALUES (%s, %s, %s, %s, %s)",
                (str(uuid4()), current_user()["user_id"], outfit["outfit_id"], worn_date, notes))
            flash("Wear record saved.", "success")
            return redirect(url_for("table_list", table_name="wear_history"))
        except (ValueError, TypeError):
            errors.append("Choose an outfit and enter a valid date that is not in the future.")
    return render_template("wear_form.html", outfits=outfits, today=today, errors=errors, form=form)


@app.post("/wear/quick/<outfit_public_id>")
@login_required
def wear_quick(outfit_public_id):
    outfit = one("SELECT outfit_id FROM outfit WHERE public_id = %s AND user_id = %s",
                 (uuid_value(outfit_public_id), current_user()["user_id"]))
    if outfit is None:
        abort(404)
    today = date.today()
    exists = one("SELECT wear_id FROM wear_history WHERE user_id = %s AND outfit_id = %s AND worn_date = %s",
                 (current_user()["user_id"], outfit["outfit_id"], today))
    if not exists:
        run("INSERT INTO wear_history (public_id, user_id, outfit_id, worn_date, notes) VALUES (%s, %s, %s, %s, NULL)",
            (str(uuid4()), current_user()["user_id"], outfit["outfit_id"], today))
    flash("Today's wear was recorded.", "success")
    return redirect(url_for("dashboard"))


@app.route("/wear/<public_id>/edit", methods=["GET", "POST"])
@login_required
def wear_edit(public_id):
    wear = owned("wear_history", public_id)
    outfit = one("SELECT public_id FROM outfit WHERE outfit_id = %s AND user_id = %s",
                 (wear["outfit_id"], current_user()["user_id"]))
    if outfit is None:
        abort(404)
    form = request.form if request.method == "POST" else {
        "outfit_id": outfit["public_id"], "worn_date": str(wear["worn_date"]), "notes": wear.get("notes") or ""
    }
    errors = []
    if request.method == "POST":
        try:
            outfit_pid = uuid_value(form.get("outfit_id"))
            new_outfit = one("SELECT outfit_id FROM outfit WHERE public_id = %s AND user_id = %s",
                             (outfit_pid, current_user()["user_id"]))
            if new_outfit is None:
                abort(404)
            worn_date = date.fromisoformat(form.get("worn_date", ""))
            if worn_date > date.today():
                raise ValueError()
            notes = text_value(form.get("notes"), "Notes", 255)
            run("UPDATE wear_history SET outfit_id = %s, worn_date = %s, notes = %s WHERE public_id = %s AND user_id = %s",
                (new_outfit["outfit_id"], worn_date, notes, public_id, current_user()["user_id"]))
            flash("Wear record updated.", "success")
            return redirect(url_for("table_list", table_name="wear_history"))
        except (ValueError, TypeError):
            errors.append("Choose an outfit and enter a valid date that is not in the future.")
    outfits = all_rows("SELECT public_id, name FROM outfit WHERE user_id = %s ORDER BY name", (current_user()["user_id"],))
    return render_template("wear_form.html", outfits=outfits, today=date.today().isoformat(), errors=errors, form=form)


@app.post("/wear/<public_id>/delete")
@login_required
def wear_delete(public_id):
    owned("wear_history", public_id)
    run("DELETE FROM wear_history WHERE public_id = %s AND user_id = %s", (public_id, current_user()["user_id"]))
    flash("Wear record deleted.", "success")
    return redirect(url_for("table_list", table_name="wear_history"))


def outfit_item_form(link=None, errors=None, form=None):
    uid = current_user()["user_id"]
    outfits = all_rows("SELECT public_id, name FROM outfit WHERE user_id = %s ORDER BY name", (uid,))
    items = all_rows("SELECT public_id, name FROM clothing_item WHERE user_id = %s ORDER BY name", (uid,))
    return render_template("outfit_item_form.html", link=link, outfits=outfits, items=items,
                           errors=errors or [], form=form if form is not None else request.form)


@app.route("/outfit-items/new", methods=["GET", "POST"])
@login_required
def outfit_item_new():
    if request.method == "GET":
        return outfit_item_form()
    outfit_pid, item_pid = uuid_value(request.form.get("outfit_id")), uuid_value(request.form.get("item_id"))
    outfit = one("SELECT outfit_id FROM outfit WHERE public_id = %s AND user_id = %s", (outfit_pid, current_user()["user_id"]))
    item = one("SELECT item_id FROM clothing_item WHERE public_id = %s AND user_id = %s", (item_pid, current_user()["user_id"]))
    if not outfit or not item:
        abort(404)
    try:
        run("INSERT INTO outfit_item (outfit_id, item_id) VALUES (%s, %s)", (outfit["outfit_id"], item["item_id"]))
    except IntegrityError:
        return outfit_item_form(errors=["That item is already in the outfit."]), 400
    flash("Outfit piece linked.", "success")
    return redirect(url_for("table_list", table_name="outfit_item"))


@app.route("/outfit-items/<outfit_public_id>/<item_public_id>/edit", methods=["GET", "POST"])
@login_required
def outfit_item_edit(outfit_public_id, item_public_id):
    outfit_public_id, item_public_id = uuid_value(outfit_public_id), uuid_value(item_public_id)
    current = one(
        "SELECT oi.outfit_id, oi.item_id FROM outfit_item oi "
        "JOIN outfit o ON o.outfit_id = oi.outfit_id AND o.user_id = %s "
        "JOIN clothing_item ci ON ci.item_id = oi.item_id AND ci.user_id = %s "
        "WHERE o.public_id = %s AND ci.public_id = %s",
        (current_user()["user_id"], current_user()["user_id"], outfit_public_id, item_public_id),
    )
    if current is None:
        abort(404)
    link = {"outfit_public_id": outfit_public_id, "item_public_id": item_public_id}
    if request.method == "POST":
        new_outfit_id = uuid_value(request.form.get("outfit_id"))
        new_item_id = uuid_value(request.form.get("item_id"))
        outfit = one("SELECT outfit_id FROM outfit WHERE public_id = %s AND user_id = %s", (new_outfit_id, current_user()["user_id"]))
        item = one("SELECT item_id FROM clothing_item WHERE public_id = %s AND user_id = %s", (new_item_id, current_user()["user_id"]))
        if not outfit or not item:
            abort(404)
        try:
            with connect_db() as conn:
                cur = conn.cursor()
                cur.execute("DELETE FROM outfit_item WHERE outfit_id = %s AND item_id = %s", (current["outfit_id"], current["item_id"]))
                cur.execute("INSERT INTO outfit_item (outfit_id, item_id) VALUES (%s, %s)", (outfit["outfit_id"], item["item_id"]))
                conn.commit()
        except IntegrityError:
            return outfit_item_form(link, ["That item is already in the outfit."]), 400
        flash("Outfit piece updated.", "success")
        return redirect(url_for("table_list", table_name="outfit_item"))
    return outfit_item_form(link=link)


@app.route("/categories/new", methods=["GET", "POST"])
@app.route("/categories/<name>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def category_edit(name=None):
    category = one("SELECT category_id, name, kind FROM category WHERE name = %s", (name,)) if name else None
    if name and category is None:
        abort(404)
    errors, form = [], request.form
    if request.method == "POST":
        new_name, kind = request.form.get("name", "").strip(), request.form.get("kind", "")
        if not new_name or len(new_name) > 40 or kind not in KINDS:
            errors.append("Enter a category name and choose a valid kind.")
        else:
            try:
                if category:
                    run("UPDATE category SET name = %s, kind = %s WHERE category_id = %s",
                        (new_name, kind, category["category_id"]))
                else:
                    run("INSERT INTO category (name, kind) VALUES (%s, %s)", (new_name, kind))
                flash("Category saved.", "success")
                return redirect(url_for("table_list", table_name="category"))
            except IntegrityError:
                errors.append("A category with that name already exists.")
    return render_template("category_form.html", category=category, kinds=KINDS, errors=errors, form=form)


@app.route("/categories/by-name/<path:public_id>/edit", methods=["GET", "POST"], endpoint="category_edit_by_key")
@login_required
@admin_required
def category_edit_by_key(public_id):
    category = one("SELECT name FROM category WHERE name = %s", (public_id,))
    if category is None:
        abort(404)
    return redirect(url_for("category_edit", name=category["name"]))


@app.post("/categories/by-name/<path:public_id>/delete", endpoint="category_delete_by_key")
@login_required
@admin_required
def category_delete_by_key(public_id):
    if not one("SELECT category_id FROM category WHERE name = %s", (public_id,)):
        abort(404)
    try:
        run("DELETE FROM category WHERE name = %s", (public_id,))
    except IntegrityError:
        flash("This category is still assigned to clothing items.", "error")
        return redirect(url_for("table_list", table_name="category"))
    flash("Category deleted.", "success")
    return redirect(url_for("table_list", table_name="category"))


@app.route("/outfit-items/<public_id>/edit", methods=["GET", "POST"], endpoint="outfit_item_edit_by_key")
@login_required
def outfit_item_edit_by_key(public_id):
    parts = public_id.split(":")
    if len(parts) != 2:
        abort(404)
    return redirect(url_for("outfit_item_edit", outfit_public_id=uuid_value(parts[0]), item_public_id=uuid_value(parts[1])))


@app.post("/outfit-items/<public_id>/delete", endpoint="outfit_item_delete_by_key")
@login_required
def outfit_item_delete_by_key(public_id):
    parts = public_id.split(":")
    if len(parts) != 2:
        abort(404)
    outfit_pid, item_pid = uuid_value(parts[0]), uuid_value(parts[1])
    outfit = one("SELECT outfit_id FROM outfit WHERE public_id = %s AND user_id = %s", (outfit_pid, current_user()["user_id"]))
    item = one("SELECT item_id FROM clothing_item WHERE public_id = %s AND user_id = %s", (item_pid, current_user()["user_id"]))
    if not outfit or not item:
        abort(404)
    run("DELETE FROM outfit_item WHERE outfit_id = %s AND item_id = %s", (outfit["outfit_id"], item["item_id"]))
    flash("Outfit piece removed.", "success")
    return redirect(url_for("table_list", table_name="outfit_item"))


@app.route("/profile", methods=["GET", "POST"])
@app.route("/profile/<public_id>", methods=["GET", "POST"])
@login_required
def profile(public_id=None):
    if public_id is not None and public_id != current_user()["public_id"]:
        abort(404)
    uid = current_user()["user_id"]
    profile_data = one("SELECT username, email, role, created_at, password_hash FROM `user` WHERE user_id = %s", (uid,))
    errors, form = [], request.form
    if request.method == "POST":
        email = form.get("email", "").strip().lower()
        current_password = form.get("current_password", "")
        new_password, repeat = form.get("new_password", ""), form.get("repeat_password", "")
        if not EMAIL_RE.fullmatch(email) or len(email) > 254:
            errors.append("Enter a valid email address.")
        if new_password or repeat:
            try:
                hasher.verify(profile_data["password_hash"], current_password)
            except (VerifyMismatchError, VerificationError):
                errors.append("Current password is incorrect.")
            if len(new_password) < 10 or new_password.lower() in COMMON_PASSWORDS:
                errors.append("New password must be at least 10 characters and not commonly used.")
            if new_password != repeat:
                errors.append("The new passwords do not match.")
        if not errors:
            try:
                run("UPDATE `user` SET email = %s WHERE user_id = %s", (email, uid))
                if new_password:
                    run("UPDATE `user` SET password_hash = %s WHERE user_id = %s", (hasher.hash(new_password), uid))
                flash("Account updated.", "success")
                return redirect(url_for("profile"))
            except IntegrityError:
                errors.append("Unable to use that email address.")
    profile_data.pop("password_hash", None)
    return render_template("profile_form.html", profile=profile_data, errors=errors, form=form)


@app.get("/media/<public_id>")
@login_required
def media(public_id):
    row = owned("clothing_item", public_id, "image_path")
    if not row["image_path"]:
        abort(404)
    relative = row["image_path"].replace("\\", "/").lstrip("/")
    if relative.startswith("demo_images/"):
        target = (Path(app.root_path) / relative).resolve()
        allowed_root = DEMO_ROOT
    elif re.fullmatch(r"item_[0-9]{2}\.jpg", relative):
        target = (DEMO_ROOT / relative).resolve()
        allowed_root = DEMO_ROOT
    else:
        target = (UPLOAD_ROOT / relative).resolve()
        allowed_root = UPLOAD_ROOT
    if allowed_root not in target.parents or not target.is_file():
        abort(404)
    return send_file(target, conditional=True, max_age=0)


@app.get("/reports/wear")
@login_required
def report_wear():
    uid = current_user()["user_id"]
    rows = all_rows(
        "SELECT s.name, s.category_name, s.colour, s.season, s.wear_count, s.last_worn, "
        "CASE WHEN s.wear_count > 0 THEN ci.price / s.wear_count ELSE NULL END AS cost_per_wear "
        "FROM v_item_wear_stats s JOIN clothing_item ci ON ci.item_id = s.item_id AND ci.user_id = s.user_id "
        "WHERE s.user_id = %s ORDER BY s.wear_count DESC, s.name", (uid,)
    )
    summary = one("SELECT COUNT(*) AS total_items, SUM(wear_count > 0) AS worn_items, SUM(wear_count = 0) AS never_worn "
                  "FROM clothing_item WHERE user_id = %s", (uid,)) or {}
    return render_template("report_wear.html", rows=rows, summary=summary,
                           generated=datetime.now().strftime("%d %b %Y, %H:%M"))


@app.get("/reports/outfits")
@login_required
def report_outfits():
    uid = current_user()["user_id"]
    details = all_rows(
        "SELECT d.outfit_public_id, d.item_name, d.item_public_id, d.category_name, d.colour "
        "FROM v_outfit_details d WHERE d.user_id = %s ORDER BY d.outfit_name, d.item_name", (uid,)
    )
    outfits = all_rows(
        "SELECT o.public_id, o.name, o.occasion, COUNT(DISTINCT wh.wear_id) AS times_worn "
        "FROM outfit o LEFT JOIN wear_history wh ON wh.outfit_id = o.outfit_id AND wh.user_id = o.user_id "
        "WHERE o.user_id = %s GROUP BY o.outfit_id, o.public_id, o.name, o.occasion ORDER BY o.name", (uid,)
    )
    by_outfit = {}
    for piece in details:
        by_outfit.setdefault(piece["outfit_public_id"], []).append(piece)
    return render_template("report_outfits.html", outfits=outfits, by_outfit=by_outfit,
                           generated=datetime.now().strftime("%d %b %Y, %H:%M"))


@app.errorhandler(CSRFError)
def csrf_error(_error):
    return render_template("400.html", message="Your form expired or its security token was missing. Please try again."), 400


@app.errorhandler(404)
def not_found(_error):
    return render_template("404.html"), 404


@app.errorhandler(400)
def bad_request(_error):
    return render_template("400.html", message="The request could not be processed."), 400


@app.errorhandler(413)
def upload_too_large(_error):
    return render_template("400.html", message="The uploaded file exceeds 5 MB."), 413


@app.errorhandler(429)
def rate_limited(_error):
    if request.endpoint == "login":
        flash("Invalid username or password", "error")
        return render_template("login.html"), 429
    return render_template("400.html", message="Please wait a moment and try again."), 429


@app.after_request
def security_headers(response):
    response.headers.setdefault("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    return response


@app.errorhandler(Exception)
def unexpected_error(error):
    app.logger.exception("Unhandled request error (%s)", type(error).__name__)
    return render_template("400.html", message="Something went wrong. Please try again."), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
