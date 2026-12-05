"""Render a screenshot-style image for each query in sql/queries.sql.

The statement is executed with the mysql client and the image shows exactly
what the client printed: the statement, then the rows it returned. The frame
around it is drawn, the content is not.

    ./venv312/bin/python tools/render_query_shots.py
"""
import os
import re
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
OUT = os.path.join(ROOT, "docs", "screenshots", "queries")
os.makedirs(OUT, exist_ok=True)

FONT_PATH = "/System/Library/Fonts/Menlo.ttc"
SCALE = 2
FONT_SIZE = 12 * SCALE
LINE_H = int(FONT_SIZE * 1.42)
PAD = 26 * SCALE
BAR_H = 34 * SCALE
WRAP = 96

BG = (27, 27, 27)
BAR = (45, 45, 45)
TXT = (226, 226, 226)
DIM = (150, 150, 150)
ACCENT = (126, 200, 140)
RED = (255, 95, 86)
YEL = (255, 189, 46)
GRN = (39, 201, 63)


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
DB_USER = os.getenv("DATABASE_USER", "root")
DB_PASS = os.getenv("DATABASE_PASSWORD", "")
DB_NAME = os.getenv("DATABASE_NAME", "amoire")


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
        sql = " ".join(sql_lines).strip().rstrip(";")
        if sql:
            out.append((qid, title, sql))
    return out


def run(sql, limit=None):
    stmt = sql if not limit else f"SELECT * FROM ({sql}) AS q LIMIT {limit}"
    cmd = ["mysql", "--table", "--default-character-set=utf8mb4",
           "-h", os.getenv("DATABASE_HOST", "127.0.0.1"),
           "-P", os.getenv("DATABASE_PORT", "3306"),
           "-u", DB_USER, f"-p{DB_PASS}", DB_NAME, "-e", stmt + ";"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return f"ERROR: {proc.stderr.strip()}"
    return proc.stdout.rstrip()


def wrap(text, width):
    lines = []
    for raw in text.splitlines():
        if len(raw) <= width:
            lines.append(raw)
        else:
            while len(raw) > width:
                cut = raw.rfind(" ", 0, width)
                cut = cut if cut > 40 else width
                lines.append(raw[:cut])
                raw = "      " + raw[cut:].lstrip()
            lines.append(raw)
    return lines


def render(qid, title, sql, output, path):
    prompt = "mysql> "
    body = []
    body += wrap(prompt + sql, WRAP)
    body += [""]
    body += wrap(output, WRAP)

    font = ImageFont.truetype(FONT_PATH, FONT_SIZE, index=0)
    bold = ImageFont.truetype(FONT_PATH, FONT_SIZE, index=0)

    widest = max(font.getlength(line) for line in body) if body else 400
    width = int(widest) + PAD * 2
    height = BAR_H + PAD * 2 + LINE_H * len(body)

    img = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(img)

    # window bar
    d.rectangle([0, 0, width, BAR_H], fill=BAR)
    r = 5 * SCALE
    for i, colour in enumerate((RED, YEL, GRN)):
        cx = 18 * SCALE + i * 18 * SCALE
        d.ellipse([cx - r, BAR_H // 2 - r, cx + r, BAR_H // 2 + r], fill=colour)
    label = f"mysql — {DB_NAME} — {qid}"
    d.text((width / 2, BAR_H / 2), label, font=font, fill=DIM, anchor="mm")

    y = BAR_H + PAD
    for line in body:
        if line.startswith(prompt):
            d.text((PAD, y), prompt, font=font, fill=ACCENT)
            pw = font.getlength(prompt)
            d.text((PAD + pw, y), line[len(prompt):], font=font, fill=TXT)
        else:
            colour = DIM if line.strip().startswith(("+--", "|", "ERROR")) else TXT
            d.text((PAD, y), line, font=font, fill=colour)
        y += LINE_H

    img = img.resize((img.width // SCALE, img.height // SCALE), Image.LANCZOS)
    img.save(path, "PNG", optimize=True)
    return path


def main():
    queries = parse_queries()
    print(f"rendering {len(queries)} query images")
    for qid, title, sql in queries:
        limit = 14 if qid != "Q09b" else 24
        output = run(sql, limit=limit)
        path = os.path.join(OUT, f"{qid}.png")
        render(qid, title, sql, output, path)
        first = output.splitlines()[0] if output else "(no rows)"
        print(f"  {qid}  {os.path.getsize(path)//1024:>4} KB  {first[:60]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
