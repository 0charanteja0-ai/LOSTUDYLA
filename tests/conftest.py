import os
import re
import sys
from pathlib import Path

import pytest

# Tests only ever run against a throwaway local database.
TEST_URL = os.getenv("TEST_DATABASE_URL",
                     "postgresql://postgres@127.0.0.1:5433/lostudyla_test?sslmode=disable")
if "127.0.0.1" not in TEST_URL and "localhost" not in TEST_URL:
    raise RuntimeError("TEST_DATABASE_URL must point to a local database.")

os.environ["DATABASE_URL"] = TEST_URL
os.environ["SECRET_KEY"] = "test-secret"
os.environ.pop("VERCEL", None)
os.environ.pop("RENDER", None)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as application  # noqa: E402
import database  # noqa: E402


@pytest.fixture(autouse=True)
def clean_database():
    database.create_tables()
    conn = database.get_db_connection()
    conn.execute("TRUNCATE users, login_attempts RESTART IDENTITY CASCADE")
    conn.commit()
    conn.close()


def sql(statement, params=()):
    conn = database.get_db_connection()
    try:
        cursor = conn.execute(statement, params)
        rows = cursor.fetchall() if cursor.cursor.description else []
        conn.commit()
        return rows
    finally:
        conn.close()


class Student:
    """A browser-like client that sends the CSRF token the way pages do."""

    def __init__(self, email=None, name="Asha Rao"):
        application.app.config["TESTING"] = True
        self.client = application.app.test_client()
        if email:
            self.signup(name, email)
            self.login(email)

    def token(self, path="/login"):
        page = self.client.get(path, follow_redirects=True).get_data(as_text=True)
        return re.search(r'name="csrf_token" value="([^"]+)"|data-csrf="([^"]+)"', page).group(1)

    def post(self, path, data=None, page="/login", **kwargs):
        data = dict(data or {}, csrf_token=self.token(page))
        return self.client.post(path, data=data, **kwargs)

    def signup(self, name, email, password="study-hard-123"):
        return self.post("/signup", {"name": name, "email": email, "password": password},
                         page="/signup")

    def login(self, email, password="study-hard-123"):
        return self.post("/login", {"email": email, "password": password})

    def get(self, path, **kwargs):
        return self.client.get(path, **kwargs)

    def text(self, path):
        return self.client.get(path).get_data(as_text=True)
