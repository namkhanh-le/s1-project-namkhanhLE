# population.py

from datetime import datetime
import os
from welcome_page import connect, format_date

# Configure the populations (majors) you want to generate pages for
majors = ["AIs", "CS", "ISM", "DSA", "SE"]

# Template (source) and output paths
ORIGINAL_TEMPLATE = "../sites/populations.html"
STUD_ROW_FRAGMENT = "../sites/student_row_fragment.html"
COURSE_ROW_FRAGMENT = "../sites/course_row_fragment.html"
OUTPUT_DIR = "../sites/population_html"


def ensure_dir(path: str) -> None:
    """Ensure the directory for the given file path exists."""
    os.makedirs(os.path.dirname(path), exist_ok=True)


def replace_in_html(html_content: str, replacements: dict) -> str:
    """Simple key→value replacement inside an HTML string."""
    for key, value in replacements.items():
        html_content = html_content.replace(key, value)
    return html_content


def fetch_students_data(cursor, major: str):
    """
    Returns rows of:
      (student_email, first_name, last_name, full_name, passed_count, total_courses, population_period)
    A course is 'passed' if weighted average >= 10.
    """
    cursor.execute(
        """
        SELECT
            sub.student_epita_email,
            sub.contact_first_name,
            sub.contact_last_name,
            CONCAT(sub.contact_first_name, ' ', sub.contact_last_name) AS full_name,
            SUM(sub.passed) AS passed,
            COUNT(sub.passed) AS total,
            sub.student_population_period_ref
        FROM (
            SELECT
                s.student_epita_email,
                c.contact_first_name,
                c.contact_last_name,
                s.student_population_period_ref,
                g.grade_course_code_ref,
                CASE
                    WHEN
                        -- force numeric division and guard divide-by-zero
                        (SUM(g.grade_score * e.exam_weight)::numeric
                         / NULLIF(SUM(e.exam_weight), 0)) >= 10
                    THEN 1 ELSE 0
                END AS passed
            FROM students s
            JOIN contacts  c ON s.student_contact_ref = c.contact_email
            JOIN grades    g ON s.student_epita_email = g.grade_student_epita_email_ref
            JOIN exams     e ON g.grade_course_code_ref = e.exam_course_code
            WHERE s.student_population_code_ref = %s
            GROUP BY
                s.student_epita_email,
                c.contact_first_name,
                c.contact_last_name,
                s.student_population_period_ref,
                g.grade_course_code_ref
        ) AS sub
        GROUP BY
            sub.student_epita_email,
            sub.contact_first_name,
            sub.contact_last_name,
            sub.student_population_period_ref
        ORDER BY sub.student_epita_email;
        """,
        (major,),
    )
    return cursor.fetchall()


def fetch_courses_data(cursor, major: str):
    """
    Returns rows of:
      (course_code, course_name, session_count)
    """
    cursor.execute(
        """
        SELECT
            c.course_code,
            c.course_name,
            COUNT(*) AS session_count
        FROM courses c
        JOIN sessions s ON c.course_code = s.session_course_ref
        JOIN programs p ON c.course_code = p.program_course_code_ref
        WHERE p.program_assignment = %s
        GROUP BY c.course_code, c.course_name
        ORDER BY c.course_code;
        """,
        (major,),
    )
    return cursor.fetchall()


def build_population_page(major: str) -> None:
    out_file = os.path.join(OUTPUT_DIR, f"{major}.html")
    ensure_dir(out_file)

    with connect() as connection, connection.cursor() as cursor:
        students_data = fetch_students_data(cursor, major)
        courses_data = fetch_courses_data(cursor, major)

    # Load template
    with open(ORIGINAL_TEMPLATE, "r", encoding="utf-8") as f:
        html = f.read()

    html = html.replace("%major%", major)

    # Load row fragments
    with open(STUD_ROW_FRAGMENT, "r", encoding="utf-8") as f:
        students_rows_fragment = f.read()

    with open(COURSE_ROW_FRAGMENT, "r", encoding="utf-8") as f:
        courses_rows_fragment = f.read()

    # Build student rows (split by FALL / SPRING)
    students_rows_fall = ""
    students_rows_spring = ""

    for tup in students_data:
        student_email = tup[0]
        fname = tup[1]
        lname = tup[2]
        full_name = tup[3] or f"{fname} {lname}"
        passed_count = tup[4]
        total_courses = tup[5]
        period = (tup[6] or "").upper()

        # Grades link uses "First_Last.html" style
        fullname_slug = full_name.replace(" ", "_")
        student_grade_href = f"../grade_html/{fullname_slug}.html"

        row_html = (
            students_rows_fragment
            .replace(r"%grades_href%", student_grade_href)
            .replace(r"%student_email%", str(student_email))
            .replace(r"%student_fname%", str(fname))
            .replace(r"%student_lname%", str(lname))
            .replace(r"%student_fullname%", str(full_name))
            .replace(r"%pass_count%", f"{passed_count}/{total_courses}")
        )

        if period == "FALL":
            students_rows_fall += row_html
        else:
            students_rows_spring += row_html

    # Build course rows
    courses_row = ""
    for course_code, course_name, session_count in courses_data:
        gcourse_href = f"../course_grade_html/{course_code}.html"
        row_html = (
            courses_rows_fragment
            .replace(r"%course_id%", str(course_code))
            .replace(r"%course_name%", str(course_name))
            .replace(r"%sessions_count%", str(session_count))
            .replace("%gcourse_href%", gcourse_href)
        )
        courses_row += row_html

    # Final replacements
    html = replace_in_html(
        html,
        {
            "%students_rows_fall%": students_rows_fall,
            "%students_rows_spring%": students_rows_spring,
            "%courses_rows%": courses_row,
            "%datetime%": format_date(datetime.now()),
        },
    )

    with open(out_file, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"Created {out_file}")


def main():
    for major in majors:
        build_population_page(major)


if __name__ == "__main__":
    main()
