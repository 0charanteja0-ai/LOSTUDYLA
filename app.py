
import os

import pg8000.dbapi

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash, jsonify
)

from werkzeug.security import generate_password_hash, check_password_hash
from database import create_tables, get_db_connection
from datetime import date, timedelta, datetime
from dotenv import load_dotenv


load_dotenv()

app = Flask(__name__)

app.secret_key = os.getenv("SECRET_KEY")

if not app.secret_key:
    raise RuntimeError("SECRET_KEY is missing. Check your .env file.")

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(days=7),
    MAX_CONTENT_LENGTH=2 * 1024 * 1024
)

@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault(
        "Permissions-Policy",
        "camera=(), microphone=(), geolocation=()"
    )
    if request.is_secure or os.getenv("RENDER"):
        response.headers.setdefault(
            "Strict-Transport-Security",
            "max-age=31536000; includeSubDomains"
        )
    return response

if os.getenv("RENDER"):
    app.config["SESSION_COOKIE_SECURE"] = True

create_tables()


def login_required():
    return "user_id" in session


def session_minutes(start_time, end_time):
    start = datetime.strptime(str(start_time), "%H:%M")
    end = datetime.strptime(str(end_time), "%H:%M")
    return int((end - start).total_seconds() / 60)


# PUBLIC HOMEPAGE

@app.route("/")
def home():
    if login_required():
        return redirect(url_for("dashboard"))

    return render_template("home.html")


# SEO: ROBOTS.TXT

@app.route("/robots.txt")
def robots():
    content = """User-agent: *
Allow: /

Sitemap: https://lostudyla-zdzq.vercel.app/sitemap.xml
"""
    return content, 200, {"Content-Type": "text/plain; charset=utf-8"}


# SEO: SITEMAP.XML

@app.route("/sitemap.xml")
def sitemap():
    content = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
    <url>
        <loc>https://lostudyla-zdzq.vercel.app/</loc>
    </url>
</urlset>
"""
    return content, 200, {"Content-Type": "application/xml; charset=utf-8"}


# SIGNUP

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Please fill in all fields.")
            return redirect(url_for("signup"))

        if len(name) > 100 or len(email) > 254 or len(password) < 8 or len(password) > 128:
            flash("Use a name under 100 characters, a valid email, and a password between 8 and 128 characters.")
            return redirect(url_for("signup"))

        if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
            flash("Please enter a valid email address.")
            return redirect(url_for("signup"))

        conn = get_db_connection()

        try:
            existing_user = conn.execute(
                "SELECT id FROM users WHERE email = %s",
                (email,)
            ).fetchone()

            if existing_user:
                flash("This email is already registered. Please log in.")
                return redirect(url_for("login"))

            conn.execute(
                """INSERT INTO users (name, email, password)
                   VALUES (%s, %s, %s)""",
                (name, email, generate_password_hash(password))
            )

            conn.commit()
            flash("Account created successfully! Please log in.")
            return redirect(url_for("login"))

        finally:
            conn.close()

    return render_template("signup.html")


# LOGIN

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Enter your email and password.")
            return render_template("login.html")

        conn = get_db_connection()

        try:
            user = conn.execute(
                "SELECT * FROM users WHERE email = %s",
                (email,)
            ).fetchone()
        finally:
            conn.close()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session.permanent = True
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.")

    return render_template("login.html")


# DASHBOARD

@app.route("/dashboard")
def dashboard():
    if not login_required():
        return redirect(url_for("login"))

    user_id = session["user_id"]
    conn = get_db_connection()

    try:
        total = conn.execute(
            """SELECT COUNT(*) AS total_count FROM assignments
               WHERE user_id = %s""",
            (user_id,)
        ).fetchone()["total_count"]

        completed = conn.execute(
            """SELECT COUNT(*) AS total_count FROM assignments
               WHERE user_id = %s AND status = 'Completed'""",
            (user_id,)
        ).fetchone()["total_count"]

        pending = conn.execute(
            """SELECT COUNT(*) AS total_count FROM assignments
               WHERE user_id = %s AND status = 'Pending'""",
            (user_id,)
        ).fetchone()["total_count"]

        productivity = round(completed / total * 100) if total else 0

        upcoming_assignments = conn.execute(
            """SELECT * FROM assignments
               WHERE user_id = %s AND status != 'Completed'
               ORDER BY deadline ASC LIMIT 5""",
            (user_id,)
        ).fetchall()

        today = date.today()
        today_string = today.isoformat()

        today_sessions = conn.execute(
            """SELECT * FROM study_schedule
               WHERE user_id = %s AND study_date = %s
               ORDER BY start_time ASC""",
            (user_id, today_string)
        ).fetchall()

        today_study_minutes = sum(
            session_minutes(item["start_time"], item["end_time"])
            for item in today_sessions
            if item["completed"] == 1
        )

        completed_sessions = conn.execute(
            """SELECT start_time, end_time FROM study_schedule
               WHERE user_id = %s AND completed = 1""",
            (user_id,)
        ).fetchall()

        total_study_minutes = sum(
            session_minutes(item["start_time"], item["end_time"])
            for item in completed_sessions
        )

        completed_session_count = len(completed_sessions)

        # POMODORO STATISTICS

        pomodoro_total = conn.execute(
            """SELECT COUNT(*) AS total_count FROM pomodoro_sessions
               WHERE user_id = %s""",
            (user_id,)
        ).fetchone()["total_count"]

        pomodoro_total_minutes = conn.execute(
            """SELECT COALESCE(SUM(duration_minutes), 0) AS total_minutes
               FROM pomodoro_sessions
               WHERE user_id = %s""",
            (user_id,)
        ).fetchone()["total_minutes"]

        pomodoro_today = conn.execute(
            """SELECT COUNT(*) AS total_count FROM pomodoro_sessions
               WHERE user_id = %s
               AND DATE(completed_at) = %s""",
            (user_id, today_string)
        ).fetchone()["total_count"]

        monday = today - timedelta(days=today.weekday())
        weekly_productivity = []

        for day_number in range(7):
            current_day = monday + timedelta(days=day_number)

            day_count = conn.execute(
                """SELECT COUNT(*) AS total_count FROM assignments
                   WHERE user_id = %s
                   AND status = 'Completed'
                   AND completed_at = %s""",
                (user_id, current_day.isoformat())
            ).fetchone()["total_count"]

            weekly_productivity.append({
                "day": current_day.strftime("%a"),
                "count": day_count,
                "is_today": current_day == today
            })

        maximum = max(
            (item["count"] for item in weekly_productivity),
            default=0
        )

        for item in weekly_productivity:
            item["height"] = (
                max(5, round(item["count"] / maximum * 100))
                if maximum else 5
            )

        weekly_study = []

        for day_number in range(7):
            current_day = monday + timedelta(days=day_number)

            day_sessions = conn.execute(
                """SELECT start_time, end_time FROM study_schedule
                   WHERE user_id = %s
                   AND study_date = %s
                   AND completed = 1""",
                (user_id, current_day.isoformat())
            ).fetchall()

            minutes = sum(
                session_minutes(item["start_time"], item["end_time"])
                for item in day_sessions
            )

            weekly_study.append({
                "day": current_day.strftime("%a"),
                "minutes": minutes,
                "is_today": current_day == today
            })

        maximum_study = max(
            (item["minutes"] for item in weekly_study),
            default=0
        )

        for item in weekly_study:
            item["height"] = (
                max(5, round(item["minutes"] / maximum_study * 100))
                if maximum_study else 5
            )

    finally:
        conn.close()

    return render_template(
        "dashboard.html",
        user_name=session["user_name"],
        total=total,
        completed=completed,
        pending=pending,
        productivity=productivity,
        upcoming_assignments=upcoming_assignments,
        weekly_productivity=weekly_productivity,
        weekly_study=weekly_study,
        today_sessions=today_sessions,
        today_study_minutes=today_study_minutes,
        total_study_minutes=total_study_minutes,
        completed_session_count=completed_session_count,
        pomodoro_total=pomodoro_total,
        pomodoro_total_minutes=pomodoro_total_minutes,
        pomodoro_today=pomodoro_today
    )


# WEEKLY PLANNER

@app.route("/calendar")
def calendar():
    if not login_required():
        return redirect(url_for("login"))

    today = date.today()
    monday = today - timedelta(days=today.weekday())
    week_days = [monday + timedelta(days=offset) for offset in range(7)]
    week_start = week_days[0].isoformat()
    week_end = week_days[-1].isoformat()

    conn = get_db_connection()
    try:
        sessions = conn.execute(
            """SELECT * FROM study_schedule
               WHERE user_id = %s AND study_date >= %s AND study_date <= %s
               ORDER BY study_date ASC, start_time ASC""",
            (session["user_id"], week_start, week_end)
        ).fetchall()
    finally:
        conn.close()

    sessions_by_day = {day.isoformat(): [] for day in week_days}
    for item in sessions:
        sessions_by_day.setdefault(str(item["study_date"]), []).append(item)

    days = [{
        "date": day.isoformat(),
        "label": day.strftime("%A"),
        "short_date": day.strftime("%d %b"),
        "is_today": day == today,
        "sessions": sessions_by_day.get(day.isoformat(), [])
    } for day in week_days]

    return render_template(
        "calendar.html",
        days=days,
        week_start=week_days[0].strftime("%d %b %Y"),
        week_end=week_days[-1].strftime("%d %b %Y"),
        user_name=session["user_name"]
    )


# POMODORO TIMER

@app.route("/pomodoro")
def pomodoro():
    if not login_required():
        return redirect(url_for("login"))

    conn = get_db_connection()
    try:
        stats = conn.execute(
            """SELECT COUNT(*) AS total_count,
                      COALESCE(SUM(duration_minutes), 0) AS total_minutes
               FROM pomodoro_sessions
               WHERE user_id = %s""",
            (session["user_id"],)
        ).fetchone()
    finally:
        conn.close()

    return render_template(
        "pomodoro.html",
        user_name=session["user_name"],
        completed_sessions=stats["total_count"],
        completed_focus_minutes=stats["total_minutes"]
    )


@app.route("/save-pomodoro", methods=["POST"])
def save_pomodoro():
    if not login_required():
        return jsonify({
            "success": False,
            "message": "Please log in again."
        }), 401

    data = request.get_json(silent=True) or {}
    try:
        duration = int(data.get("duration_minutes", 0))
    except (TypeError, ValueError):
        duration = 0

    if duration < 1 or duration > 180:
        return jsonify({
            "success": False,
            "message": "Choose a focus duration between 1 and 180 minutes."
        }), 400

    conn = get_db_connection()

    try:
        conn.execute(
            """INSERT INTO pomodoro_sessions
               (user_id, duration_minutes, completed_at)
               VALUES (%s, %s, %s)""",
            (
                session["user_id"],
                duration,
                datetime.now().isoformat(timespec="seconds")
            )
        )

        conn.commit()

    finally:
        conn.close()

    return jsonify({
        "success": True,
        "message": "Pomodoro session saved successfully."
    })


# ASSIGNMENTS

@app.route("/assignments", methods=["GET", "POST"])
def assignments():
    if not login_required():
        return redirect(url_for("login"))

    user_id = session["user_id"]
    conn = get_db_connection()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        subject = request.form.get("subject", "").strip()
        deadline = request.form.get("deadline", "").strip()
        priority = request.form.get("priority", "Medium")

        try:
            date.fromisoformat(deadline)
        except ValueError:
            conn.close()
            flash("Please choose a valid assignment deadline.")
            return redirect(url_for("assignments"))

        if not title or not subject or len(title) > 160 or len(subject) > 100:
            conn.close()
            flash("Add a title and subject within the allowed length.")
            return redirect(url_for("assignments"))

        if priority not in ["Low", "Medium", "High"]:
            priority = "Medium"

        conn.execute(
            """INSERT INTO assignments
               (user_id, title, subject, deadline, priority, status)
               VALUES (%s, %s, %s, %s, %s, 'Pending')""",
            (user_id, title, subject, deadline, priority)
        )

        conn.commit()
        conn.close()

        flash("Assignment added successfully!")
        return redirect(url_for("assignments"))

    all_assignments = conn.execute(
        """SELECT * FROM assignments
           WHERE user_id = %s
           ORDER BY deadline ASC""",
        (user_id,)
    ).fetchall()

    conn.close()

    return render_template(
        "assignments.html",
        assignments=all_assignments
    )


@app.route("/edit-assignment/<int:assignment_id>", methods=["GET", "POST"])
def edit_assignment(assignment_id):
    if not login_required():
        return redirect(url_for("login"))

    user_id = session["user_id"]
    conn = get_db_connection()

    item = conn.execute(
        """SELECT * FROM assignments
           WHERE id = %s AND user_id = %s""",
        (assignment_id, user_id)
    ).fetchone()

    if item is None:
        conn.close()
        flash("Assignment not found.")
        return redirect(url_for("assignments"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        subject = request.form.get("subject", "").strip()
        deadline = request.form.get("deadline", "").strip()
        priority = request.form.get("priority", "Medium")

        try:
            date.fromisoformat(deadline)
        except ValueError:
            conn.close()
            flash("Please choose a valid assignment deadline.")
            return redirect(url_for("edit_assignment", assignment_id=assignment_id))

        if not title or not subject or len(title) > 160 or len(subject) > 100:
            conn.close()
            flash("Add a title and subject within the allowed length.")
            return redirect(
                url_for("edit_assignment", assignment_id=assignment_id)
            )

        if priority not in ["Low", "Medium", "High"]:
            priority = "Medium"

        conn.execute(
            """UPDATE assignments
               SET title = %s, subject = %s, deadline = %s, priority = %s
               WHERE id = %s AND user_id = %s""",
            (title, subject, deadline, priority, assignment_id, user_id)
        )

        conn.commit()
        conn.close()

        flash("Assignment updated successfully!")
        return redirect(url_for("assignments"))

    conn.close()
    return render_template("edit_assignment.html", item=item)


@app.route("/toggle-assignment/<int:assignment_id>", methods=["POST"])
def toggle_assignment(assignment_id):
    if not login_required():
        return redirect(url_for("login"))

    user_id = session["user_id"]
    conn = get_db_connection()

    item = conn.execute(
        """SELECT status FROM assignments
           WHERE id = %s AND user_id = %s""",
        (assignment_id, user_id)
    ).fetchone()

    if item:
        if item["status"] == "Completed":
            new_status = "Pending"
            completed_at = None
        else:
            new_status = "Completed"
            completed_at = date.today().isoformat()

        conn.execute(
            """UPDATE assignments
               SET status = %s, completed_at = %s
               WHERE id = %s AND user_id = %s""",
            (new_status, completed_at, assignment_id, user_id)
        )

        conn.commit()

    conn.close()
    return redirect(url_for("assignments"))


@app.route("/delete-assignment/<int:assignment_id>", methods=["POST"])
def delete_assignment(assignment_id):
    if not login_required():
        return redirect(url_for("login"))

    conn = get_db_connection()

    conn.execute(
        """DELETE FROM assignments
           WHERE id = %s AND user_id = %s""",
        (assignment_id, session["user_id"])
    )

    conn.commit()
    conn.close()

    flash("Assignment deleted successfully!")
    return redirect(url_for("assignments"))


# STUDY SCHEDULE

@app.route("/schedule", methods=["GET", "POST"])
def schedule():
    if not login_required():
        return redirect(url_for("login"))

    user_id = session["user_id"]
    conn = get_db_connection()

    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        study_date = request.form.get("study_date", "").strip()
        start_time = request.form.get("start_time", "").strip()
        end_time = request.form.get("end_time", "").strip()

        try:
            date.fromisoformat(study_date)
            datetime.strptime(start_time, "%H:%M")
            datetime.strptime(end_time, "%H:%M")
        except ValueError:
            conn.close()
            flash("Choose a valid date and start/end time.")
            return redirect(url_for("schedule"))

        if not subject or len(subject) > 100:
            conn.close()
            flash("Add a subject within 100 characters.")
            return redirect(url_for("schedule"))

        if start_time >= end_time:
            conn.close()
            flash("End time must be later than start time.")
            return redirect(url_for("schedule"))

        conn.execute(
            """INSERT INTO study_schedule
               (user_id, subject, study_date, start_time, end_time)
               VALUES (%s, %s, %s, %s, %s)""",
            (user_id, subject, study_date, start_time, end_time)
        )

        conn.commit()
        conn.close()

        flash("Study session added successfully!")
        return redirect(url_for("schedule"))

    sessions = conn.execute(
        """SELECT * FROM study_schedule
           WHERE user_id = %s
           ORDER BY study_date ASC, start_time ASC""",
        (user_id,)
    ).fetchall()

    conn.close()

    return render_template("schedule.html", sessions=sessions)


@app.route("/toggle-session/<int:session_id>", methods=["POST"])
def toggle_session(session_id):
    if not login_required():
        return redirect(url_for("login"))

    user_id = session["user_id"]
    conn = get_db_connection()

    item = conn.execute(
        """SELECT completed FROM study_schedule
           WHERE id = %s AND user_id = %s""",
        (session_id, user_id)
    ).fetchone()

    if item is None:
        conn.close()
        flash("Study session not found.")
        return redirect(url_for("schedule"))

    if item["completed"] == 1:
        conn.execute(
            """UPDATE study_schedule
               SET completed = 0, completed_at = NULL
               WHERE id = %s AND user_id = %s""",
            (session_id, user_id)
        )

        flash("Study session marked as not completed.")

    else:
        conn.execute(
            """UPDATE study_schedule
               SET completed = 1, completed_at = %s
               WHERE id = %s AND user_id = %s""",
            (
                datetime.now().isoformat(timespec="seconds"),
                session_id,
                user_id
            )
        )

        flash("Great work! Study session completed.")

    conn.commit()
    conn.close()

    return redirect(url_for("schedule"))


@app.route("/edit-session/<int:session_id>", methods=["GET", "POST"])
def edit_session(session_id):
    if not login_required():
        return redirect(url_for("login"))

    user_id = session["user_id"]
    conn = get_db_connection()

    item = conn.execute(
        """SELECT * FROM study_schedule
           WHERE id = %s AND user_id = %s""",
        (session_id, user_id)
    ).fetchone()

    if item is None:
        conn.close()
        flash("Study session not found.")
        return redirect(url_for("schedule"))

    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        study_date = request.form.get("study_date", "").strip()
        start_time = request.form.get("start_time", "").strip()
        end_time = request.form.get("end_time", "").strip()

        try:
            date.fromisoformat(study_date)
            datetime.strptime(start_time, "%H:%M")
            datetime.strptime(end_time, "%H:%M")
        except ValueError:
            conn.close()
            flash("Choose a valid date and start/end time.")
            return redirect(url_for("edit_session", session_id=session_id))

        if not subject or len(subject) > 100:
            conn.close()
            flash("Add a subject within 100 characters.")
            return redirect(
                url_for("edit_session", session_id=session_id)
            )

        if start_time >= end_time:
            conn.close()
            flash("End time must be later than start time.")
            return redirect(
                url_for("edit_session", session_id=session_id)
            )

        conn.execute(
            """UPDATE study_schedule
               SET subject = %s, study_date = %s,
                   start_time = %s, end_time = %s,
                   completed = 0, completed_at = NULL
               WHERE id = %s AND user_id = %s""",
            (
                subject, study_date, start_time,
                end_time, session_id, user_id
            )
        )

        conn.commit()
        conn.close()

        flash("Study session updated successfully!")
        return redirect(url_for("schedule"))

    conn.close()
    return render_template("edit_session.html", item=item)


@app.route("/delete-session/<int:session_id>", methods=["POST"])
def delete_session(session_id):
    if not login_required():
        return redirect(url_for("login"))

    conn = get_db_connection()

    conn.execute(
        """DELETE FROM study_schedule
           WHERE id = %s AND user_id = %s""",
        (session_id, session["user_id"])
    )

    conn.commit()
    conn.close()

    flash("Study session deleted successfully!")
    return redirect(url_for("schedule"))


# STUDY NOTES

@app.route("/notes", methods=["GET", "POST"])
def notes():
    if not login_required():
        return redirect(url_for("login"))

    user_id = session["user_id"]
    conn = get_db_connection()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        subject = request.form.get("subject", "").strip()
        content = request.form.get("content", "").strip()

        if not title or not content:
            conn.close()
            flash("Please add a title and note content.")
            return redirect(url_for("notes"))

        if len(title) > 160 or len(subject) > 100 or len(content) > 20000:
            conn.close()
            flash("Please keep the title, subject, and note within the allowed length.")
            return redirect(url_for("notes"))

        conn.execute(
            """INSERT INTO study_notes (user_id, title, subject, content, updated_at)
               VALUES (%s, %s, %s, %s, %s)""",
            (user_id, title, subject, content,
             datetime.now().isoformat(timespec="seconds"))
        )
        conn.commit()
        conn.close()
        flash("Study note saved.")
        return redirect(url_for("notes"))

    items = conn.execute(
        """SELECT id, title, subject, content, updated_at
           FROM study_notes WHERE user_id = %s
           ORDER BY updated_at DESC, id DESC""",
        (user_id,)
    ).fetchall()
    conn.close()
    return render_template("notes.html", items=items, user_name=session.get("user_name", "Student"))


@app.route("/edit-note/<int:note_id>", methods=["POST"])
def edit_note(note_id):
    if not login_required():
        return redirect(url_for("login"))

    title = request.form.get("title", "").strip()
    subject = request.form.get("subject", "").strip()
    content = request.form.get("content", "").strip()
    if not title or not content or len(title) > 160 or len(subject) > 100 or len(content) > 20000:
        flash("Please check your note fields and try again.")
        return redirect(url_for("notes"))

    conn = get_db_connection()
    conn.execute(
        """UPDATE study_notes SET title=%s, subject=%s, content=%s, updated_at=%s
           WHERE id=%s AND user_id=%s""",
        (title, subject, content, datetime.now().isoformat(timespec="seconds"),
         note_id, session["user_id"])
    )
    conn.commit()
    conn.close()
    flash("Study note updated.")
    return redirect(url_for("notes"))


@app.route("/delete-note/<int:note_id>", methods=["POST"])
def delete_note(note_id):
    if not login_required():
        return redirect(url_for("login"))

    conn = get_db_connection()
    conn.execute(
        "DELETE FROM study_notes WHERE id=%s AND user_id=%s",
        (note_id, session["user_id"])
    )
    conn.commit()
    conn.close()
    flash("Study note deleted.")
    return redirect(url_for("notes"))


# LOGOUT

@app.route("/logout")
def logout():
    session.clear()
    flash("You have logged out successfully.")
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True)
