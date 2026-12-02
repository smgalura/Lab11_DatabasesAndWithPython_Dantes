"""
Additional Exercise 1: Course Enrollment Tracker (CLI)

Registers students into courses using a many-to-many relationship
(students <-> enrollments <-> courses). Uses parameterized queries,
duplicate checking, and transactions.

Run:  python ex1_course_enrollment.py
"""

import os
import sqlite3
from contextlib import closing

# Always create the database next to this script, no matter where it is run from
DB_NAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "enrollment.db")

# Predefined course list (at least 5 courses)
COURSES = [
    ("DIFCAL", "Differential Calculus"),
    ("PHYS1", "Physics for Engineers"),
    ("CPROG", "Computer Programming"),
    ("ECIRC", "Electric Circuits"),
    ("ENGDR", "Engineering Drawing"),
    ("ENGCHEM", "Engineering Chemistry"),
]

# Sample students (minimum 10)
STUDENTS = [
    "Anna Reyes",
    "Carlos Dela Cruz",
    "Mika Santos",
    "Juan Dizon",
    "Maria Lopez",
    "Paolo Garcia",
    "Bea Villanueva",
    "Miguel Aquino",
    "Sofia Ramos",
    "Shanellie Dantes",
]

# (student_id, course_id) pairs: 18 enrollments (minimum 15)
ENROLLMENTS = [
    (1, 1), (1, 3), (1, 4),
    (2, 1), (2, 2),
    (3, 3), (3, 5),
    (4, 2), (4, 4),
    (5, 1), (5, 6),
    (6, 3),
    (7, 2), (7, 5),
    (8, 4),
    (9, 1), (9, 3),
    (10, 6),
]


# ---------------------------------------------------------------- database setup
def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON")  # make SQLite enforce FOREIGN KEY rules
    return conn


def create_tables(conn):
    with conn:  # commits on success, rolls back on error
        conn.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL UNIQUE
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS courses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_code TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL
            )
        """)
        # Junction table: one row = one student enrolled in one course
        conn.execute("""
            CREATE TABLE IF NOT EXISTS enrollments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                course_id INTEGER NOT NULL,
                UNIQUE (student_id, course_id),
                FOREIGN KEY (student_id) REFERENCES students (id),
                FOREIGN KEY (course_id) REFERENCES courses (id)
            )
        """)


def seed_data(conn):
    """Insert the sample data only if the database is still empty."""
    count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    if count > 0:
        return
    with conn:
        conn.executemany(
            "INSERT INTO students (full_name) VALUES (?)",
            [(name,) for name in STUDENTS],
        )
        conn.executemany(
            "INSERT INTO courses (course_code, title) VALUES (?, ?)", COURSES
        )
        conn.executemany(
            "INSERT INTO enrollments (student_id, course_id) VALUES (?, ?)",
            ENROLLMENTS,
        )


# ---------------------------------------------------------------- helpers
def find_student(conn, full_name):
    """Return (id, full_name) or None. The search ignores upper/lower case."""
    return conn.execute(
        "SELECT id, full_name FROM students WHERE LOWER(full_name) = LOWER(?)",
        (full_name,),
    ).fetchone()


def print_courses(conn):
    print("\nAvailable courses:")
    print(f"{'ID':<4} {'Code':<10} Title")
    print("-" * 45)
    for course_id, code, title in conn.execute(
        "SELECT id, course_code, title FROM courses ORDER BY id"
    ):
        print(f"{course_id:<4} {code:<10} {title}")


def enroll(conn, student_id, student_name, course_id):
    """Enroll one student in one course. Warn if already enrolled."""
    course = conn.execute(
        "SELECT course_code FROM courses WHERE id = ?", (course_id,)
    ).fetchone()
    if course is None:
        print(f"  Course ID {course_id} does not exist. Skipped.")
        return False

    already = conn.execute(
        "SELECT 1 FROM enrollments WHERE student_id = ? AND course_id = ?",
        (student_id, course_id),
    ).fetchone()
    if already:
        print(f"  WARNING: {student_name} is already enrolled in {course[0]}.")
        return False

    try:
        with conn:
            conn.execute(
                "INSERT INTO enrollments (student_id, course_id) VALUES (?, ?)",
                (student_id, course_id),
            )
    except sqlite3.IntegrityError:
        # Backstop: the UNIQUE constraint also blocks duplicates
        print(f"  WARNING: {student_name} is already enrolled in {course[0]}.")
        return False

    print(f"  Enrolled {student_name} in {course[0]}.")
    return True


# ---------------------------------------------------------------- menu actions
def list_students(conn):
    print("\nRegistered students:")
    for student_id, name in conn.execute(
        "SELECT id, full_name FROM students ORDER BY full_name"
    ):
        print(f"  {student_id:<3} {name}")


def enroll_menu(conn):
    name = input("Enter student's full name: ").strip()
    if not name:
        print("Name cannot be empty.")
        return

    student = find_student(conn, name)
    if student is None:
        answer = input(f"'{name}' is not registered. Register as a new student? (y/n): ")
        if answer.strip().lower() != "y":
            return
        with conn:
            cur = conn.execute("INSERT INTO students (full_name) VALUES (?)", (name,))
        student = (cur.lastrowid, name)
        print(f"Registered new student: {name}")

    student_id, student_name = student
    print_courses(conn)
    raw = input("\nEnter course ID(s) to enroll in (separate with commas, e.g. 1,3): ")

    course_ids = []
    for part in raw.split(","):
        part = part.strip()
        if part.isdigit():
            course_ids.append(int(part))
        elif part:
            print(f"  '{part}' is not a valid course ID. Skipped.")

    if not course_ids:
        print("No valid course IDs entered.")
        return

    print()
    for course_id in course_ids:
        enroll(conn, student_id, student_name, course_id)


def show_student_courses(conn):
    name = input("Enter student's full name: ").strip()
    student = find_student(conn, name)
    if student is None:
        print(f"No student named '{name}' was found.")
        return

    rows = conn.execute(
        """
        SELECT c.id, c.course_code, c.title
        FROM enrollments e
        JOIN courses c ON e.course_id = c.id
        WHERE e.student_id = ?
        ORDER BY c.course_code
        """,
        (student[0],),
    ).fetchall()

    print(f"\nCourses of {student[1]}:")
    if not rows:
        print("  (not enrolled in any course)")
    for course_id, code, title in rows:
        print(f"  [{course_id}] {code} - {title}")


def show_course_students(conn):
    print_courses(conn)
    raw = input("\nEnter course ID: ").strip()
    if not raw.isdigit():
        print("Please enter a valid course ID number.")
        return

    course = conn.execute(
        "SELECT course_code, title FROM courses WHERE id = ?", (int(raw),)
    ).fetchone()
    if course is None:
        print(f"Course ID {raw} does not exist.")
        return

    rows = conn.execute(
        """
        SELECT s.full_name
        FROM enrollments e
        JOIN students s ON e.student_id = s.id
        WHERE e.course_id = ?
        ORDER BY s.full_name
        """,
        (int(raw),),
    ).fetchall()

    print(f"\nStudents enrolled in {course[0]} - {course[1]}:")
    if not rows:
        print("  (no students enrolled)")
    for (full_name,) in rows:
        print(f"  {full_name}")


# ---------------------------------------------------------------- main program
def main():
    with closing(get_connection()) as conn:
        create_tables(conn)
        seed_data(conn)

        while True:
            print("\n===== COURSE ENROLLMENT TRACKER =====")
            print("1. List all courses")
            print("2. List all students")
            print("3. Enroll a student in course(s)")
            print("4. Show all courses of a student")
            print("5. Show all students in a course")
            print("6. Exit")
            choice = input("Choose an option (1-6): ").strip()

            if choice == "1":
                print_courses(conn)
            elif choice == "2":
                list_students(conn)
            elif choice == "3":
                enroll_menu(conn)
            elif choice == "4":
                show_student_courses(conn)
            elif choice == "5":
                show_course_students(conn)
            elif choice == "6":
                print("Goodbye!")
                break
            else:
                print("Invalid choice. Please enter a number from 1 to 6.")


if __name__ == "__main__":
    main()
