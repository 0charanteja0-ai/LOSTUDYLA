<div align="center">

# LOSTUDYLA

**A focused workspace for planning, studying, and tracking progress.**

Assignments · Study schedules · Weekly planner · Focus timer · Notes

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.1-black?logo=flask)](https://flask.palletsprojects.com/)
[![PostgreSQL](https://img.shields.io/badge/Database-Neon%20PostgreSQL-00E599)](https://neon.tech/)

[Live app](https://lostudyla-zdzq.vercel.app/) · [Source code](https://github.com/0charanteja0-ai/LOSTUDYLA)

</div>

## Overview

LOSTUDYLA is a student productivity web app that brings academic planning and focused work into one account-based workspace.

## Features

- **Dashboard** — assignment progress, study activity, and weekly summaries.
- **Assignments** — create, edit, complete, and remove tasks.
- **Study schedule** — organise sessions by date and time.
- **Weekly planner** — review the current week's study plan.
- **Focus timer** — configurable sessions with pause, resume, reset, and session tracking.
- **Notes** — create, search, edit, and delete personal study notes.
- **Accounts** — registration, login, and user-specific records.

## Technology

| Layer | Stack |
|---|---|
| Backend | Python, Flask |
| Database | Neon PostgreSQL, pg8000 |
| Frontend | HTML, CSS, JavaScript, Jinja |
| Hosting | Vercel |
| Checks | GitHub Actions |

## Run locally

Requires Python 3.12+ and a PostgreSQL database.

```powershell
git clone https://github.com/0charanteja0-ai/LOSTUDYLA.git
cd LOSTUDYLA
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create a `.env` file in the project root:

```env
DATABASE_URL=your_neon_postgresql_connection_string
SECRET_KEY=your_long_random_secret
```

Start the app:

```powershell
python app.py
```

Open http://127.0.0.1:5000.

## Project structure

```text
LOSTUDYLA/
├── .github/workflows/   # Automated checks
├── static/              # CSS and static assets
├── templates/           # Flask/Jinja pages
├── app.py               # Routes and application setup
├── database.py          # Database connection and schema
├── requirements.txt
├── .env.example
└── README.md
```

## Configuration and security

- Keep `.env` out of version control. Use `.env.example` as a template.
- Set `DATABASE_URL` and `SECRET_KEY` in the deployment environment.
- Use a separate database for local development and testing.
- User-owned records are scoped to the authenticated account.

---

<div align="center">
Built as a student productivity project.
</div>
