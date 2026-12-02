"""
Additional Exercise 2: Attendance Recording System (CLI)

Marks each student as Present or Absent on a given date and stores the
records in a related table (attendance -> students). Uses SQLite's DATE()
function for date processing, parameterized queries, and filtering by
student or by date.

Run:  python ex2_attendance_recording.py
"""

import os
import sqlite3
from contextlib import closing
from datetime import datetime

# Always create the database next to this script, no matter where it is run from
DB_NAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "attendance.db")

STUDENTS = [
    "Anna Reyes",
    "Carlos Dela Cruz",
    "Mika Santos",
    "Juan Dizon",
    "Maria Lopez",
    "Shanellie Dantes",
]

# (student_id, date, status) sample records so the filters have something to show
SAMPLE_ATTENDANCE = [
    (1, "2026-12-01", "Present"),
    (2, "2026-12-01", "Absent"),
    (3, "2026-12-01", "Present"),
    (1, "2026-12-02", "Present"),
    (2, "2026-12-02", "Present"),
    (6, "2026-12-02", "Absent"),
]

VALID_STATUS = {"present": "Present", "p": "Present", "absent": "Absent", "a": "Absent"}


# ---------------------------------------------------------------- database setup
def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_tables(conn):
    with conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL UNIQUE
            )
        """)
        # Related table: one row per student per date
        conn.execute("""
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                attendance_date TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('Present', 'Absent')),
                UNIQUE (student_id, attendance_date),
                FOREIGN KEY (student_id) REFERENCES students (id)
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
            "INSERT INTO attendance (student_id, attendance_date, status) "
            "VALUES (?, DATE(?), ?)",
            SAMPLE_ATTENDANCE,
        )


# ---------------------------------------------------------------- helpers
def find_student(conn, text):
    """Find a student by ID number or by full name. Returns (id, full_name) or None."""
    text = text.strip()
    if text.isdigit():
        return conn.execute(
            "SELECT id, full_name FROM students WHERE id = ?", (int(text),)
        ).fetchone()
    return conn.execute(
        "SELECT id, full_name FROM students WHERE LOWER(full_name) = LOWER(?)",
        (text,),
    ).fetchone()


def get_date(conn, prompt):
    """
    Ask for a date (YYYY-MM-DD). Press Enter for today.
    The text is checked with Python, then normalized by SQLite's DATE() function.
    Returns the date string, or None if the input is invalid.
    """
    text = input(prompt).strip()
    if text == "":
        return conn.execute("SELECT DATE('now', 'localtime')").fetchone()[0]
    try:
        datetime.strptime(text, "%Y-%m-%d")  # rejects things like 2026-02-30
    except ValueError:
        print("Invalid date. Use the format YYYY-MM-DD (example: 2026-12-03).")
        return None
    return conn.execute("SELECT DATE(?)", (text,)).fetchone()[0]


def list_students(conn):
    print("\nStudents:")
    for student_id, name in conn.execute(
        "SELECT id, full_name FROM students ORDER BY id"
    ):
        print(f"  {student_id:<3} {name}")


# ---------------------------------------------------------------- menu actions
def mark_attendance(conn):
    list_students(conn)
    student = find_student(conn, input("\nEnter student name or ID: "))
    if student is None:
        print("Student not found.")
        return
    student_id, student_name = student

    date_value = get_date(conn, "Enter date (YYYY-MM-DD, press Enter for today): ")
    if date_value is None:
        return

    status_text = input("Attendance status (Present/Absent): ").strip().lower()
    status = VALID_STATUS.get(status_text)
    if status is None:
        print("Invalid status. Enter Present or Absent.")
        return

    existing = conn.execute(
        "SELECT status FROM attendance WHERE student_id = ? AND attendance_date = DATE(?)",
        (student_id, date_value),
    ).fetchone()

    # Insert a new record, or update it if this student already has one for this date
    with conn:
        conn.execute(
            """
            INSERT INTO attendance (student_id, attendance_date, status)
            VALUES (?, DATE(?), ?)
            ON CONFLICT (student_id, attendance_date)
            DO UPDATE SET status = excluded.status
            """,
            (student_id, date_value, status),
        )

    if existing:
        print(f"Updated: {student_name} on {date_value} changed from "
              f"{existing[0]} to {status}.")
    else:
        print(f"Saved: {student_name} marked {status} on {date_value}.")


def view_by_student(conn):
    list_students(conn)
    student = find_student(conn, input("\nEnter student name or ID: "))
    if student is None:
        print("Student not found.")
        return

    rows = conn.execute(
        """
        SELECT attendance_date, status
        FROM attendance
        WHERE student_id = ?
        ORDER BY attendance_date
        """,
        (student[0],),
    ).fetchall()

    print(f"\nAttendance of {student[1]}:")
    if not rows:
        print("  (no records yet)")
        return
    for date_value, status in rows:
        print(f"  {date_value}  {status}")

    present = sum(1 for _, status in rows if status == "Present")
    print(f"  Summary: {present} present, {len(rows) - present} absent "
          f"out of {len(rows)} day(s).")


def view_by_date(conn):
    date_value = get_date(conn, "Enter date (YYYY-MM-DD, press Enter for today): ")
    if date_value is None:
        return

    rows = conn.execute(
        """
        SELECT s.full_name, a.status
        FROM attendance a
        JOIN students s ON a.student_id = s.id
        WHERE a.attendance_date = DATE(?)
        ORDER BY s.full_name
        """,
        (date_value,),
    ).fetchall()

    print(f"\nAttendance on {date_value}:")
    if not rows:
        print("  (no records for this date)")
        return
    for name, status in rows:
        print(f"  {name:<20} {status}")


# ---------------------------------------------------------------- main program
def main():
    with closing(get_connection()) as conn:
        create_tables(conn)
        seed_data(conn)

        while True:
            print("\n===== ATTENDANCE RECORDING SYSTEM =====")
            print("1. Mark attendance")
            print("2. View attendance of a student")
            print("3. View attendance on a date")
            print("4. List students")
            print("5. Exit")
            choice = input("Choose an option (1-5): ").strip()

            if choice == "1":
                mark_attendance(conn)
            elif choice == "2":
                view_by_student(conn)
            elif choice == "3":
                view_by_date(conn)
            elif choice == "4":
                list_students(conn)
            elif choice == "5":
                print("Goodbye!")
                break
            else:
                print("Invalid choice. Please enter a number from 1 to 5.")


if __name__ == "__main__":
    main()
