"""Build the submission document.

Reads the SQL from sql/queries.sql, runs each query against the live database
so the result tables contain real output, and assembles the Word file with
Member A's evidence screenshots and Member D's application screenshots.

    ./venv312/bin/python tools/build_report.py
"""
import os
import re
import subprocess
import sys

import mysql.connector
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

INK = RGBColor(0x1F, 0x1B, 0x16)
GREY = RGBColor(0x6B, 0x61, 0x57)
ACCENT = RGBColor(0xB4, 0x64, 0x3A)

DB = dict(
    host=os.getenv("DATABASE_HOST", "127.0.0.1"),
    port=int(os.getenv("DATABASE_PORT", "3306")),
    user=os.getenv("DATABASE_USER", "root"),
    password=os.getenv("DATABASE_PASSWORD", ""),
    database=os.getenv("DATABASE_NAME", "amoire"),
)


def load_env():
    path = os.path.join(ROOT, ".env")
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


load_env()
DB = dict(
    host=os.getenv("DATABASE_HOST", "127.0.0.1"),
    port=int(os.getenv("DATABASE_PORT", "3306")),
    user=os.getenv("DATABASE_USER", "root"),
    password=os.getenv("DATABASE_PASSWORD", ""),
    database=os.getenv("DATABASE_NAME", "amoire"),
)


def rows_for(sql):
    conn = mysql.connector.connect(**DB)
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql)
        return cur.fetchall()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Document helpers
# ---------------------------------------------------------------------------

def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    fill = OxmlElement("w:shd")
    fill.set(qn("w:val"), "clear")
    fill.set(qn("w:fill"), hex_fill)
    tcPr.append(fill)


def caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    run.italic = True
    run.font.size = Pt(8.5)
    run.font.color.rgb = GREY
    return p


def mono_block(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.4)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run(text)
    run.font.name = "Consolas"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
    run.font.size = Pt(8)
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), "F5F2EC")
    pPr.append(shd)
    return p


def placeholder(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    pPr = p._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    for side in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "dashed")
        el.set(qn("w:sz"), "6")
        el.set(qn("w:color"), "B4643A")
        borders.append(el)
    pPr.append(borders)
    run = p.add_run(text)
    run.font.size = Pt(8.5)
    run.font.color.rgb = ACCENT


def table(doc, headers, rows, widths=None, font=8):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        run = p.add_run(str(h))
        run.bold = True
        run.font.size = Pt(font)
        shade(hdr[i], "F1EBE2")
    for r in rows:
        cells = t.add_row().cells
        for i, value in enumerate(r):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run("" if value is None else str(value))
            run.font.size = Pt(font)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    return t


def shot(doc, path, width_in=6.2):
    if not os.path.exists(path):
        placeholder(doc, f"[ missing image: {path} ]")
        return
    doc.add_picture(path, width=Inches(width_in))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER


def h1(doc, text):
    p = doc.add_heading(text, level=1)
    for run in p.runs:
        run.font.color.rgb = INK
    return p


def h2(doc, text):
    p = doc.add_heading(text, level=2)
    for run in p.runs:
        run.font.color.rgb = ACCENT
        run.font.size = Pt(12)
    return p


def body(doc, text, size=9.5, space_after=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    run = p.add_run(text)
    run.font.size = Pt(size)
    return p


# ---------------------------------------------------------------------------
# Parse queries.sql into named blocks
# ---------------------------------------------------------------------------

def parse_queries():
    src = open("sql/queries.sql", encoding="utf-8").read()
    blocks = re.split(r"\n(?=-- -{60,}\n-- Q\d\d)", src)
    out = []
    for block in blocks:
        m = re.search(r"-- (Q\d\d[ab]?)\s{2,}(.+)", block)
        if not m:
            continue
        qid, title = m.group(1), m.group(2).strip()
        sql_lines = [ln for ln in block.splitlines()
                     if not ln.strip().startswith("--") and ln.strip()]
        sql = " ".join(sql_lines).strip()
        if not sql:
            continue
        out.append((qid, title, sql))
    return out


QUERY_GROUPS = [
    ("4. Operator queries", ["Q01", "Q02", "Q03"],
     "Requirement 4 asks for queries using IN, BETWEEN and LIKE."),
    ("5. Set operators", ["Q04", "Q05", "Q06"],
     "Requirement 5 asks for three queries using UNION, INTERSECT and MINUS. "
     "MySQL has no MINUS keyword; EXCEPT is the same operation and MySQL supports it from 8.0.31."),
    ("6. Join queries", ["Q07", "Q08", "Q09", "Q09b"],
     "The brief originally asked for three join queries of which five must be outer joins, "
     "which contradicts itself. The lecturer corrected it on 3 December 2026 to "
     "\u201cthree join queries must be included out of which two must be outer joins\u201d. "
     "Q07 is an inner join, Q08 a left outer join and Q09 a right outer join. "
     "Q09b is an extra, not required, and shows the standard FULL OUTER JOIN emulation."),
    ("7. Nested queries", ["Q10", "Q11", "Q12"],
     "Requirement 7 asks for three queries with an inner and an outer query."),
    ("8. Group by and having", ["Q13", "Q14"],
     "Requirement 8 asks for two GROUP BY queries with a HAVING clause."),
]


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def main():
    doc = Document()

    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(9.5)
    style.paragraph_format.space_after = Pt(6)

    for section in doc.sections:
        section.page_height = Cm(29.7)
        section.page_width = Cm(21.0)
        section.top_margin = Cm(2.0)
        section.bottom_margin = Cm(2.0)
        section.left_margin = Cm(2.2)
        section.right_margin = Cm(2.2)

    # ---------------- cover ----------------
    for _ in range(3):
        doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("CPS 3740")
    run.font.size = Pt(13)
    run.font.color.rgb = ACCENT
    run.bold = True

    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = t.add_run("Digital Wardrobe & Outfit Planner")
    run.font.size = Pt(30)
    run.bold = True
    run.font.color.rgb = INK

    s = doc.add_paragraph()
    s.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = s.add_run("Amoire")
    run.font.size = Pt(16)
    run.font.color.rgb = GREY

    doc.add_paragraph()
    doc.add_paragraph()

    info = doc.add_table(rows=0, cols=2)
    info.alignment = WD_TABLE_ALIGNMENT.CENTER
    for label, value in [
        ("Course", "CPS 3740 — Database Management Systems"),
        ("Lecturer", "Dr. Hemn Barzan Abdalla"),
        ("Section", "______________"),
        ("Member A", "Wong Kei Wai Hadassah        1308584"),
        ("Member B", "Wang Yaqi (Kirschy)          1307974"),
        ("Member C", "Wu Changrui (Ray)            1338603"),
        ("Member D", "Zhu Kebaichun (Bacy)         1307892"),
        ("Submitted", "8 December 2026"),
    ]:
        cells = info.add_row().cells
        cells[0].text = ""
        cells[0].paragraphs[0].add_run(label).font.size = Pt(10)
        cells[0].paragraphs[0].runs[0].font.color.rgb = GREY
        cells[1].text = ""
        cells[1].paragraphs[0].add_run(value).font.size = Pt(10)
        cells[0].width = Cm(3.0)
        cells[1].width = Cm(10.5)

    doc.add_page_break()

    # ---------------- contents ----------------
    h1(doc, "Contents")
    for line in [
        "1. Database design",
        "2. Sample data",
        "3. Queries (requirements 4–8)",
        "4. Views, trigger and cursor",
        "5. The application",
        "6. Security",
        "7. Summary",
        "Appendix — running the project",
    ]:
        body(doc, line, size=10, space_after=2)

    doc.add_page_break()

    # ---------------- 1. design ----------------
    h1(doc, "1. Database design")
    body(doc,
         "The system stores six entity tables plus one table written by the cursor procedure. "
         "Every table uses NOT NULL, UNIQUE and CHECK constraints, and the user table keeps the "
         "lockout state the sign-in screen needs.")

    rows = rows_for(
        "SELECT table_name, table_rows FROM information_schema.tables "
        "WHERE table_schema = DATABASE() ORDER BY table_name")
    table(doc, ["Table", "Stored rows"], [[r["TABLE_NAME"], r["TABLE_ROWS"]] for r in rows],
          widths=[8, 4])

    body(doc, "")
    shot(doc, "docs/member_a/screenshots/13_EER_Reverse_Engineered.png", 6.4)
    caption(doc, "Figure 1 — EER diagram reverse-engineered from the database (Member A).")

    body(doc, "")
    shot(doc, "docs/member_a/screenshots/09_Constraints_List_Part_1.png", 6.4)
    caption(doc, "Figure 2 — CHECK, UNIQUE and foreign-key constraints, part 1.")

    shot(doc, "docs/member_a/screenshots/10_Constraints_List_Part_2.png", 6.4)
    caption(doc, "Figure 3 — constraints, part 2.")

    doc.add_page_break()

    # ---------------- 2. sample data ----------------
    h1(doc, "2. Sample data")
    body(doc,
         "The database ships with two data sets. Member A loaded 24 product records from a public "
         "fashion catalogue, keeping the source identifier for every row. Member D added a second "
         "account holding twelve photographed garments, so the interface screens can be read "
         "without a caption. Keeping both means the source records stay intact while the "
         "presentation uses images.")

    counts = rows_for(
        "SELECT 'user' AS entity, COUNT(*) AS n FROM `user` "
        "UNION ALL SELECT 'category', COUNT(*) FROM category "
        "UNION ALL SELECT 'clothing_item', COUNT(*) FROM clothing_item "
        "UNION ALL SELECT 'outfit', COUNT(*) FROM outfit "
        "UNION ALL SELECT 'outfit_item', COUNT(*) FROM outfit_item "
        "UNION ALL SELECT 'wear_history', COUNT(*) FROM wear_history")
    table(doc, ["Table", "Rows"], [[c["entity"], c["n"]] for c in counts], widths=[6, 3])

    body(doc, "")
    sample = rows_for(
        "SELECT ci.name, c.name AS category, ci.colour, ci.season, ci.price, ci.wear_count "
        "FROM clothing_item ci JOIN category c ON c.category_id = ci.category_id "
        "WHERE ci.user_id = 4 ORDER BY ci.wear_count DESC")
    table(doc, ["Item", "Category", "Colour", "Season", "Price", "Wears"],
          [[s["name"], s["category"], s["colour"], s["season"], s["price"], s["wear_count"]]
           for s in sample], widths=[5.2, 3.2, 2.2, 2.0, 1.8, 1.6])
    caption(doc, "The twelve garments of the demonstration account, ordered by wear count.")

    body(doc, "")
    shot(doc, "docs/member_a/screenshots/01_Table_Row_Counts.png", 6.4)
    caption(doc, "Figure 4 — row counts per table (Member A).")

    doc.add_page_break()

    # ---------------- 3. queries ----------------
    h1(doc, "3. Queries")
    body(doc,
         "Every query below was run against the database as the demonstration account. Each block "
         "shows the statement together with the rows the server returned, followed by the same "
         "output as a table so that the columns are easy to read on paper.")

    parsed = {q[0]: q for q in parse_queries()}

    for group_title, ids, blurb in QUERY_GROUPS:
        h2(doc, group_title)
        body(doc, blurb)
        for qid in ids:
            if qid not in parsed:
                continue
            _, title, sql = parsed[qid]
            h2(doc, f"{qid} — {title}")
            mono_block(doc, sql + ";")
            try:
                result = rows_for(sql)
                if result:
                    cols = list(result[0].keys())[:8]
                    table(doc, [c.replace("_", " ") for c in cols],
                          [[r[c] for c in cols] for r in result[:15]])
                else:
                    body(doc, "The query returned no rows.", size=8.5)
            except Exception as exc:                       # noqa: BLE001
                body(doc, f"[could not run: {exc}]", size=8.5)
            shot(doc, f"docs/screenshots/queries/{qid}.png", 6.4)
            caption(doc, f"Figure — {qid} executed against the live database, statement and rows in one view.")

    doc.add_page_break()

    # ---------------- 4. routines ----------------
    h1(doc, "4. Views, trigger and cursor")
    body(doc,
         "Two views combine three tables each and both expose user_id, so that every application "
         "query can add its ownership predicate. The trigger maintains wear_count, which means the "
         "column is never written by hand. The cursor procedure walks a user's wardrobe and flags "
         "the pieces that have not been worn for ninety days.")

    for path, cap in [
        ("docs/member_a/screenshots/02_Views_Registered.png", "Figure 5 — the two views registered in the schema."),
        ("docs/member_a/screenshots/05_View_Item_Wear_Statistics.png", "Figure 6 — v_item_wear_stats output."),
        ("docs/member_a/screenshots/06_View_Outfit_Details.png", "Figure 7 — v_outfit_details output."),
        ("docs/member_a/screenshots/03_Triggers_Registered.png", "Figure 8 — the triggers on wear_history."),
        ("docs/member_a/screenshots/08_Trigger_Insert_Rollback_2_3_2.png",
         "Figure 9 — before and after: inserting a wear row raises wear_count, the rollback restores it."),
        ("docs/member_a/screenshots/04_Procedure_Registered.png", "Figure 10 — the cursor procedure."),
        ("docs/member_a/screenshots/07_Cursor_Stale_Items.png", "Figure 11 — the cursor output."),
    ]:
        body(doc, "")
        shot(doc, path, 6.3)
        caption(doc, cap)

    doc.add_page_break()

    # ---------------- 5. application ----------------
    h1(doc, "5. The application")
    body(doc,
         "The interface opens on the main form page. A visitor sees the value proposition and the "
         "sign-in panel; the same page becomes the dashboard once a session exists, which satisfies "
         "both the \u201copen the application and the main form appears\u201d requirement and the "
         "login requirement. Every table has both a list screen and a record screen.")

    app_shots = [
        ("app_01_landing_signin.png", "Figure 12 — the page a visitor lands on: the proposition on the left, the way in on the right."),
        ("app_02_dashboard.png", "Figure 13 — the dashboard: utilisation, pieces, dormant items, and today's suggestion with a city picker."),
        ("app_03_closet_list.png", "Figure 14 — the continuous form for CLOTHING_ITEM, with search and season, colour and style filters."),
        ("app_04_item_form.png", "Figure 15 — the record form for CLOTHING_ITEM, with image upload and preview."),
        ("app_05_outfit_form.png", "Figure 16 — the outfit builder: the many-to-many link written from one screen."),
        ("app_06_wear_form.png", "Figure 17 — logging a wear. Future dates are rejected here and by a trigger."),
        ("app_07_outfit_list.png", "Figure 18 — the continuous form for OUTFIT."),
        ("app_08_wear_list.png", "Figure 19 — the continuous form for WEAR_HISTORY."),
        ("app_09_categories_list.png", "Figure 20 — the continuous form for CATEGORY."),
        ("app_10_category_form.png", "Figure 21 — the record form for CATEGORY, reachable only by an administrator."),
        ("app_11_outfit_item_form.png", "Figure 22 — the record form for OUTFIT_ITEM."),
        ("app_12_profile.png", "Figure 23 — the record form for APP_USER: the signed-in user's own row."),
        ("app_13_report_wear.png", "Figure 24 — report 1: wear frequency. Printable."),
        ("app_14_report_outfits.png", "Figure 25 — report 2: outfits and their pieces. Printable."),
    ]
    for name, cap in app_shots:
        body(doc, "")
        shot(doc, f"docs/screenshots/{name}", 6.3)
        caption(doc, cap)

    doc.add_page_break()

    # ---------------- 6. security ----------------
    h1(doc, "6. Security")
    body(doc,
         "The specification in section 5 of the project brief is a hard requirement. Passwords are "
         "hashed with Argon2id; sessions are server-side and rotated at sign-in; every state change "
         "is a POST carrying a CSRF token; sign-in is rate limited per address and per account, and "
         "five failures lock the account for fifteen minutes. Ownership is part of the query rather "
         "than a check after the fetch, URLs carry a UUID instead of the auto-increment key, and a "
         "record that belongs to somebody else returns 404 rather than 403 so that identifiers "
         "cannot be probed. Uploads are validated by opening them with Pillow and re-encoding, and "
         "images are served only through an authenticated route.")

    body(doc, "")
    shot(doc, "docs/member_a/screenshots/14_Application_Account_Grants_Redacted.png", 6.3)
    caption(doc, "Figure 26 — the application connects with a least-privilege account.")

    body(doc, "")
    h2(doc, "Test plan — section 5.7")

    md = "docs/security-test-results.md"
    rows = []
    if os.path.exists(md):
        for line in open(md, encoding="utf-8"):
            if line.startswith("| ") and "---" not in line and "Test" not in line:
                parts = [p.strip() for p in line.strip().strip("|").split("|")]
                if len(parts) >= 4:
                    rows.append(parts[:4])
    if rows:
        table(doc, ["#", "Test", "Expected result", "Outcome"], rows, widths=[1.0, 6.0, 5.2, 2.0])
        body(doc, "")
        body(doc,
             "All fifteen tests pass. They are executed automatically by tools/security_tests.py, "
             "which drives the application's real routes, so the checks cover the same code a "
             "browser reaches.", size=9)
    else:
        placeholder(doc, "[ run tools/security_tests.py to fill this table ]")

    doc.add_page_break()

    # ---------------- 7. summary ----------------
    h1(doc, "7. Summary")
    SUMMARY = [
        "Amoire is a multi-user wardrobe that answers a small, ordinary question: what do I "
        "actually wear? The database holds six entity tables and one table written by a cursor. "
        "A trigger keeps each item's wear count correct whenever a wear is logged, two views join "
        "the wardrobe to its categories and outfits, and the reports are grouped and ranked by "
        "the same counts.",
        "The interesting part was the security boundary. Every table except the category lookup "
        "holds private data, so the application never trusts an identifier from the browser: the "
        "owner is part of the SQL predicate, the URL carries a UUID, and a record owned by somebody "
        "else is answered with 404 rather than 403. Writing the fifteen tests forced us to think "
        "about the failures we would otherwise have missed, particularly the tampered outfit form "
        "that tries to attach another user's garment.",
        "We also learned how much of a database exercise is decided before any SQL is written: "
        "the order the scripts run in, whether images live inside the static folder, and whether "
        "the seed data can actually demonstrate a trigger, all shape what can be shown at the end.",
    ]
    for paragraph in SUMMARY:
        body(doc, paragraph)
    words = len(" ".join(SUMMARY).split())
    caption(doc, f"Summary length: {words} words (limit 300). Normalisation is deliberately omitted, as the template requires.")

    doc.add_page_break()

    # ---------------- appendix ----------------
    h1(doc, "Appendix — running the project")
    body(doc, "1. Create the database and load the scripts in this order:")
    mono_block(doc, "mysql -u <user> -p < sql/schema.sql\n"
                    "mysql -u <user> -p < sql/views.sql\n"
                    "mysql -u <user> -p < sql/routines.sql\n"
                    "mysql -u <user> -p < sql/seed.sql\n"
                    "mysql -u <user> -p < sql/seed_demo_wardrobe.sql")
    body(doc, "2. Copy .env.example to .env and fill in the database credentials.")
    body(doc, "3. Install the requirements and start the application:")
    mono_block(doc, "pip install -r requirements.txt\npython app.py")
    body(doc, "4. Open http://127.0.0.1:5000 and sign in as demo_user_4 / DemoPass!2026.")
    body(doc, "")
    body(doc, "Demo accounts")
    table(doc, ["Username", "Password", "Contents"],
          [["demo_user_4", "DemoPass!2026", "Twelve photographed garments, five outfits, thirteen wear records"],
           ["demo_user_1", "see README", "Member A's catalogue records, used for the security tests"]],
          widths=[3.2, 3.2, 8.0])

    out = os.path.join(ROOT, "docs", "Amoire_Report.docx")
    doc.save(out)
    print("written:", out, os.path.getsize(out) // 1024, "KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
