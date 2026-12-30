# LOSTUDYLA

**Plan smarter. Study better. Achieve more.**

LOSTUDYLA is a personal student productivity workspace built with Flask and PostgreSQL. It brings academic task management, study planning, personal notes, focus sessions, and progress tracking into one account-based application.

## Features

### Personal dashboard
- Overview of assignment progress and study activity.
- Weekly productivity summary.
- Daily study goal progress.
- Quick access to the main workspace tools.

### Assignments
- Create, edit, and delete assignments.
- Store subject, deadline, and priority information.
- Mark assignments as complete or pending.
- View upcoming work and progress.

### Study schedule and weekly planner
- Create study sessions with a subject, date, and time range.
- Edit, delete, and complete scheduled sessions.
- View the current week from Monday through Sunday.
- Keep each user's schedule separate.

### Focus timer
- Choose a custom focus duration from 1 to 180 minutes.
- Start, pause, resume, and reset a focus session.
- View a circular live progress dial and use Space to start/pause or R to reset.
- Switch between focus, short-break, and long-break modes.
- Save completed focus sessions and track accumulated focus time.

### Personal study notes
- Create, edit, and delete notes.
- Add a subject or tag to each note.
- Search notes from the notes page.
- Keep notes private to the signed-in account.

### Account and navigation
- User registration, login, and logout.
- Passwords stored as secure password hashes.
- Shared workspace sidebar across signed-in pages.
- Responsive layout for desktop and smaller screens.

## Technology

| Technology | Role |
|---|---|
| Python | Backend language |
| Flask | Web framework and routing |
| Neon PostgreSQL | Persistent relational database |
| pg8000 | PostgreSQL driver |
| HTML and CSS | Page structure and styling |
| JavaScript | Interactive focus timer and note search |
| Git and GitHub | Version control and collaboration |
| Vercel | Hosting platform |

## Project structure

```text
LOSTUDYLA/
├── app.py
├── database.py
├── requirements.txt
├── .python-version
├── .gitignore
├── README.md
├── static/
│   ├── favicon.svg
│   ├── og-image.png
│   └── lostudyla-v2.css
└── templates/
    ├── _sidebar.html
    ├── home.html
    ├── login.html
    ├── signup.html
    ├── dashboard.html
    ├── assignments.html
    ├── edit_assignment.html
    ├── schedule.html
    ├── edit_session.html
    ├── calendar.html
    ├── pomodoro.html
    └── notes.html
```

## Run locally on Windows

### 1. Clone the repository

```powershell
git clone https://github.com/0charanteja0-ai/LOSTUDYLA.git
cd LOSTUDYLA
```

### 2. Create and activate a virtual environment

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use the Python executable directly from `venv\Scripts\python.exe` or follow your machine's PowerShell execution-policy guidance.

### 3. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 4. Configure environment variables

Create a local `.env` file in the project root. Add your own Neon PostgreSQL connection string and a long, random secret key:

```env
DATABASE_URL=your_neon_postgresql_connection_string
SECRET_KEY=replace_with_a_long_random_secret
```

Do not commit `.env`, database credentials, or secret keys. The application intentionally stops at startup if `SECRET_KEY` is missing.

### 5. Start the application

```powershell
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

## Main application routes

| Page | Route |
|---|---|
| Homepage | `/` |
| Sign up | `/signup` |
| Login | `/login` |
| Dashboard | `/dashboard` |
| Assignments | `/assignments` |
| Study schedule | `/schedule` |
| Weekly planner | `/calendar` |
| Focus timer | `/pomodoro` |
| Study notes | `/notes` |

## Database and privacy

The application uses Neon PostgreSQL. Tables are created with additive `CREATE TABLE IF NOT EXISTS` statements. User-owned records are queried using the signed-in user's ID so one account cannot access another account's assignments, sessions, or notes through normal application routes.

Use a separate development database when testing schema or data changes. Never place production credentials in source code or commit database exports.

## Automated checks

GitHub Actions runs on pushes to `main` and `lostudyla-2.0-redesign`, and on pull requests targeting `main`. The workflow installs the pinned Python dependencies, compiles the application modules, and parses the Jinja templates for syntax errors. These checks do not replace database-backed end-to-end testing.

## Project status

LOSTUDYLA 2.0 is being developed on the `lostudyla-2.0-redesign` branch. Review and test the branch before merging it into the production branch. A successful code commit or preview build alone does not mean every application workflow has been runtime-tested.

## Developer

**Charan Teja**  
B.Tech — Computer Science and Engineering (AI & ML), SRM University-AP

GitHub: [0charanteja0-ai](https://github.com/0charanteja0-ai)

---

Made to help students build consistent study habits and manage their academic work in one place.
