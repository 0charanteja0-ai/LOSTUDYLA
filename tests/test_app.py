from datetime import timedelta
from pathlib import Path

import pytest
from jinja2 import Environment

import app as application
from conftest import Student, sql

PAGES = ["/dashboard", "/assignments", "/schedule", "/calendar",
         "/pomodoro", "/progress", "/notes"]
ASSIGNMENT = {"title": "Lab record", "subject": "DAA", "deadline": "2030-05-01", "priority": "High"}
SESSION = {"subject": "Java", "study_date": "2030-05-02", "start_time": "10:00", "end_time": "11:30"}
NOTE = {"title": "Heap sort notes", "subject": "DAA", "content": "Halve the range."}


def test_templates_parse():
    env = Environment()
    for path in Path(application.app.root_path, "templates").glob("*.html"):
        env.parse(path.read_text(encoding="utf-8"))


def test_public_pages_and_headers():
    student = Student()
    for path in ["/", "/login", "/signup", "/robots.txt", "/sitemap.xml"]:
        assert student.get(path).status_code == 200, path
    home = student.get("/")
    assert "google-site-verification" in home.get_data(as_text=True)
    assert "script-src 'self'" in home.headers["Content-Security-Policy"]


@pytest.mark.parametrize("path", PAGES)
def test_protected_pages_need_login(path):
    response = Student().get(path)
    assert response.status_code == 302 and response.location.endswith("/login")


def test_every_page_renders_empty_and_filled():
    student = Student("a@example.com")
    for path in PAGES:
        assert student.get(path).status_code == 200, path
    student.post("/assignments", ASSIGNMENT)
    student.post("/schedule", SESSION)
    student.post("/notes", NOTE)
    for path in PAGES + ["/edit-assignment/1", "/edit-session/1", "/calendar?week=2030-05-01",
                         "/calendar?week=garbage", "/calendar?week=0001-01-01", "/logout"]:
        assert student.get(path).status_code == 200, path


def test_signup_validation_duplicates_and_hashing():
    student = Student()
    assert student.signup("A", "bad-email").status_code == 400
    assert student.signup("A", "a@example.com", "short").status_code == 400
    student.signup("A", "a@example.com")
    again = student.signup("B", "A@Example.com")
    assert again.location.endswith("/login")
    users = sql("SELECT password FROM users")
    assert len(users) == 1 and "study-hard" not in users[0]["password"]


def test_login_logout_and_rate_limit():
    student = Student("a@example.com")
    assert student.get("/dashboard").status_code == 200
    student.get("/logout")  # a plain link must not end the session
    assert student.get("/dashboard").status_code == 200
    student.post("/logout", page="/dashboard")
    assert student.get("/dashboard").status_code == 302
    for _ in range(application.LOGIN_LIMIT):
        assert student.login("a@example.com", "wrong-password").status_code == 401
    assert student.login("a@example.com").status_code == 429


def test_csrf_is_required():
    student = Student("a@example.com")
    for path in ["/assignments", "/schedule", "/notes", "/logout", "/delete-note/1"]:
        assert student.client.post(path, data=NOTE).status_code == 400, path
    assert student.client.post("/save-pomodoro", json={"duration_minutes": 25}).status_code == 400
    assert not sql("SELECT 1 AS x FROM study_notes")


def test_assignment_crud_and_validation():
    student = Student("a@example.com")
    for bad in [{"deadline": "soon"}, {"title": ""}, {"title": "x" * 161}]:
        student.post("/assignments", {**ASSIGNMENT, **bad})
    assert not sql("SELECT 1 AS x FROM assignments")
    student.post("/assignments", ASSIGNMENT)
    student.post("/edit-assignment/1", {**ASSIGNMENT, "title": "Updated"})
    student.post("/toggle-assignment/1")
    row = sql("SELECT * FROM assignments")[0]
    assert (row["title"], row["status"]) == ("Updated", "Completed") and row["completed_at"]
    assert "100%" in student.text("/dashboard")
    student.post("/toggle-assignment/1")
    row = sql("SELECT * FROM assignments")[0]
    assert row["status"] == "Pending" and row["completed_at"] is None
    student.post("/delete-assignment/1")
    assert not sql("SELECT 1 AS x FROM assignments")


def test_schedule_crud_and_completion_is_kept_on_rename():
    student = Student("a@example.com")
    student.post("/schedule", {**SESSION, "end_time": "09:00"})
    assert not sql("SELECT 1 AS x FROM study_schedule")
    student.post("/schedule", SESSION)
    student.post("/toggle-session/1")
    student.post("/edit-session/1", {**SESSION, "subject": "Java OOP"})
    assert sql("SELECT completed FROM study_schedule")[0]["completed"] == 1
    student.post("/edit-session/1", {**SESSION, "end_time": "12:00"})
    assert sql("SELECT completed FROM study_schedule")[0]["completed"] == 0
    student.post("/delete-session/1")
    assert not sql("SELECT 1 AS x FROM study_schedule")


def test_notes_crud_and_escaping():
    student = Student("a@example.com")
    student.post("/notes", {**NOTE, "title": "<script>alert(1)</script>"})
    assert "<script>alert(1)" not in student.text("/notes")
    student.post("/edit-note/1", {**NOTE, "content": "New body"})
    assert sql("SELECT content FROM study_notes")[0]["content"] == "New body"
    student.post("/delete-note/1")
    assert not sql("SELECT 1 AS x FROM study_notes")


def test_focus_sessions_save_once_and_validate():
    student = Student("a@example.com")
    token = student.token("/pomodoro")

    def save(**body):
        return student.client.post("/save-pomodoro", json=body, headers={"X-CSRF-Token": token})

    for bad in [0, 181, "25", None, 2.5, True]:
        assert save(duration_minutes=bad).status_code == 400, bad
    first = save(duration_minutes=25, subject="DAA", client_token="abc")
    again = save(duration_minutes=25, subject="DAA", client_token="abc")
    assert first.json["success"] and not first.json["duplicate"]
    assert again.json["duplicate"] and again.json["stats"]["total_minutes"] == 25
    assert "DAA" in student.text("/progress")


def test_accounts_are_isolated():
    owner = Student("a@example.com")
    owner.post("/assignments", ASSIGNMENT)
    owner.post("/schedule", SESSION)
    owner.post("/notes", NOTE)
    other = Student("b@example.com", "Bala")
    for path in PAGES + ["/calendar?week=2030-05-01"]:
        page = other.text(path)
        assert "Lab record" not in page and "Heap sort notes" not in page, path
    for path in ["/edit-assignment/1", "/edit-session/1"]:
        assert other.get(path).status_code == 302
    other.post("/edit-assignment/1", {**ASSIGNMENT, "title": "stolen"})
    other.post("/edit-note/1", {**NOTE, "title": "stolen"})
    for path in ["/toggle-assignment/1", "/delete-assignment/1", "/toggle-session/1",
                 "/delete-session/1", "/delete-note/1"]:
        other.post(path)
    assert sql("SELECT title, status FROM assignments") == [{"title": "Lab record", "status": "Pending"}]
    assert sql("SELECT completed FROM study_schedule") == [{"completed": 0}]
    assert sql("SELECT title FROM study_notes") == [{"title": "Heap sort notes"}]


def test_daily_goal_and_safe_redirect():
    student = Student("a@example.com")
    response = student.post("/daily-goal", {"minutes": "200", "next": "//evil.example"})
    assert response.location.endswith("/dashboard") and "evil" not in response.location
    student.post("/daily-goal", {"minutes": "5"})
    assert sql("SELECT daily_goal_minutes FROM users")[0]["daily_goal_minutes"] == 200


def test_today_follows_the_students_timezone():
    with application.app.test_request_context(headers={"Cookie": "tz=Pacific/Kiritimati"}):
        ahead = application.now_local()
    with application.app.test_request_context(headers={"Cookie": "tz=Pacific/Pago_Pago"}):
        behind = application.now_local()
    assert ahead - behind > timedelta(hours=23)
    with application.app.test_request_context(headers={"Cookie": "tz=../../etc"}):
        assert application.user_zone().key == "Asia/Kolkata"


def test_deleted_account_session_is_rejected():
    student = Student("a@example.com")
    sql("DELETE FROM users")
    assert student.get("/dashboard").location.endswith("/login")


def test_streak():
    today = application.date(2030, 1, 10)
    days = {"2030-01-09", "2030-01-08", "2030-01-06"}
    assert application.study_streak(days, today) == 2
    assert application.study_streak(set(), today) == 0


def test_error_pages():
    student = Student()
    assert student.get("/nope").status_code == 404
    assert "Page not found" in student.text("/nope")
