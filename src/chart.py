# chart.py

import os
import math
import matplotlib.pyplot as plt
from welcome_page import connect

OUTPUT_DIR = "../sites/charts"
POP_IMG = os.path.join(OUTPUT_DIR, "population.png")
ATT_IMG = os.path.join(OUTPUT_DIR, "attendance.png")

colors = [
    "#4E79A7",  # muted blue
    "#A0CBE8",  # light steel blue
    "#59A14F",  # green
    "#9C755F",  # brownish
    "#F28E2B",  # orange
]

POP_SQL = """
SELECT
    s.student_population_code_ref,
    ROUND(100.0 * COUNT(*) / NULLIF((SELECT COUNT(*) FROM students), 0), 1) AS percentage
FROM students s
GROUP BY s.student_population_code_ref
ORDER BY s.student_population_code_ref;
"""

ATT_SQL = """
SELECT
    s.student_population_code_ref,
    COALESCE(ROUND(100.0 * AVG((a.attendance_presence)::int), 0), 0) AS percentage
FROM students s
LEFT JOIN attendance a
    ON a.attendance_student_ref = s.student_epita_email
GROUP BY s.student_population_code_ref
ORDER BY s.student_population_code_ref;
"""

def ensure_dir_for_file(path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)

def expand_colors(n: int):
    times = (n + len(colors) - 1) // len(colors)
    return (colors * times)[:n]

def sanitize_series(data):
    labels, values = [], []
    for k, v in data:
        if v is None:
            continue
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if math.isnan(f) or math.isinf(f):
            continue
        labels.append(str(k))
        values.append(f)
    return labels, values

def draw_pie_chart(data, output_filename, title="Populations"):
    labels, values = sanitize_series(data)
    if not values or sum(values) <= 0:
        print(f"[pie] No positive data to plot for '{title}'. Skipping.")
        return

    ensure_dir_for_file(output_filename)
    palette = expand_colors(len(values))

    plt.figure()
    plt.rcParams["font.size"] = 13
    plt.pie(
        values,
        labels=labels,
        colors=palette,
        autopct="%1.1f%%",
        textprops={"fontsize": 11},
    )
    plt.axis("equal")
    plt.title(title, pad=20)
    plt.tight_layout()
    plt.savefig(output_filename, dpi=150)
    plt.close()
    print(f"[pie] Saved: {output_filename}")

def draw_bar_chart(data, output_filename, title="Overall attendance",
                   xlabel="Majors", ylabel="Attendance percentage"):
    categories, values = sanitize_series(data)
    if not values:
        print(f"[bar] No data to plot for '{title}'. Skipping.")
        return

    ensure_dir_for_file(output_filename)
    palette = expand_colors(len(values))

    plt.figure()
    width = 0.5
    plt.bar(categories, values, color=palette, width=width)

    for i, v in enumerate(values):
        plt.text(i, v + 0.1, f"{v:.0f}%", ha="center", va="bottom", fontsize=10)

    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.title(title, pad=20)
    plt.tight_layout()
    plt.savefig(output_filename, dpi=150)
    plt.close()
    print(f"[bar] Saved: {output_filename}")

def main():
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute(POP_SQL)
        pop_percentage = cursor.fetchall()

        cursor.execute(ATT_SQL)
        att_percentage = cursor.fetchall()

    draw_pie_chart(pop_percentage, POP_IMG, title="Populations")
    draw_bar_chart(att_percentage, ATT_IMG, title="Overall attendance",
                   xlabel="Majors", ylabel="Attendance percentage")

if __name__ == "__main__":
    main()
