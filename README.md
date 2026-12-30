<div align="center">

# LOSTUDYLA

**Your personal study workspace. Plan smarter. Focus deeper. Make progress visible.**

A focused student productivity app for assignments, study schedules, weekly planning, notes, and timed focus sessions.

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-Web%20App-000000?logo=flask)](https://flask.palletsprojects.com/)
[![PostgreSQL](https://img.shields.io/badge/Database-Neon%20PostgreSQL-00E599)](https://neon.tech/)
[![License](https://img.shields.io/badge/License-See%20Repository-lightgrey)](#)

</div>

---

## What is LOSTUDYLA?

LOSTUDYLA brings the everyday parts of student life into one private workspace. Each account has its own academic records, so assignments, study sessions, and notes stay associated with the signed-in student.

## Features

| Workspace | What you can do |
|---|---|
| Dashboard | Review assignment progress, study activity, weekly summaries, and today's sessions. |
| Assignments | Add, edit, complete, and delete tasks with subjects, deadlines, and priorities. |
| Study schedule | Plan sessions by date and time, then mark them complete. |
| Weekly planner | See the current Monday–Sunday schedule in one view. |
| Focus timer | Set a focus duration from 1–180 minutes, pause/resume/reset, and save completed sessions. |
| Study notes | Create, search, edit, and delete personal notes. |
| Accounts | Register, sign in, and keep each student's records isolated. |

## Built with

- **Backend:** Python, Flask
- **Database:** Neon PostgreSQL
- **Database driver:** pg8000
- **Frontend:** HTML, CSS, JavaScript
- **Deployment target:** Vercel
- **Quality checks:** GitHub Actions, Python compile checks, Jinja template parsing

## Repository layout

The root is intentionally kept small. Application pages and assets live in their own folders.

```text
LOSTUDYLA/
├── .github/
│   └── workflows/       # Automated checks
├── static/              # Shared styles, favicon, social preview image
├── templates/           # Flask/Jinja pages and shared navigation
├── app.py               # Flask routes and application entry point
├── database.py          # PostgreSQL connection and schema helpers
├── requirements.txt     # Python dependencies
├── .env.example         # Environment-variable template
├── .python-version      # Python runtime
├── .gitignore
└── README.md
```

## Run locally (Windows / PowerShell)

### 1. Get the code

```powershell
git clone https://github.com/0charanteja0-ai/LOSTUDYLA.git
cd LOSTUDYLA
```

To work on the current redesign branch:

```powershell
git switch lostudyla-2.0-redesign
git pull origin lostudyla-2.0-redesign
```

### 2. Create and activate a virtual environment

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install packages

```powershell
python -m pip install -r requirements.txt
```

### 4. Set environment variables

Copy `.env.example` to a new file named `.env` and enter your own values:

```env
DATABASE_URL=your_neon_postgresql_connection_string
SECRET_KEY=use_a_long_random_secret_value
```

Keep `.env` private. It is ignored by Git and must never be committed. Use a development database when testing changes.

### 5. Start Flask

```powershell
python app.py
```

Open http://127.0.0.1:5000 in your browser.

## Main pages

| Page | URL |
|---|---|
| Home | `/` |
| Sign up | `/signup` |
| Login | `/login` |
| Dashboard | `/dashboard` |
| Assignments | `/assignments` |
| Study schedule | `/schedule` |
| Weekly planner | `/calendar` |
| Focus timer | `/pomodoro` |
| Study notes | `/notes` |

## Data and security notes

- Passwords are stored as password hashes, not plain text.
- User-owned records are queried with the authenticated user's ID.
- Database credentials and the Flask secret key belong in environment variables.
- Do not commit production credentials, database exports, or personal data.
- Schema setup uses additive table creation; use a separate development database for experiments.

## Checks

GitHub Actions runs the repository's automated checks for configured pushes and pull requests. These checks cover Python compilation and Jinja template syntax. They are not a substitute for manually testing sign-up, login, database operations, and every page against a development database.

## Development status

The redesign is being prepared on `lostudyla-2.0-redesign`. It should be reviewed and tested before merging into the production branch. No deployment or production-data change is implied by a commit to this branch.

## Maintainer

**Charan Teja** · B.Tech, Computer Science and Engineering (AI & ML), SRM University-AP

GitHub: [@0charanteja0-ai](https://github.com/0charanteja0-ai)

---

<div align="center">

Made for students who want a calmer, more organized way to study.

</div>
