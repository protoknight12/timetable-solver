# SATurn

AI-assisted school timetable maker, built for the National Autumn IT Tournament "Джон Атанасов" (December 2026, Sofia).

> **Status:** feature freeze since **26.11.2026**: fixes, polish and tests only.

**Full documentation (Bulgarian): [docs/README.md](docs/README.md)** — user guides for admins and viewers, constraint
reference, installation and operations, REST API, technical overview and developer guide.

## Core principle

**The LLM reads text and proposes constraints. It never places lessons.**

1. An admin describes requirements in plain Bulgarian text, or fills in a form.
2. The LLM turns the text into *proposed* constraints in a strict JSON format.
3. An admin confirms or rejects each proposed constraint.
4. The solver (OR-Tools CP-SAT) builds the timetable from confirmed constraints only.
5. A deterministic checker independently verifies the result and reports violations.

The app must work end to end with the LLM switched off.

## Stack

Python 3.12, Flask, SQLAlchemy 2.x, PostgreSQL 16, Redis + RQ, OR-Tools CP-SAT, Pydantic v2, Flask-Login,
Flask-WTF, Flask-Limiter, Bootstrap 5.3, Docker Compose.
Full details and open decisions: [TECH_STACK.md](TECH_STACK.md).

## Repository layout

| Folder | Purpose |
|---|---|
| `app/` | Flask app. The only place that touches the database |
| `schema/` | Pydantic constraint models (no Flask/DB imports) |
| `solver/` | CP-SAT model (no Flask/DB imports) |
| `checker/` | Independent verifier: `check(solver_input, result)` returns violations (no Flask/DB/solver imports) |
| `seeds/` | Anonymized demo data only |
| `migrations/` | Alembic migrations |
| `tools/` | Seed conversion and the solver benchmark (`tools/bench_solver.py`, not run in CI) |
| `tests/` | Tests for checker, solver and app |

## Getting started

```bash
cp .env.example .env
docker compose up --build    # http://localhost:8000
```

For local development without Docker: `uv sync`, then `uv run pytest`.

Database (PostgreSQL via `DATABASE_URL`; without it the app uses a throwaway in-memory SQLite):

```bash
uv run flask --app app db upgrade   # create/update the schema
uv run flask --app app seed         # load the demo school into an empty DB (--reset replaces it)
uv run flask --app app create-user NAME --role admin|viewer [--password-env VAR]
```

For the infeasibility demo load the clashing-constraints school: `uv run flask --app app seed seeds/conflict_school.json --reset`.

`flask seed` also creates the demo accounts `admin` (Администратор) and `preglad` (Преглед) when
`DEMO_ADMIN_PASSWORD` / `DEMO_VIEWER_PASSWORD` are set in `.env`; otherwise it skips them.

DB tests run on SQLite by default; set `TEST_DATABASE_URL` to run them on PostgreSQL (CI does).
Configuration variables are documented in [.env.example](.env.example).

## Self-hosting on a school server

Needs a Linux server with Docker Engine and Docker Compose v2 (the script does not install them).

```bash
git clone <repo-url> saturn && cd saturn
./install.sh
```

The script creates `.env` (random `SECRET_KEY` and database password, optional Anthropic API key; empty key means
`LLM_ENABLED=false`), builds and starts the stack, runs the migrations, asks for the first administrator's
username and password (no default password), and prints the URL (port 8000).

Safe to re-run: an existing `.env`, database and administrator are left alone. Do not delete `.env` while the
`db-data` volume exists: the new database password would not match the old database. Put a reverse proxy
with HTTPS in front for real use.

## REST API (read-only)

Other systems (a school website, an e-diary, a hallway display) can read the **published** timetable as JSON
under `/api/v1`. GET only; drafts are never returned. The full description is at `/api/v1/openapi.json`
(paste it into any OpenAPI/Swagger viewer).

| Endpoint | What it returns |
|---|---|
| `GET /api/v1/timetable` | every lesson; filters `class_id`, `teacher_id`, `room_id`, `day` |
| `GET /api/v1/classes/{id}/timetable`, `/teachers/{id}/timetable` | one class or teacher |
| `GET /api/v1/classes`, `/teachers`, `/rooms`, `/subjects`, `/periods` | reference data |
| `GET /api/v1/public/{token}` | one class by its public link token, no login |

Access: a logged-in session (any role), or `Authorization: Bearer <API_TOKEN>` if `API_TOKEN` is set in `.env`.
Rate limit: 120 requests/min per user or IP (public endpoint: 60/min per IP). Errors are JSON:
`{"error": {"code": 404, "message": "..."}}`.

```bash
curl -H "Authorization: Bearer $API_TOKEN" https://<host>/api/v1/timetable?class_id=3
```

## Viewing the frontend

The frontend is server-rendered Flask + Jinja2 with Bootstrap 5.3 (no build step, no SPA).

**Fastest way (no Docker, no database needed yet):**

```bash
uv sync
uv run flask --app app run --debug    # http://127.0.0.1:5000
```

`--debug` reloads the server and the templates when you save a file. Then open:

| URL | Page |
|---|---|
| `/` | Home: welcome text and a "Вход" button |
| `/login` | Login form (username, password, "Запомни ме") |
| `/logout` | POST only, from the navbar |
| `/data/teachers/`, `/data/subjects/`, `/data/rooms/`, `/data/classes/`, `/data/periods/`, `/data/courses/` | Data lists (navbar "Данни"); admins also get add/edit/delete. Extra groups of a class and the parts of a course ("Учебен план") are on their edit pages |

**With Docker:** `docker compose up --build`, then open http://localhost:8000 (gunicorn, no auto-reload).

Things to try:

- **Dark mode:** click the "Тъмна тема" button in the navbar. The choice is saved in the browser (`localStorage`);
  on the first visit it follows the operating system setting.
- **Mobile layout:** narrow the window below 992 px. The navbar collapses into a hamburger menu.

Current limits:

- Login works (BE-05): roles `admin` (Администратор, may change data) and `viewer` (Преглед, read only),
  CSRF on every form, and login attempts limited to 5 per minute. Create an account first (see above).
- The "Разписание" menu item is disabled until its page exists.
- Bootstrap, Bootstrap Icons and HTMX are served from `app/static/vendor/`, so the pages work without an internet connection.

### Frontend layout

| Path | Purpose |
|---|---|
| `app/templates/base.html` | Base layout: navbar, theme toggle, flashed messages, `{% block title %}` and `{% block content %}` |
| `app/templates/index.html`, `login.html` | Pages; each starts with `{% extends "base.html" %}` |
| `app/static/css/app.css` | Our own CSS on top of Bootstrap (keep it small) |
| `app/static/js/theme.js` | Light/dark toggle (an inline script in `base.html` sets the theme before first paint to avoid a flash) |
| `app/routes/pages.py` | Routes that render the pages (`pages` blueprint) |

New pages: add a template that extends `base.html`, add a route in `app/routes/`, and add a test in `tests/app/`.
Keep all user-facing text in Bulgarian and make sure every page is readable in both light and dark mode.

## Ground rules

- `solver/` and `checker/` never import Flask, SQLAlchemy or anything from `app/`.
- Every code change comes with tests. A solver change without a checker test is incomplete.
- No secrets, real names or real school data in the repository.
- User-facing text is Bulgarian. Code, comments and commit messages are English.
- Changes to the constraint JSON format or the database schema are agreed by both developers first.

## License

[MIT](LICENSE).
