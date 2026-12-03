"""Smoke test for the Amoire Flask application.

Runs against the real database using Flask's test client, so it exercises the
same code path as the browser: CSRF tokens, session, ownership checks.

    ./venv/bin/python tools/smoke_test.py
"""
import re
import sys
from app import app

PASS, FAIL = [], []


def check(name, condition, detail=""):
    (PASS if condition else FAIL).append(name)
    mark = "PASS" if condition else "FAIL"
    print(f"[{mark}] {name}" + (f"  ({detail})" if detail and not condition else ""))


def csrf(html):
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    return m.group(1) if m else ""


def login(client, username, password="DemoPass!2026"):
    page = client.get("/login").get_data(as_text=True)
    token = csrf(page)
    return client.post("/login", data={
        "username": username, "password": password, "csrf_token": token,
    }, follow_redirects=False)


def main():
    app.config["TESTING"] = True

    a = app.test_client()
    b = app.test_client()

    # ---- public page -------------------------------------------------
    r = a.get("/")
    check("landing page renders for visitors", r.status_code == 200)
    check("landing page has a sign-in form", b'name="password"' in r.data)

    # ---- login -------------------------------------------------------
    r = login(a, "demo_a")
    check("demo_a can sign in", r.status_code == 302)
    r = login(b, "demo_b")
    check("demo_b can sign in", r.status_code == 302)

    # ---- dashboard ---------------------------------------------------
    r = a.get("/")
    html = r.get_data(as_text=True)
    check("dashboard renders after login", r.status_code == 200)
    check("dashboard shows utilisation KPI", "Utilisation" in html)
    check("dashboard shows the quick wear button", "I wore this" in html)
    check("dashboard shows forgotten pieces", "Forgotten pieces" in html)

    # ---- lists -------------------------------------------------------
    for table in ("clothing_item", "outfit", "wear_history", "category"):
        r = a.get(f"/t/{table}")
        check(f"list /t/{table}", r.status_code == 200)
    r = a.get("/t/clothing_item?q=coat")
    check("search by name works", r.status_code == 200 and "Charcoal Wool Coat" in r.get_data(as_text=True))

    # ---- reports -----------------------------------------------------
    r = a.get("/reports/wear")
    check("wear report renders", r.status_code == 200)
    check("wear report has cost per wear", "Cost / wear" in r.get_data(as_text=True))
    r = a.get("/reports/outfits")
    check("outfit report renders", r.status_code == 200)

    # ---- forms -------------------------------------------------------
    check("new item form renders", a.get("/items/new").status_code == 200)
    check("new outfit form renders", a.get("/outfits/new").status_code == 200)
    check("new wear form renders", a.get("/wear/new").status_code == 200)

    # ---- IDOR: demo_b's item must 404 for demo_a ---------------------
    with app.app_context():
        from app import query
        other = query("SELECT public_id, name FROM clothing_item WHERE user_id = 2 LIMIT 1", one=True)
        own = query("SELECT public_id FROM clothing_item WHERE user_id = 1 LIMIT 1", one=True)
    r = a.get(f"/items/{other['public_id']}/edit")
    check("another user's item returns 404", r.status_code == 404, f"got {r.status_code}")
    r = a.get(f"/media/{other['public_id']}")
    check("another user's image returns 404", r.status_code == 404, f"got {r.status_code}")
    r = a.get(f"/items/{own['public_id']}/edit")
    check("own item opens normally", r.status_code == 200, f"got {r.status_code}")

    # ---- CSRF: state change without a token --------------------------
    r = a.post(f"/items/{own['public_id']}/delete", data={})
    check("delete without CSRF token is rejected", r.status_code == 400, f"got {r.status_code}")

    # ---- unauthenticated access --------------------------------------
    anon = app.test_client()
    r = anon.get("/t/clothing_item")
    check("anonymous is redirected to sign-in", r.status_code == 302)

    # ---- trigger still works after the app has run -------------------
    with app.app_context():
        from app import query
        before = query("SELECT wear_count FROM clothing_item WHERE item_id = 1", one=True)["wear_count"]
    r = a.post("/wear/quick/1", data={"csrf_token": csrf(a.get("/").get_data(as_text=True))})
    # outfit 1 public id is not 1, so this should 404 and change nothing
    with app.app_context():
        from app import query
        after = query("SELECT wear_count FROM clothing_item WHERE item_id = 1", one=True)["wear_count"]
    check("guessed outfit id does not mutate data", before == after,
          f"{before} -> {after}")

    print()
    print(f"{len(PASS)} passed, {len(FAIL)} failed")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
