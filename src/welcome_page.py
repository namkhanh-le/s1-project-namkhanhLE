# welcome_page.py

from datetime import datetime
import os
import psycopg
from contextlib import contextmanager

DATABASE_URL = os.getenv("DATABASE_URL", "postgres://postgres:5049@localhost:5432/rdbproject")

@contextmanager
def connect():
    with psycopg.connect(DATABASE_URL) as conn:
        yield conn

def format_date(dt: datetime) -> str:
    return dt.strftime("%d/%m/%Y")

# Population COUNTS (nominal numbers)
POP_SQL = """
SELECT
    s.student_population_code_ref,
    COUNT(*) AS count_students
FROM students s
GROUP BY s.student_population_code_ref
ORDER BY s.student_population_code_ref;
"""

# Attendance PERCENTAGES
ATT_SQL = """
SELECT
    s.student_population_code_ref,
    COALESCE(ROUND(100.0 * AVG((a.attendance_presence)::int), 1), 0) AS percentage
FROM students s
LEFT JOIN attendance a
  ON a.attendance_student_ref = s.student_epita_email
GROUP BY s.student_population_code_ref
ORDER BY s.student_population_code_ref;
"""

# Map DB codes to placeholder suffixes
PLACEHOLDER_KEYS = {
    "AIs": "ais",
    "CS":  "cs",
    "ISM": "ism",
    "DSA": "dsa",
    "SE":  "se",
}

def main():
    # 1) Load template
    with open("../sites/welcome_page.html", "r", encoding="utf-8") as f:
        html = f.read()

    # 2) Fetch data
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute(POP_SQL)
        pop_rows = cursor.fetchall()
        cursor.execute(ATT_SQL)
        att_rows = cursor.fetchall()

    # Build maps
    pop_map = {code: int(count or 0) for code, count in pop_rows}
    att_map = {code: float(pct) for code, pct in att_rows if pct is not None}

    # 3) Defaults + timestamp
    replacements = {
        "%pop_ais%": "0", "%pop_cs%": "0", "%pop_ism%": "0", "%pop_dsa%": "0", "%pop_se%": "0",
        "%att_ais%": "0.0", "%att_cs%": "0.0", "%att_ism%": "0.0", "%att_dsa%": "0.0", "%att_se%": "0.0",
        "%datetime%": format_date(datetime.now()),
    }

    # 4) Fill from DB
    for db_code, key in PLACEHOLDER_KEYS.items():
        if db_code in pop_map:
            replacements[f"%pop_{key}%"] = str(pop_map[db_code])
        if db_code in att_map:
            replacements[f"%att_{key}%"] = f"{att_map[db_code]:.1f}"

    # 5) Apply replacements
    for token, value in replacements.items():
        html = html.replace(token, value)

    # 6) Write output
    out_path = "../sites/index.html"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)

    # Optional: quick sanity print
    print("Welcome page generated at:", out_path)
    print("Counts:",   {k: replacements[f"%pop_{k}%"] for k in ["ais","cs","ism","dsa","se"]})
    print("Attendance:", {k: replacements[f"%att_{k}%"] for k in ["ais","cs","ism","dsa","se"]})

if __name__ == "__main__":
    main()
