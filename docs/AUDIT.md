# Audit and readiness report (31 December 2026)

## Inventory
Flask app (`app.py`, `database.py`), Jinja templates, static CSS/JS/fonts/images, one GitHub Actions workflow. No `vercel.json` (Vercel's Flask defaults). Neon tables: users, assignments, study_schedule, study_notes, pomodoro_sessions. Vercel variables present (values not read): DATABASE_URL, SECRET_KEY, RENDER.

## Bugs found and fixed
| Area | Problem in the old code | Fix |
|---|---|---|
| Security | No CSRF protection | Token on every POST |
| Security | No login attempt limit | 8 failures per 15 minutes per address and email |
| Security | `GET /logout` ended the session | Logout needs a POST |
| Security | No Content-Security-Policy; HSTS depended on proxy detection | CSP added, ProxyFix |
| Security | Deleted account kept a working session | Account checked on each request |
| Dates | Server UTC used as "today" | Browser timezone, default Asia/Kolkata |
| Timer | Drifted in background tabs, lost on refresh | End-timestamp based, stored locally |
| Timer | Failed save lost the session | Queued and retried, saved once |
| Schedule | Any edit cleared "completed" | Cleared only if date or time changes |
| Stability | Connections leaked on errors; signup race returned 500 | Per-request connection, handled |
| UI | Conflicting stylesheets, sidebar broke page layouts | One design system |
| Planner | No week navigation, no deadlines | Both added |

## Design changes
All pages rebuilt on shared layout and controls; light mode; mobile drawer; deadline orbit; FocusFlow dial with configurable focus and breaks; new Progress page; daily goal; quick-add dialog; Ctrl+K page jump; filters and search; designed empty and error states.

## Test results
| Check | Result |
|---|---|
| Python compile, template parsing, 23 pytest tests (local PostgreSQL 16) | PASS |
| CI on the pull request | PASS |
| Upgrade from the previous schema with existing rows | PASS |
| Chromium: main flows, timer, widths 1280/820/390/320, no console errors | PASS |
| Vercel preview build and landing page | PASS |
| Login and CRUD on the preview against Neon | NOT TESTED |
| Safari, Firefox, real phones, screen readers, sound, full screen | NOT TESTED |
| Independent code review | BLOCKED (usage limit) |

## Security notes still open
- Signup reveals whether an email is registered.
- No password reset or email verification.
- Rate limiting covers login only.

## Performance
The dashboard no longer runs one query per weekday. Indexes added for per-user lookups. Social image reduced from 1.6 MB to 0.6 MB. Fonts are self-hosted. No new JavaScript libraries; `tzdata` is the only new runtime dependency.

## Deployment readiness
Ready for review on the preview. Before merging:
1. Sign in on the preview and try each page.
2. Preview shares the production `DATABASE_URL`, so this applies the additive migrations to production. Take a Neon branch first if you want a restore point.
3. Merging to `main` deploys to production.

Two Vercel projects (`lostudyla` and `lostudyla-zdzq`) build this repository; only one is likely needed.
