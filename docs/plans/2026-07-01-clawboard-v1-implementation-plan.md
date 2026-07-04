# Clawboard v1 Implementation Plan

> **For Hermes:** Implement directly in `~/clawboard` using Docker-first validation.

**Goal:** Build Clawboard v1 as a standalone Docker-deployed personal data-engineering task cockpit with project Kanban, Claw worklog, evidence, REST API, and CLI helper.

**Architecture:** FastAPI serves both web UI and JSON API. SQLite WAL stores projects, tasks, checklists, events, artifacts, and tags. Jinja templates + HTMX-style partial-friendly pages provide the UI without a Node build step. Docker Compose runs the app on host port `8791` with persistent `./data` and `./uploads` volumes.

**Tech Stack:** Python 3.11, FastAPI, Uvicorn, Jinja2, SQLite, stdlib PBKDF2 auth, Docker Compose, vanilla CSS/JS.

---

## Task 1: Create repo foundation

**Objective:** Create project folders, dependency manifests, Dockerfile, compose file, and env example.

**Files:**
- Create: `requirements.txt`
- Create: `Dockerfile`
- Create: `docker-compose.yml`
- Create: `.env.example`
- Create: `README.md`

**Verification:** `docker compose config` should parse successfully.

## Task 2: Implement app config/auth/database core

**Objective:** Add configuration loading, password hashing/session cookie helpers, and SQLite schema initialization.

**Files:**
- Create: `app/clawboard/config.py`
- Create: `app/clawboard/auth.py`
- Create: `app/clawboard/db.py`

**Verification:** Python import smoke test should initialize a temp DB and seed projects idempotently.

## Task 3: Implement service layer

**Objective:** Add project/task/event/artifact/cockpit functions with append-only worklog events.

**Files:**
- Create: `app/clawboard/services.py`

**Verification:** Create project/task, change status, add comment/evidence, read cockpit summary from a temp DB.

## Task 4: Implement FastAPI routes

**Objective:** Add health, login/logout, web pages, and REST API endpoints.

**Files:**
- Create: `app/clawboard/main.py`

**Verification:** `GET /healthz`, login, create task API, and cockpit page work under TestClient or container curl.

## Task 5: Implement templates and static assets

**Objective:** Build warm technical cockpit UI with project rail, board columns, task detail, worklog, and projects pages.

**Files:**
- Create: `app/clawboard/templates/base.html`
- Create: `app/clawboard/templates/login.html`
- Create: `app/clawboard/templates/cockpit.html`
- Create: `app/clawboard/templates/project_board.html`
- Create: `app/clawboard/templates/task_detail.html`
- Create: `app/clawboard/templates/worklog.html`
- Create: `app/clawboard/templates/projects.html`
- Create: `app/clawboard/static/css/app.css`
- Create: `app/clawboard/static/js/app.js`

**Verification:** Browser smoke test shows non-blank cockpit and project board.

## Task 6: Implement CLI helper

**Objective:** Provide `clawboard` CLI for Claw to add/start/note/evidence/block/done tasks through API token auth.

**Files:**
- Create: `app/cli/clawboard.py`

**Verification:** CLI can hit `/api/projects` and create/update a task against running container.

## Task 7: Add tests and deploy

**Objective:** Add smoke tests, build Docker image, start service on port `8791`, verify persistence.

**Files:**
- Create: `app/tests/test_smoke.py`

**Commands:**
- `python -m pytest app/tests -q`
- `docker compose build`
- `docker compose up -d`
- `curl http://127.0.0.1:8791/healthz`

**Acceptance:** All tests pass; UI reachable at `http://10.10.20.10:8791`; SQLite persists in `./data/clawboard.db`.
