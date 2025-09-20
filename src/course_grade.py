# course_grade.py

from datetime import datetime
import os
from typing import List, Tuple, Any

from population import replace_in_html
from welcome_page import connect, format_date

TEMPLATE_PATH = "../sites/course_grade.html"
ROW_FRAGMENT_PATH = "../sites/gcourse_row_frag.html"
OUTPUT_DIR = "../sites/course_grade_html"


def ensure_dir_for_file(path: str) -> None:
    """Create the parent directory for the given file if missing."""
    os.makedirs(os.path.dirname(path), exist_ok=True)


def format_numeric_grade(value) -> str:
    """Convert decimal/float to a compact string: 10.0 -> '10', 10.50 -> '10.5'."""
    if value is None:
        return ""
    try:
        s = str(float(value))
    except Exception:
        return str(value)
    return s.rstrip("0").rstrip(".") if "." in s else s


def fetch_course_codes(cursor) -> List[str]:
    """
    Return a list of course codes that actually have exam/grade data.
    If you want *all* courses, change the query to: SELECT course_code FROM courses ORDER BY course_code;
    """
    cursor.execute(
        """
        SELECT DISTINCT e.exam_course_code
        FROM exams e
        JOIN grades g ON g.grade_course_code_ref = e.exam_course_code
        ORDER BY e.exam_course_code;
        """
    )
    rows = cursor.fetchall()
    return [row[0] for row in rows]


def fetch_course_grades(cursor, course_code: str) -> List[Tuple[Any, ...]]:
    """
    For a given course, return rows:
      (student_email, first_name, last_name, period, population_code,
       grade_course_code, weighted_avg, course_name)
    One row per student for this course.
    """
    cursor.execute(
        """
        SELECT
            s.student_epita_email,
            c.contact_first_name,
            c.contact_last_name,
            s.student_population_period_ref,
            s.student_population_code_ref,
            g.grade_course_code_ref,
            (SUM(g.grade_score * e.exam_weight)::numeric
             / NULLIF(SUM(e.exam_weight), 0)) AS weighted_avg,
            c2.course_name
        FROM contacts c
        JOIN students s ON c.contact_email = s.student_contact_ref
        JOIN grades   g ON s.student_epita_email = g.grade_student_epita_email_ref
        JOIN exams    e ON g.grade_course_code_ref = e.exam_course_code
        JOIN courses c2 ON e.exam_course_code = c2.course_code
        WHERE e.exam_course_code = %s
        GROUP BY
            s.student_epita_email,
            c.contact_first_name,
            c.contact_last_name,
            s.student_population_period_ref,
            s.student_population_code_ref,
            g.grade_course_code_ref,
            c2.course_name
        ORDER BY s.student_population_code_ref, c.contact_last_name, c.contact_first_name;
        """,
        (course_code,),
    )
    return cursor.fetchall()


def build_course_page(course_code: str) -> None:
    """Build a single course page at sites/course_grade_html/<course>.html"""
    out_file = os.path.join(OUTPUT_DIR, f"{course_code}.html")
    ensure_dir_for_file(out_file)

    with connect() as connection, connection.cursor() as cursor:
        rows = fetch_course_grades(cursor, course_code)

    # Load templates
    with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
        html = f.read()
    with open(ROW_FRAGMENT_PATH, "r", encoding="utf-8") as f:
        row_fragment = f.read()

    # Course display name (fallback to code if there are no rows)
    course_display = rows[0][7] if rows else course_code
    html = html.replace("%course%", str(course_display))

    # Build rows, split FALL / SPRING
    fall_rows = ""
    spring_rows = ""

    for (student_email, first_name, last_name, period, population_code,
         grade_course_code, weighted_avg, _course_name) in rows:

        grade_str = format_numeric_grade(weighted_avg)
        row_html = (
            row_fragment
            .replace("%course%", str(grade_course_code))
            .replace("%major%", str(population_code))
            .replace("%email%", str(student_email))
            .replace("%student_fname%", str(first_name))
            .replace("%student_lname%", str(last_name))
            .replace("%grade%", grade_str)
        )
        if (period or "").upper() == "FALL":
            fall_rows += row_html
        else:
            spring_rows += row_html

    # Final replacements
    html = replace_in_html(
        html,
        {
            "%gcourse_rows_fall%": fall_rows,
            "%gcourse_rows_spring%": spring_rows,
            "%datetime%": format_date(datetime.now()),
        },
    )

    with open(out_file, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"Created {out_file}")


def main():
    # Helpful to ensure you're running the expected file
    print("Running:", __file__)

    with connect() as connection, connection.cursor() as cursor:
        course_codes = fetch_course_codes(cursor)

    # If you need to restrict to a subset, filter here (e.g., only SE_*):
    # course_codes = [c for c in course_codes if c.startswith("SE_")]

    for code in course_codes:
        build_course_page(code)


if __name__ == "__main__":
    main()
