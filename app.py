import hashlib
import hmac
import logging
import os
import secrets
from datetime import date, datetime, timedelta, timezone
from functools import wraps
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pg8000.dbapi
from dotenv import load_dotenv
from flask import (
    Flask, abort, flash, g, jsonify, redirect, render_template,
    request, session, url_for
)
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

from database import create_tables, get_db_connection


load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")

if not app.secret_key:
    raise RuntimeError("SECRET_KEY is missing. Check your .env file.")

ON_HOSTING = bool(os.getenv("VERCEL") or os.getenv("RENDER"))

if ON_HOSTING:
    # One trusted proxy in front of the app: needed for correct https
    # detection and client addresses.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=ON_HOSTING,
    PERMANENT_SESSION_LIFETIME=timedelta(days=7),
    MAX_CONTENT_LENGTH=2 * 1024 * 1024,
)

SITE_URL = "https://lostudyla-zdzq.vercel.app"
DEFAULT_TIMEZONE = "Asia/Kolkata"
PRIORITIES = ("Low", "Medium", "High")
LOGIN_LIMIT = 8
LOGIN_WINDOW_MINUTES = 15

CONTENT_SECURITY_POLICY = "; ".join((
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    "font-src 'self'",
    "img-src 'self' data:",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'self'",
))


# DATABASE (one connection per request, always closed)

_schema_ready = False


def db():
    global _schema_ready
    if not _schema_ready:
        create_tables()
        _schema_ready = True
    if "db" not in g:
        g.db = get_db_connection()
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    conn = g.pop("db", None)
    if conn is not None:
        try:
            conn.close()  # uncommitted work is discarded by PostgreSQL
        except Exception:
            app.logger.warning("Could not close the database connection.")


def query(sql, params=()):
    return db().execute(sql, params).fetchall()


def query_one(sql, params=()):
    return db().execute(sql, params).fetchone()


def write(sql, params=()):
    """Run one statement, commit, and return the number of affected rows."""
    try:
        count = db().execute(sql, params).rowcount
        db().commit()
    except Exception:
        db().rollback()
        raise
    return count


# TIME (the server runs in UTC; "today" must be the student's today)

def user_zone():
    name = request.cookies.get("tz", "")
    for candidate in (name, DEFAULT_TIMEZONE):
        if candidate and len(candidate) <= 64:
            try:
                return ZoneInfo(candidate)
            except (ZoneInfoNotFoundError, ValueError, OSError):
                continue
    return timezone.utc


def now_local():
    return datetime.now(user_zone()).replace(tzinfo=None)


def today_local():
    return now_local().date()


def parse_date(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def session_minutes(start_time, end_time):
    try:
        start = datetime.strptime(str(start_time)[:5], "%H:%M")
        end = datetime.strptime(str(end_time)[:5], "%H:%M")
    except ValueError:
        return 0
    return max(0, int((end - start).total_seconds() // 60))


@app.template_filter("duration")
def duration_filter(minutes):
    hours, rest = divmod(int(minutes or 0), 60)
    if hours and rest:
        return f"{hours}h {rest}m"
    return f"{hours}h" if hours else f"{rest}m"


@app.template_filter("nice_date")
def nice_date_filter(value):
    day = parse_date(value)
    return f"{day.day} {day:%b %Y}" if day else str(value or "")


# SECURITY

def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def protect_from_csrf():
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return
    expected = session.get("csrf_token", "")
    sent = (request.form.get("csrf_token")
            or request.headers.get("X-CSRF-Token") or "")
    if not expected or not hmac.compare_digest(expected.encode(), sent.encode()):
        abort(400, description="csrf")


@app.after_request
def add_security_headers(response):
    headers = response.headers
    headers.setdefault("X-Content-Type-Options", "nosniff")
    headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    headers.setdefault("Permissions-Policy",
                       "camera=(), microphone=(), geolocation=()")
    headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
    if request.is_secure:
        headers.setdefault("Strict-Transport-Security",
                           "max-age=31536000; includeSubDomains")
    if "user_id" in session and request.endpoint != "static":
        headers["Cache-Control"] = "no-store"
    return response


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = None
        if "user_id" in session:
            user = query_one(
                "SELECT id, name, daily_goal_minutes FROM users WHERE id = %s",
                (session["user_id"],),
            )
        if user is None:
            session.clear()
            if request.is_json:
                return jsonify(success=False,
                               message="Please log in again."), 401
            return redirect(url_for("login"))
        g.user = user
        return view(*args, **kwargs)
    return wrapped


def attempt_key(email):
    raw = f"{request.remote_addr}|{email}".encode()
    return hashlib.sha256(raw).hexdigest()


def too_many_attempts(key):
    row = query_one(
        """SELECT COUNT(*) AS n FROM login_attempts
           WHERE attempt_key = %s
           AND attempted_at > now() - make_interval(mins => %s)""",
        (key, LOGIN_WINDOW_MINUTES),
    )
    return row["n"] >= LOGIN_LIMIT


@app.context_processor
def shared_context():
    user = g.get("user")
    if not user:
        return {}
    today = today_local()
    words = user["name"].split()
    return {
        "user_name": user["name"],
        "first_name": words[0] if words else "there",
        "initials": "".join(w[0] for w in words[:2]).upper() or "S",
        "daily_goal": user["daily_goal_minutes"],
        "today": today,
        "today_label": f"{today:%A}, {today.day} {today:%B %Y}",
    }


def safe_next(default):
    """Return to the page a form was sent from, only if it is one of ours."""
    target = request.form.get("next", "")
    if target.startswith("/") and not target.startswith(("//", "/\\")):
        return redirect(target)
    return redirect(url_for(default))


# STUDY DATA HELPERS

def focus_by_day(user_id):
    """Minutes per day from timer sessions and completed planned sessions."""
    timer, planned = {}, {}
    rows = query(
        """SELECT SUBSTRING(completed_at FROM 1 FOR 10) AS day,
                  SUM(duration_minutes) AS minutes, COUNT(*) AS n
           FROM pomodoro_sessions WHERE user_id = %s GROUP BY 1""",
        (user_id,),
    )
    for row in rows:
        timer[row["day"]] = (int(row["minutes"]), int(row["n"]))
    for row in query(
        """SELECT study_date, start_time, end_time FROM study_schedule
           WHERE user_id = %s AND completed = 1""",
        (user_id,),
    ):
        planned[row["study_date"]] = (
            planned.get(row["study_date"], 0)
            + session_minutes(row["start_time"], row["end_time"])
        )
    return timer, planned


def study_streak(active_days, today):
    """Consecutive days with study activity, ending today or yesterday."""
    cursor = today if today.isoformat() in active_days else today - timedelta(days=1)
    streak = 0
    while cursor.isoformat() in active_days:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def bars(days, values, today):
    highest = max(values, default=0)
    return [{
        "day": f"{d:%a}",
        "date": nice_date_filter(d),
        "value": value,
        "height": round(value / highest * 100) if highest else 0,
        "is_today": d == today,
    } for d, value in zip(days, values)]


def with_due_info(items, today):
    for item in items:
        deadline = parse_date(item["deadline"])
        item["done"] = item["status"] == "Completed"
        days = (deadline - today).days if deadline else None
        item["days_left"] = days
        item["overdue"] = not item["done"] and days is not None and days < 0
        if item["done"]:
            item["due_text"] = "Completed"
        elif days is None:
            item["due_text"] = "No date"
        elif days < 0:
            item["due_text"] = f"{-days} day{'s' if days < -1 else ''} overdue"
        elif days == 0:
            item["due_text"] = "Due today"
        elif days == 1:
            item["due_text"] = "Due tomorrow"
        else:
            item["due_text"] = f"Due in {days} days"
    return items


# PUBLIC PAGES

@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("home.html", site_url=SITE_URL)


@app.route("/robots.txt")
def robots():
    content = f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n"
    return content, 200, {"Content-Type": "text/plain; charset=utf-8"}


@app.route("/sitemap.xml")
def sitemap():
    content = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"    <url><loc>{SITE_URL}/</loc></url>\n"
        "</urlset>\n"
    )
    return content, 200, {"Content-Type": "application/xml; charset=utf-8"}


# ACCOUNTS

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "GET":
        if "user_id" in session:
            return redirect(url_for("dashboard"))
        return render_template("signup.html", form={})

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    def retry(message):
        flash(message, "error")
        return render_template("signup.html", form={"name": name, "email": email}), 400

    if not name or not email or not password:
        return retry("Please fill in all fields.")
    if len(name) > 100 or len(email) > 254:
        return retry("Use a shorter name or email address.")
    if not 8 <= len(password) <= 128:
        return retry("Use a password between 8 and 128 characters.")
    local, _, domain = email.partition("@")
    if not local or "." not in domain or " " in email:
        return retry("Please enter a valid email address.")

    taken = "This email is already registered. Please log in."
    if query_one("SELECT id FROM users WHERE email = %s", (email,)):
        flash(taken, "error")
        return redirect(url_for("login"))

    try:
        write("INSERT INTO users (name, email, password) VALUES (%s, %s, %s)",
              (name, email, generate_password_hash(password)))
    except pg8000.dbapi.DatabaseError as error:
        if "23505" in str(error):  # two sign-ups raced for the same email
            flash(taken, "error")
            return redirect(url_for("login"))
        raise

    flash("Account created. Log in to start studying.", "success")
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        if "user_id" in session:
            return redirect(url_for("dashboard"))
        return render_template("login.html", email="")

    email = request.form.get("email", "").strip().lower()[:254]
    password = request.form.get("password", "")[:128]

    if not email or not password:
        flash("Enter your email and password.", "error")
        return render_template("login.html", email=email), 400

    key = attempt_key(email)
    if too_many_attempts(key):
        flash(f"Too many attempts. Wait {LOGIN_WINDOW_MINUTES} minutes and try again.", "error")
        return render_template("login.html", email=email), 429

    user = query_one("SELECT id, name, password FROM users WHERE email = %s", (email,))

    if user and check_password_hash(user["password"], password):
        write("DELETE FROM login_attempts WHERE attempt_key = %s "
              "OR attempted_at < now() - interval '1 day'", (key,))
        session.clear()
        session.permanent = True
        session["user_id"] = user["id"]
        return redirect(url_for("dashboard"))

    write("INSERT INTO login_attempts (attempt_key) VALUES (%s)", (key,))
    flash("Invalid email or password.", "error")
    return render_template("login.html", email=email), 401


@app.route("/logout", methods=["GET", "POST"])
def logout():
    # Only a POST (protected by the CSRF token) ends the session, so another
    # site cannot log a student out with a link.
    if request.method == "GET":
        if "user_id" not in session:
            return redirect(url_for("login"))
        return render_template("logout.html")
    session.clear()
    flash("You have logged out.", "success")
    return redirect(url_for("login"))


# DASHBOARD AND PROGRESS

@app.route("/dashboard")
@login_required
def dashboard():
    user_id = g.user["id"]
    today = today_local()
    monday = today - timedelta(days=today.weekday())
    week = [monday + timedelta(days=n) for n in range(7)]

    assignments = with_due_info(query(
        """SELECT * FROM assignments WHERE user_id = %s
           ORDER BY deadline ASC, id ASC""", (user_id,)), today)
    total = len(assignments)
    completed = sum(a["done"] for a in assignments)
    pending = [a for a in assignments if not a["done"]]

    today_sessions = query(
        """SELECT * FROM study_schedule WHERE user_id = %s AND study_date = %s
           ORDER BY start_time ASC""", (user_id, today.isoformat()))

    timer, planned = focus_by_day(user_id)
    key = today.isoformat()
    today_focus, today_focus_count = timer.get(key, (0, 0))
    goal = g.user["daily_goal_minutes"]

    completed_per_day = [
        sum(1 for a in assignments
            if a["done"] and str(a["completed_at"] or "")[:10] == d.isoformat())
        for d in week
    ]
    minutes_per_day = [
        timer.get(d.isoformat(), (0, 0))[0] + planned.get(d.isoformat(), 0)
        for d in week
    ]

    hour = now_local().hour
    greeting = ("Good morning" if 5 <= hour < 12 else
                "Good afternoon" if 12 <= hour < 17 else "Good evening")

    orbit = [{
        "title": a["title"], "subject": a["subject"],
        "days": a["days_left"] if a["days_left"] is not None else 30,
        "priority": a["priority"], "due": a["due_text"],
        "url": url_for("edit_assignment", assignment_id=a["id"]),
    } for a in pending[:12]]

    return render_template(
        "dashboard.html",
        greeting=greeting,
        total=total,
        completed=completed,
        pending=len(pending),
        overdue=sum(a["overdue"] for a in pending),
        due_today=sum(a["days_left"] == 0 for a in pending),
        productivity=round(completed / total * 100) if total else 0,
        upcoming=pending[:5],
        orbit=orbit,
        today_sessions=today_sessions,
        today_focus=today_focus,
        today_focus_count=today_focus_count,
        today_study=planned.get(key, 0),
        today_total=today_focus + planned.get(key, 0),
        goal_percent=min(100, round((today_focus + planned.get(key, 0)) / goal * 100)) if goal else 0,
        total_study=sum(planned.values()),
        total_focus=sum(m for m, _ in timer.values()),
        total_focus_count=sum(n for _, n in timer.values()),
        streak=study_streak(
            {d for d, m in planned.items() if m} | set(timer), today),
        weekly_done=bars(week, completed_per_day, today),
        weekly_minutes=bars(week, minutes_per_day, today),
        week_minutes=sum(minutes_per_day),
    )


@app.route("/progress")
@login_required
def progress():
    user_id = g.user["id"]
    today = today_local()
    days = [today - timedelta(days=n) for n in range(13, -1, -1)]
    timer, planned = focus_by_day(user_id)
    minutes = [timer.get(d.isoformat(), (0, 0))[0] + planned.get(d.isoformat(), 0)
               for d in days]

    subjects = {}
    for row in query(
        """SELECT subject, SUM(duration_minutes) AS minutes
           FROM pomodoro_sessions WHERE user_id = %s GROUP BY subject""",
        (user_id,),
    ):
        name = row["subject"] or "General focus"
        subjects[name] = subjects.get(name, 0) + int(row["minutes"])
    for row in query(
        """SELECT subject, start_time, end_time FROM study_schedule
           WHERE user_id = %s AND completed = 1""", (user_id,)):
        subjects[row["subject"]] = (subjects.get(row["subject"], 0)
                                    + session_minutes(row["start_time"], row["end_time"]))
    ranked = sorted(subjects.items(), key=lambda item: -item[1])[:8]
    top = ranked[0][1] if ranked else 0

    active = {d for d, m in planned.items() if m} | set(timer)
    longest = run = 0
    previous = None
    for day in sorted(filter(None, map(parse_date, active))):
        run = run + 1 if previous and (day - previous).days == 1 else 1
        longest, previous = max(longest, run), day

    totals = query_one(
        """SELECT COUNT(*) AS total,
                  COUNT(*) FILTER (WHERE status = 'Completed') AS done
           FROM assignments WHERE user_id = %s""", (user_id,))

    return render_template(
        "progress.html",
        chart=bars(days, minutes, today),
        fortnight_minutes=sum(minutes),
        all_minutes=sum(m for m, _ in timer.values()) + sum(planned.values()),
        streak=study_streak(active, today),
        longest=longest,
        total=totals["total"],
        completed=totals["done"],
        subjects=[{"name": n, "minutes": m,
                   "width": round(m / top * 100) if top else 0} for n, m in ranked],
    )


@app.route("/daily-goal", methods=["POST"])
@login_required
def daily_goal():
    try:
        minutes = int(request.form.get("minutes", ""))
    except ValueError:
        minutes = 0
    if 10 <= minutes <= 960:
        write("UPDATE users SET daily_goal_minutes = %s WHERE id = %s",
              (minutes, g.user["id"]))
        flash("Daily goal updated.", "success")
    else:
        flash("Choose a daily goal between 10 and 960 minutes.", "error")
    return safe_next("dashboard")


# WEEKLY PLANNER

@app.route("/calendar")
@login_required
def calendar():
    today = today_local()
    chosen = parse_date(request.args.get("week")) or today
    if not 2000 <= chosen.year <= 2100:
        chosen = today
    monday = chosen - timedelta(days=chosen.weekday())
    week = [monday + timedelta(days=n) for n in range(7)]
    span = (g.user["id"], week[0].isoformat(), week[-1].isoformat())

    sessions = query(
        """SELECT * FROM study_schedule
           WHERE user_id = %s AND study_date >= %s AND study_date <= %s
           ORDER BY study_date, start_time""", span)
    deadlines = with_due_info(query(
        """SELECT * FROM assignments
           WHERE user_id = %s AND deadline >= %s AND deadline <= %s
           ORDER BY deadline, id""", span), today)

    days = [{
        "date": d.isoformat(),
        "label": f"{d:%a}",
        "number": d.day,
        "is_today": d == today,
        "sessions": [s for s in sessions if s["study_date"] == d.isoformat()],
        "deadlines": [a for a in deadlines if a["deadline"][:10] == d.isoformat()],
    } for d in week]

    return render_template(
        "calendar.html",
        days=days,
        week_label=f"{week[0].day} {week[0]:%b} to {week[-1].day} {week[-1]:%b %Y}",
        previous_week=(monday - timedelta(days=7)).isoformat(),
        next_week=(monday + timedelta(days=7)).isoformat(),
        is_current=monday <= today <= week[-1],
        session_count=len(sessions),
        deadline_count=len(deadlines),
    )


# FOCUS TIMER

def focus_stats(user_id):
    today = today_local().isoformat()
    return query_one(
        """SELECT COUNT(*) AS total_count,
                  COALESCE(SUM(duration_minutes), 0) AS total_minutes,
                  COUNT(*) FILTER (WHERE completed_at LIKE %s) AS today_count,
                  COALESCE(SUM(duration_minutes)
                           FILTER (WHERE completed_at LIKE %s), 0) AS today_minutes
           FROM pomodoro_sessions WHERE user_id = %s""",
        (today + "%", today + "%", user_id),
    )


@app.route("/pomodoro")
@login_required
def pomodoro():
    user_id = g.user["id"]
    subjects = [row["subject"] for row in query(
        """SELECT subject FROM (
               SELECT subject FROM assignments WHERE user_id = %s
               UNION SELECT subject FROM study_schedule WHERE user_id = %s
           ) AS s ORDER BY subject""", (user_id, user_id))]
    recent = query(
        """SELECT duration_minutes, subject, completed_at
           FROM pomodoro_sessions WHERE user_id = %s
           ORDER BY completed_at DESC, id DESC LIMIT 6""", (user_id,))
    return render_template(
        "pomodoro.html",
        stats=focus_stats(user_id),
        subjects=subjects,
        recent=recent,
        user_key=user_id,
    )


@app.route("/save-pomodoro", methods=["POST"])
@login_required
def save_pomodoro():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    duration = data.get("duration_minutes")
    if type(duration) is not int or not 1 <= duration <= 180:
        return jsonify(success=False,
                       message="Choose a focus duration between 1 and 180 minutes."), 400

    subject = str(data.get("subject") or "").strip()[:100]
    token = str(data.get("client_token") or "")[:64] or None

    # The token makes a retried or duplicated request save only once.
    saved = write(
        """INSERT INTO pomodoro_sessions
           (user_id, duration_minutes, completed_at, subject, client_token)
           VALUES (%s, %s, %s, %s, %s)
           ON CONFLICT (user_id, client_token) DO NOTHING""",
        (g.user["id"], duration, now_local().isoformat(timespec="seconds"),
         subject, token),
    )
    stats = focus_stats(g.user["id"])
    return jsonify(
        success=True,
        duplicate=saved == 0,
        message="Focus session saved.",
        stats={key: int(value) for key, value in stats.items()},
    )


# ASSIGNMENTS

def read_assignment():
    title = request.form.get("title", "").strip()
    subject = request.form.get("subject", "").strip()
    deadline = request.form.get("deadline", "").strip()
    priority = request.form.get("priority", "Medium")
    if not parse_date(deadline) or len(deadline) != 10:
        return None, "Choose a valid deadline."
    if not title or not subject or len(title) > 160 or len(subject) > 100:
        return None, "Add a title (up to 160 characters) and a subject (up to 100)."
    if priority not in PRIORITIES:
        priority = "Medium"
    return (title, subject, deadline, priority), None


@app.route("/assignments", methods=["GET", "POST"])
@login_required
def assignments():
    user_id = g.user["id"]
    if request.method == "POST":
        values, error = read_assignment()
        if error:
            flash(error, "error")
        else:
            write(
                """INSERT INTO assignments
                   (user_id, title, subject, deadline, priority, status)
                   VALUES (%s, %s, %s, %s, %s, 'Pending')""",
                (user_id, *values))
            flash("Assignment added.", "success")
        return safe_next("assignments")

    items = with_due_info(query(
        """SELECT * FROM assignments WHERE user_id = %s
           ORDER BY (status = 'Completed'), deadline, id""",
        (user_id,)), today_local())
    return render_template(
        "assignments.html",
        assignments=items,
        counts={
            "all": len(items),
            "pending": sum(not a["done"] for a in items),
            "done": sum(a["done"] for a in items),
            "overdue": sum(a["overdue"] for a in items),
        },
    )


@app.route("/edit-assignment/<int:assignment_id>", methods=["GET", "POST"])
@login_required
def edit_assignment(assignment_id):
    user_id = g.user["id"]
    item = query_one("SELECT * FROM assignments WHERE id = %s AND user_id = %s",
                     (assignment_id, user_id))
    if item is None:
        flash("Assignment not found.", "error")
        return redirect(url_for("assignments"))

    if request.method == "POST":
        values, error = read_assignment()
        if error:
            flash(error, "error")
            return redirect(url_for("edit_assignment", assignment_id=assignment_id))
        write(
            """UPDATE assignments
               SET title = %s, subject = %s, deadline = %s, priority = %s
               WHERE id = %s AND user_id = %s""",
            (*values, assignment_id, user_id))
        flash("Assignment updated.", "success")
        return redirect(url_for("assignments"))

    return render_template("edit_assignment.html", item=item)


@app.route("/toggle-assignment/<int:assignment_id>", methods=["POST"])
@login_required
def toggle_assignment(assignment_id):
    changed = write(
        """UPDATE assignments SET
               status = CASE WHEN status = 'Completed' THEN 'Pending' ELSE 'Completed' END,
               completed_at = CASE WHEN status = 'Completed' THEN NULL ELSE %s END
           WHERE id = %s AND user_id = %s""",
        (today_local().isoformat(), assignment_id, g.user["id"]))
    if not changed:
        flash("Assignment not found.", "error")
    return safe_next("assignments")


@app.route("/delete-assignment/<int:assignment_id>", methods=["POST"])
@login_required
def delete_assignment(assignment_id):
    if write("DELETE FROM assignments WHERE id = %s AND user_id = %s",
             (assignment_id, g.user["id"])):
        flash("Assignment deleted.", "success")
    else:
        flash("Assignment not found.", "error")
    return safe_next("assignments")


# STUDY SCHEDULE

def read_study_session():
    subject = request.form.get("subject", "").strip()
    study_date = request.form.get("study_date", "").strip()
    start_time = request.form.get("start_time", "").strip()
    end_time = request.form.get("end_time", "").strip()
    try:
        start = datetime.strptime(start_time, "%H:%M")
        end = datetime.strptime(end_time, "%H:%M")
        if not parse_date(study_date) or len(study_date) != 10:
            raise ValueError
    except ValueError:
        return None, "Choose a valid date, start time and end time."
    if not subject or len(subject) > 100:
        return None, "Add a subject within 100 characters."
    if start >= end:
        return None, "End time must be later than start time."
    return (subject, study_date, f"{start:%H:%M}", f"{end:%H:%M}"), None


@app.route("/schedule", methods=["GET", "POST"])
@login_required
def schedule():
    user_id = g.user["id"]
    if request.method == "POST":
        values, error = read_study_session()
        if error:
            flash(error, "error")
        else:
            write(
                """INSERT INTO study_schedule
                   (user_id, subject, study_date, start_time, end_time)
                   VALUES (%s, %s, %s, %s, %s)""",
                (user_id, *values))
            flash("Study session added.", "success")
        return safe_next("schedule")

    today = today_local().isoformat()
    items = query(
        """SELECT * FROM study_schedule WHERE user_id = %s
           ORDER BY study_date, start_time""", (user_id,))
    for item in items:
        item["minutes"] = session_minutes(item["start_time"], item["end_time"])
    groups = [
        ("Today", [i for i in items if i["study_date"] == today]),
        ("Coming up", [i for i in items if i["study_date"] > today]),
        ("Earlier", [i for i in reversed(items) if i["study_date"] < today]),
    ]
    preset = parse_date(request.args.get("date"))
    return render_template(
        "schedule.html",
        sessions=items,
        groups=groups,
        preset_date=preset.isoformat() if preset else today,
    )


@app.route("/toggle-session/<int:session_id>", methods=["POST"])
@login_required
def toggle_session(session_id):
    item = query_one(
        "SELECT completed FROM study_schedule WHERE id = %s AND user_id = %s",
        (session_id, g.user["id"]))
    if item is None:
        flash("Study session not found.", "error")
        return redirect(url_for("schedule"))

    done = item["completed"] != 1
    write(
        """UPDATE study_schedule SET completed = %s, completed_at = %s
           WHERE id = %s AND user_id = %s""",
        (1 if done else 0,
         now_local().isoformat(timespec="seconds") if done else None,
         session_id, g.user["id"]))
    flash("Study session completed." if done
          else "Study session marked as not completed.", "success")
    return safe_next("schedule")


@app.route("/edit-session/<int:session_id>", methods=["GET", "POST"])
@login_required
def edit_session(session_id):
    user_id = g.user["id"]
    item = query_one("SELECT * FROM study_schedule WHERE id = %s AND user_id = %s",
                     (session_id, user_id))
    if item is None:
        flash("Study session not found.", "error")
        return redirect(url_for("schedule"))

    if request.method == "POST":
        values, error = read_study_session()
        if error:
            flash(error, "error")
            return redirect(url_for("edit_session", session_id=session_id))
        # Completion is kept unless the date or time actually changed.
        moved = values[1:] != (item["study_date"], item["start_time"], item["end_time"])
        completed = 0 if moved else item["completed"]
        completed_at = None if moved else item["completed_at"]
        write(
            """UPDATE study_schedule
               SET subject = %s, study_date = %s, start_time = %s,
                   end_time = %s, completed = %s, completed_at = %s
               WHERE id = %s AND user_id = %s""",
            (*values, completed, completed_at, session_id, user_id))
        flash("Study session updated.", "success")
        return redirect(url_for("schedule"))

    return render_template("edit_session.html", item=item)


@app.route("/delete-session/<int:session_id>", methods=["POST"])
@login_required
def delete_session(session_id):
    if write("DELETE FROM study_schedule WHERE id = %s AND user_id = %s",
             (session_id, g.user["id"])):
        flash("Study session deleted.", "success")
    else:
        flash("Study session not found.", "error")
    return safe_next("schedule")


# STUDY NOTES

def read_note():
    title = request.form.get("title", "").strip()
    subject = request.form.get("subject", "").strip()
    content = request.form.get("content", "").replace("\r\n", "\n").strip()
    if not title or not content:
        return None, "Add a title and some note content."
    if len(title) > 160 or len(subject) > 100 or len(content) > 20000:
        return None, "Keep the title, subject and note within their length limits."
    return (title, subject, content), None


@app.route("/notes", methods=["GET", "POST"])
@login_required
def notes():
    user_id = g.user["id"]
    if request.method == "POST":
        values, error = read_note()
        if error:
            flash(error, "error")
        else:
            write(
                """INSERT INTO study_notes
                   (user_id, title, subject, content, updated_at)
                   VALUES (%s, %s, %s, %s, %s)""",
                (user_id, *values, now_local().isoformat(timespec="seconds")))
            flash("Note saved.", "success")
        return redirect(url_for("notes"))

    items = query(
        """SELECT id, title, subject, content, updated_at
           FROM study_notes WHERE user_id = %s
           ORDER BY updated_at DESC, id DESC""", (user_id,))
    return render_template("notes.html", items=items)


@app.route("/edit-note/<int:note_id>", methods=["POST"])
@login_required
def edit_note(note_id):
    values, error = read_note()
    if error:
        flash(error, "error")
    elif write(
        """UPDATE study_notes
           SET title = %s, subject = %s, content = %s, updated_at = %s
           WHERE id = %s AND user_id = %s""",
        (*values, now_local().isoformat(timespec="seconds"), note_id, g.user["id"])):
        flash("Note updated.", "success")
    else:
        flash("Note not found.", "error")
    return redirect(url_for("notes"))


@app.route("/delete-note/<int:note_id>", methods=["POST"])
@login_required
def delete_note(note_id):
    if write("DELETE FROM study_notes WHERE id = %s AND user_id = %s",
             (note_id, g.user["id"])):
        flash("Note deleted.", "success")
    else:
        flash("Note not found.", "error")
    return redirect(url_for("notes"))


# ERRORS

def error_page(code, title, message):
    g.pop("user", None)  # error pages never depend on the database
    return render_template("error.html", code=code, title=title,
                           message=message), code


@app.errorhandler(400)
def bad_request(error):
    if getattr(error, "description", "") == "csrf":
        if request.is_json:
            return jsonify(success=False,
                           message="This page expired. Reload it and try again."), 400
        return error_page(400, "This page expired",
                          "Go back, reload the page and send the form again.")
    return error_page(400, "That request did not work",
                      "Check what you entered and try again.")


@app.errorhandler(404)
def not_found(_error):
    return error_page(404, "Page not found",
                      "The link may be old, or the page has moved.")


@app.errorhandler(405)
def wrong_method(_error):
    return error_page(405, "That action is not available",
                      "Use the buttons inside the app instead.")


@app.errorhandler(413)
def too_large(_error):
    return error_page(413, "That was too large",
                      "Shorten the text and try again.")


@app.errorhandler(500)
def server_error(error):
    logging.getLogger(__name__).error("Unhandled error: %r",
                                      getattr(error, "original_exception", error))
    if request.is_json:
        return jsonify(success=False, message="The server could not save this."), 500
    return error_page(500, "Something went wrong on our side",
                      "Your saved data is safe. Try again in a minute.")


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG") == "1")
