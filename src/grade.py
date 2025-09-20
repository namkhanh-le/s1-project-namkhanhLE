from datetime import datetime
import os
from typing import Dict, Tuple, List, Any

from welcome_page import connect, format_date
from population import replace_in_html  # re-using your helper

def fetch_all_student_names():
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute("""
            SELECT CONCAT(c.contact_first_name, ' ', c.contact_last_name) AS fullname
            FROM students s
            JOIN contacts c ON s.student_contact_ref = c.contact_email
            ORDER BY fullname;
        """)
        rows = cursor.fetchall()
    return [row[0] for row in rows]   # list of full names


# Example: if you want to parse from a column pasted from DB:
# names_column = """Albina Glick\nAmmie Corrio\n..."""
# names = [line.strip() for line in names_column.strip().splitlines() if line.strip()]

# Map raw population period to a display intake label (adjust as you need)
intake_mapping: Dict[str, str] = {
    "FALL": "F2020",
    "SPRING": "S2021",
}

TEMPLATE_PATH = "../sites/grades.html"
GRADE_ROW_FRAGMENT = "../sites/grade_row_fragment.html"
OUTPUT_DIR = "../sites/grade_html"


def ensure_dir_for_file(path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)


def fetch_student_grades(cursor, full_name: str) -> List[Tuple[Any, ...]]:
    """
    Returns rows:
      (student_email, first_name, last_name, fullname, period, population_code, course_code, weighted_avg)
    One row per (student, course_code).
    """
    cursor.execute(
        """
        SELECT
            s.student_epita_email,
            c.contact_first_name,
            c.contact_last_name,
            CONCAT(c.contact_first_name, ' ', c.contact_last_name) AS fullname,
            s.student_population_period_ref,
            s.student_population_code_ref,
            g.grade_course_code_ref,
            -- Safe, numeric weighted average per course
            (SUM(g.grade_score * e.exam_weight)::numeric
             / NULLIF(SUM(e.exam_weight), 0)) AS weighted_avg
        FROM contacts  c
        JOIN students  s ON c.contact_email = s.student_contact_ref
        JOIN grades    g ON s.student_epita_email = g.grade_student_epita_email_ref
        JOIN exams     e ON g.grade_course_code_ref = e.exam_course_code
        WHERE CONCAT(c.contact_first_name, ' ', c.contact_last_name) = %s
        GROUP BY
            s.student_epita_email,
            c.contact_first_name,
            c.contact_last_name,
            fullname,
            s.student_population_period_ref,
            s.student_population_code_ref,
            g.grade_course_code_ref
        ORDER BY g.grade_course_code_ref;
        """,
        (full_name,),
    )
    return cursor.fetchall()


def format_numeric_grade(value) -> str:
    """
    Convert decimal/float to a compact string:
    10.0 -> '10', 10.50 -> '10.5', 10.25 -> '10.25'
    """
    if value is None:
        return ""
    try:
        s = str(float(value))
    except Exception:
        return str(value)
    return s.rstrip("0").rstrip(".") if "." in s else s


def build_grade_page_for(full_name: str) -> None:
    slug = full_name.replace(" ", "_")
    out_file = os.path.join(OUTPUT_DIR, f"{slug}.html")
    ensure_dir_for_file(out_file)

    with connect() as connection, connection.cursor() as cursor:
        rows = fetch_student_grades(cursor, full_name)

    # Load templates
    with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
        html = f.read()
    with open(GRADE_ROW_FRAGMENT, "r", encoding="utf-8") as f:
        row_fragment = f.read()

    # Prepare replacements that don’t depend on per-row iteration
    html = html.replace("%full_name%", full_name)

    # Build the grade rows
    grade_rows = ""
    # We’ll capture major/period from the first row if available
    major_display = ""
    intake_display = ""

    for (student_email,
         first_name,
         last_name,
         fullname_from_db,
         period,
         population_code,
         course_code,
         weighted_avg) in rows:

        grade_str = format_numeric_grade(weighted_avg)
        row_html = (
            row_fragment
            .replace(r"%student_email%", str(student_email))
            .replace(r"%student_fname%", str(first_name))
            .replace(r"%student_lname%", str(last_name))
            .replace(r"%course_id%", str(course_code))
            .replace(r"%grade%", grade_str)
        )
        grade_rows += row_html

        # Set display values once
        if not major_display:
            major_display = str(population_code or "")
        if not intake_display:
            raw_period = (period or "").upper()
            intake_display = intake_mapping.get(raw_period, raw_period)

    # Final replacements (handle empty data as well)
    html = replace_in_html(
        html,
        {
            "%major%": major_display,
            "%intake%": intake_display,
            "%grade_rows%": grade_rows,
            "%datetime%": format_date(datetime.now()),
        },
    )

    with open(out_file, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"Created {out_file}")


def main():
    names = fetch_all_student_names()
    for full_name in names:
        build_grade_page_for(full_name)


if __name__ == "__main__":
    main()
