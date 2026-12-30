# LOSTUDYLA
Student Productivity Manager built using Python and Flask
# 🚀 LOSTUDYLA – Student Productivity Manager

**Plan smarter. Study better. Achieve more.**

LOSTUDYLA is a web-based student productivity management application designed to help students organize their academic activities, manage assignments, plan study sessions, and improve focus through a Pomodoro timer.

Built using Python, Flask, Neon PostgreSQL, HTML, CSS, and JavaScript, LOSTUDYLA brings essential student productivity tools together in one account-based platform.

---

## ✨ Features

### 📊 Personal Dashboard
- View total, completed, and pending assignments.
- Track assignment productivity percentage.
- Monitor daily and total study time.
- View weekly productivity statistics.
- Track Pomodoro focus sessions.
- View upcoming assignment deadlines.

### 📝 Assignment Management
- Add new assignments.
- Edit assignment details.
- Delete assignments.
- Track assignment completion status.
- Set assignment priorities and deadlines.

### 📅 Study Schedule
- Create personalized study sessions.
- Set subjects, dates, and time slots.
- Edit and delete study sessions.
- Mark study sessions as completed.
- Track completed study time.

### ⏱️ Pomodoro Focus Timer
- Configurable focus sessions from 1 to 180 minutes.
- 5-minute short breaks and 15-minute long breaks.
- Start, pause, resume, and reset controls.
- Save completed focus sessions using the selected duration.
- Track saved focus sessions and total focus minutes from the database.

### 🔐 User Authentication
- User registration and login.
- Password hashing.
- Individual user accounts.
- User-specific assignments and study schedules.

---

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web application framework |
| Neon PostgreSQL | Cloud database |
| HTML5 | Page structure |
| CSS3 | Styling and responsive design |
| JavaScript | Interactive timer functionality |
| Git & GitHub | Version control and project hosting |

---

## 📂 Project Structure

```text
LOSTUDYLA/
│
├── app.py
├── database.py
├── requirements.txt
├── .python-version
├── .gitignore
├── static/
│   └── lostudyla-v2.css
│
└── templates/
    ├── dashboard.html
    ├── signup.html
    ├── login.html
    ├── assignments.html
    ├── edit_assignment.html
    ├── schedule.html
    ├── edit_session.html
    └── pomodoro.html
```

---

## ⚙️ Installation and Setup

Follow these steps to run LOSTUDYLA locally.

### 1. Clone the repository

```bash
git clone https://github.com/0charanteja0-ai/LOSTUDYLA.git
```

### 2. Navigate into the project folder

```bash
cd LOSTUDYLA
```

### 3. Create a virtual environment

```bash
python -m venv venv
```

### 4. Activate the virtual environment

**Windows:**

```powershell
.\venv\Scripts\activate
```

### 5. Install dependencies

```bash
pip install -r requirements.txt
```

### 6. Run the application

```bash
python app.py
```

### 7. Open in your browser

```text
http://127.0.0.1:5000
```

---

## 🎯 Project Objective

The main objective of LOSTUDYLA is to help students improve their academic organization and productivity by combining assignment management, study planning, progress tracking, and focused study sessions in one application.

---

## 🌐 Deployment

LOSTUDYLA is deployed on Vercel and uses Neon PostgreSQL for persistent account-based data. Configure `DATABASE_URL` and `SECRET_KEY` as environment variables; never commit `.env` files or database credentials.

## 🎨 LOSTUDYLA 2.0

The 2.0 design foundation introduces a responsive dark interface with violet and cyan accents, updated cards and forms, and a configurable focus timer. The existing account, assignment, study schedule, and Pomodoro database structure is retained.

---

## 👨‍💻 Developer

**Charan Teja**

Computer Science and Engineering – Artificial Intelligence & Machine Learning

SRM University-AP

**GitHub:** https://github.com/0charanteja0-ai

---

## 📄 License

This project is currently available for educational and portfolio demonstration purposes.

---

⭐ If you find LOSTUDYLA useful, consider giving this repository a star!
