
import sqlite3

DATABASE = "studyflow.db"


def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def create_tables():
    connection = get_db_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            subject TEXT NOT NULL,
            deadline TEXT NOT NULL,
            priority TEXT DEFAULT 'Medium',
            status TEXT DEFAULT 'Pending',
            completed_at TEXT DEFAULT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    assignment_columns = connection.execute(
        "PRAGMA table_info(assignments)"
    ).fetchall()

    assignment_column_names = [
        column["name"] for column in assignment_columns
    ]

    if "completed_at" not in assignment_column_names:
        connection.execute(
            "ALTER TABLE assignments ADD COLUMN completed_at TEXT"
        )

    connection.execute("""
        CREATE TABLE IF NOT EXISTS study_schedule (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            subject TEXT NOT NULL,
            study_date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            completed INTEGER DEFAULT 0,
            completed_at TEXT DEFAULT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    schedule_columns = connection.execute(
        "PRAGMA table_info(study_schedule)"
    ).fetchall()

    schedule_column_names = [
        column["name"] for column in schedule_columns
    ]

    if "completed" not in schedule_column_names:
        connection.execute(
            "ALTER TABLE study_schedule ADD COLUMN completed INTEGER DEFAULT 0"
        )

    if "completed_at" not in schedule_column_names:
        connection.execute(
            "ALTER TABLE study_schedule ADD COLUMN completed_at TEXT"
        )

    # Store completed Pomodoro focus sessions.
    connection.execute("""
        CREATE TABLE IF NOT EXISTS pomodoro_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            duration_minutes INTEGER NOT NULL DEFAULT 25,
            completed_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    connection.commit()
    connection.close()


if __name__ == "__main__":
    create_tables()
    print("LOSTUDYLA database updated successfully!")
