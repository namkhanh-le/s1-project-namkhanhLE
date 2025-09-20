import chart
import population
import grade
import course_grade
import welcome_page

def main():
    print("Step 1: Running chart.py...")
    chart.main()

    print("Step 2: Running population.py...")
    population.main()

    print("Step 3: Running grade.py...")
    grade.main()

    print("Step 4: Running course_grade.py...")
    course_grade.main()

    print("Step 5: Running welcome_page.py...")
    welcome_page.main()

    print("All steps completed successfully ✔")

if __name__ == "__main__":
    main()
