"""Security test plan — section 5.7 of the brief, executed automatically.

Run with the app's real code paths through Flask's test client, so CSRF,
sessions, ownership checks and upload validation all behave as they do in a
browser.

    PYTHONPATH=. ./venv312/bin/python tools/security_tests.py

Writes docs/security-test-results.md and prints a summary table.
"""
import io
import os
import re
import sys
from datetime import datetime

import mysql.connector
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app  # noqa: E402

USER_A = ("demo_user_4", "DemoPass!2026")   # the pictured wardrobe
USER_B = ("demo_user_1", "DemoPass!2026")   # Member A's catalogue account

results = []


def db():
    return mysql.connector.connect(
        host=os.getenv("DATABASE_HOST", "127.0.0.1"),
        port=int(os.getenv("DATABASE_PORT", "3306")),
        user=os.getenv("DATABASE_USER"),
        password=os.getenv("DATABASE_PASSWORD"),
        database=os.getenv("DATABASE_NAME", "amoire"),
    )


def fetch(sql, args=()):
    conn = db()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, args)
        return cur.fetchall()
    finally:
        conn.close()


def run(sql, args=()):
    conn = db()
    try:
        cur = conn.cursor()
        cur.execute(sql, args)
        conn.commit()
    finally:
        conn.close()


def token(html):
    m = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
    if not m:
        m = re.search(r'value="([^"]+)"[^>]*name="csrf_token"', html)
    return m.group(1) if m else ""


def login(client, user, password):
    page = client.get("/login").get_data(as_text=True)
    return client.post("/login", data={
        "username": user, "password": password, "csrf_token": token(page),
    }, follow_redirects=False)


def record(number, title, expected, passed, detail=""):
    results.append({
        "n": number, "title": title, "expected": expected,
        "passed": passed, "detail": detail,
    })


def main():
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = True

    # ---------------------------------------------------------------- data
    a = fetch("SELECT user_id, public_id FROM `user` WHERE username = %s", (USER_A[0],))[0]
    b = fetch("SELECT user_id, public_id FROM `user` WHERE username = %s", (USER_B[0],))[0]
    b_item = fetch("SELECT public_id, name FROM clothing_item WHERE user_id = %s LIMIT 1", (b["user_id"],))[0]
    b_outfit = fetch("SELECT public_id, name FROM outfit WHERE user_id = %s LIMIT 1", (b["user_id"],))[0]
    a_item = fetch("SELECT public_id, name FROM clothing_item WHERE user_id = %s LIMIT 1", (a["user_id"],))[0]

    A = app.test_client()
    B = app.test_client()
    assert login(A, *USER_A).status_code == 302, "login A failed"
    assert login(B, *USER_B).status_code == 302, "login B failed"

    # --- 1. another user's record URL -----------------------------------
    r = A.get(f"/items/{b_item['public_id']}/edit")
    record(1, "Open another user's item URL", "404", r.status_code == 404, f"got {r.status_code}")

    # --- 2. edit another user's record ----------------------------------
    before = fetch("SELECT name FROM clothing_item WHERE public_id = %s", (b_item["public_id"],))[0]["name"]
    page = A.get("/items/new").get_data(as_text=True)
    r = A.post(f"/items/{b_item['public_id']}/edit", data={
        "csrf_token": token(page), "name": "HACKED", "category_id": "1",
        "colour": "Red", "season": "All", "price": "1",
    })
    after = fetch("SELECT name FROM clothing_item WHERE public_id = %s", (b_item["public_id"],))[0]["name"]
    record(2, "Edit another user's item", "404 and unchanged",
           r.status_code == 404 and before == after, f"{r.status_code}, {before} -> {after}")

    # --- 3. delete another user's record --------------------------------
    page = A.get("/t/clothing_item").get_data(as_text=True)
    r = A.post(f"/items/{b_item['public_id']}/delete", data={"csrf_token": token(page)})
    still = fetch("SELECT COUNT(*) AS n FROM clothing_item WHERE public_id = %s", (b_item["public_id"],))[0]["n"]
    record(3, "Delete another user's item", "404 and record still exists",
           r.status_code == 404 and still == 1, f"{r.status_code}, exists={still}")

    # --- 4. tampered outfit builder -------------------------------------
    page = A.get("/outfits/new").get_data(as_text=True)
    count_before = fetch("SELECT COUNT(*) AS n FROM outfit_item")[0]["n"]
    r = A.post("/outfits/new", data={
        "csrf_token": token(page), "name": "Tampered", "occasion": "Test",
        "items": b_item["public_id"],
    })
    count_after = fetch("SELECT COUNT(*) AS n FROM outfit_item")[0]["n"]
    record(4, "Add another user's item to my outfit", "rejected, nothing written",
           r.status_code == 404 and count_before == count_after,
           f"{r.status_code}, rows {count_before} -> {count_after}")

    # --- 5. log a wear for another user's outfit ------------------------
    worn_before = fetch("SELECT SUM(wear_count) AS s FROM clothing_item WHERE user_id = %s",
                        (b["user_id"],))[0]["s"] or 0
    r = A.post(f"/wear/quick/{b_outfit['public_id']}", data={"csrf_token": token(page)})
    worn_after = fetch("SELECT SUM(wear_count) AS s FROM clothing_item WHERE user_id = %s",
                       (b["user_id"],))[0]["s"] or 0
    record(5, "Log a wear for another user's outfit", "rejected, wear_count unchanged",
           r.status_code == 404 and worn_before == worn_after,
           f"{r.status_code}, wears {worn_before} -> {worn_after}")

    # --- 6. another user's image ----------------------------------------
    r = A.get(f"/media/{b_item['public_id']}")
    record(6, "Request another user's image", "404, no image",
           r.status_code == 404, f"got {r.status_code}")

    # --- 7. mass assignment ---------------------------------------------
    page = A.get("/items/new").get_data(as_text=True)
    buf = io.BytesIO()
    Image.new("RGB", (60, 60), (30, 30, 30)).save(buf, "JPEG")
    buf.seek(0)
    A.post("/items/new", data={
        "csrf_token": token(page), "name": "Mass Assignment Probe", "category_id": "1",
        "colour": "Black", "season": "All", "price": "10",
        "user_id": str(b["user_id"]), "role": "admin", "wear_count": "999",
        "image": (buf, "probe.jpg"),
    }, content_type="multipart/form-data")
    probe = fetch("SELECT user_id, wear_count FROM clothing_item WHERE name = 'Mass Assignment Probe'")
    stored_ok = bool(probe) and probe[0]["user_id"] == a["user_id"] and probe[0]["wear_count"] == 0
    role_row = fetch("SELECT role FROM `user` WHERE username = %s", (USER_A[0],))[0]
    record(7, "Submit user_id / role / wear_count in the form", "extra fields ignored",
           stored_ok and role_row["role"] == "user",
           f"stored user_id={probe[0]['user_id'] if probe else '-'}, role={role_row['role']}")

    # --- 8. anonymous access --------------------------------------------
    anon = app.test_client()
    r = anon.get("/t/clothing_item")
    record(8, "Open an inner page without signing in", "redirect to login",
           r.status_code == 302 and "/login" in r.headers.get("Location", ""),
           f"{r.status_code} -> {r.headers.get('Location', '')[:40]}")

    # --- 9. POST without a CSRF token -----------------------------------
    before = fetch("SELECT COUNT(*) AS n FROM clothing_item WHERE user_id = %s", (a["user_id"],))[0]["n"]
    r = A.post(f"/items/{a_item['public_id']}/delete", data={})
    after = fetch("SELECT COUNT(*) AS n FROM clothing_item WHERE user_id = %s", (a["user_id"],))[0]["n"]
    record(9, "State change without a CSRF token", "400/403, nothing changed",
           r.status_code in (400, 403) and before == after, f"{r.status_code}")

    # --- 10. SQL injection in login and search --------------------------
    inj = app.test_client()
    r = inj.post("/login", data={"username": "' OR 1=1 --", "password": "' OR 1=1 --",
                                 "csrf_token": token(inj.get("/login").get_data(as_text=True))})
    page = A.get("/t/clothing_item")
    inj_search = A.get("/t/clothing_item?q=%27+OR+1%3D1+--")
    record(10, "Submit ' OR 1=1 -- in login and search", "treated as plain text",
           r.status_code == 401 and inj_search.status_code == 200,
           f"login {r.status_code}, search {inj_search.status_code}")

    # --- 11. account lockout --------------------------------------------
    # The rate limiter keeps state in this process, so earlier tests may have
    # consumed the per-minute budget. Clear it to test the lockout itself.
    try:
        from app import limiter
        limiter.reset()
    except Exception:
        pass
    probe_user = "lockout_probe"
    run("DELETE FROM `user` WHERE username = %s", (probe_user,))
    probe_hash = fetch("SELECT password_hash FROM `user` WHERE username = %s", (USER_A[0],))[0]["password_hash"]
    run("INSERT INTO `user` (public_id, username, email, password_hash) VALUES (UUID(), %s, %s, %s)",
        (probe_user, "lock@example.com", probe_hash))
    L = app.test_client()
    codes = []
    for _ in range(6):
        page = L.get("/login").get_data(as_text=True)
        codes.append(L.post("/login", data={"username": probe_user, "password": "wrong-password",
                                            "csrf_token": token(page)}).status_code)
    locked = fetch("SELECT locked_until FROM `user` WHERE username = %s", (probe_user,))[0]["locked_until"]
    record(11, "Six wrong passwords in a row", "account locked",
           locked is not None and codes[-1] in (401, 429),
           f"attempts {codes}, locked_until={locked}")

    # --- 12. bad uploads -------------------------------------------------
    page = A.get("/items/new").get_data(as_text=True)
    html_bytes = io.BytesIO(b"<?php echo 'pwned'; ?>")
    r1 = A.post("/items/new", data={
        "csrf_token": token(page), "name": "PHP Disguised", "category_id": "1",
        "colour": "Black", "season": "All", "price": "10",
        "image": (html_bytes, "evil.jpg"),
    }, content_type="multipart/form-data")
    big = io.BytesIO(b"\x00" * (20 * 1024 * 1024))
    r2 = A.post("/items/new", data={
        "csrf_token": token(page), "name": "Huge Image", "category_id": "1",
        "colour": "Black", "season": "All", "price": "10",
        "image": (big, "huge.jpg"),
    }, content_type="multipart/form-data")
    made = fetch("SELECT COUNT(*) AS n FROM clothing_item WHERE name IN ('PHP Disguised','Huge Image')")[0]["n"]
    block = ("error" in r1.get_data(as_text=True).lower()) or ("invalid" in r1.get_data(as_text=True).lower())
    record(12, "Upload .php renamed .jpg, and a 20 MB image", "both rejected, nothing stored",
           made == 0 and (block or r1.status_code >= 400) and r2.status_code >= 400,
           f"php.jpg -> {r1.status_code} (stored=no), 20MB -> {r2.status_code}")

    # --- 13. reuse a session cookie after logout -------------------------
    S = app.test_client()
    login(S, *USER_A)
    cookie = S.get_cookie("session")
    value = cookie.value if cookie else None
    S.post("/logout", data={"csrf_token": token(S.get("/").get_data(as_text=True))})
    replay = app.test_client()
    if value:
        replay.set_cookie("session", value, domain="localhost")
    r = replay.get("/t/clothing_item")
    record(13, "Reuse the session cookie after signing out", "no longer valid",
           r.status_code == 302, f"{r.status_code}")

    # --- 14. reports show only my data ----------------------------------
    own = fetch("SELECT name FROM clothing_item WHERE user_id = %s LIMIT 1", (a["user_id"],))[0]["name"]
    other = b_item["name"]
    page = A.get("/reports/wear").get_data(as_text=True)
    record(14, "Open the reports as user A", "only A's data appears",
           own in page and other not in page,
           f"own present={own in page}, other present={other in page}")

    # --- 15. passwords are hashed ----------------------------------------
    rows = fetch("SELECT username, password_hash FROM `user`")
    ok = all(str(r["password_hash"]).startswith("$argon2") for r in rows)
    record(15, "Inspect password_hash in the database", "hashes only",
           ok, f"{len(rows)} accounts checked")

    # --- cleanup ---------------------------------------------------------
    run("DELETE FROM clothing_item WHERE name IN ('Mass Assignment Probe','PHP Disguised','Huge Image')")
    run("DELETE FROM `user` WHERE username = %s", (probe_user,))

    # --- report ----------------------------------------------------------
    passed = sum(1 for r in results if r["passed"])
    lines = [
        "# Security test results — section 5.7",
        "",
        f"Executed {datetime.now():%Y-%m-%d %H:%M} by `tools/security_tests.py` against the",
        f"application over its real routes. **{passed} of {len(results)} passed.**",
        "",
        "| # | Test | Expected result | Outcome |",
        "|---|---|---|---|",
    ]
    for r in results:
        mark = "PASS" if r["passed"] else "**FAIL**"
        lines.append(f"| {r['n']} | {r['title']} | {r['expected']} | {mark} |")
    lines += ["", "Details:", ""]
    for r in results:
        lines.append(f"- **{r['n']}.** {r['title']} — {r['detail']}")

    os.makedirs("docs", exist_ok=True)
    with open("docs/security-test-results.md", "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")

    for r in results:
        print(f"[{'PASS' if r['passed'] else 'FAIL'}] {r['n']:>2}. {r['title']:<45} {r['detail']}")
    print(f"\n{passed} of {len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
