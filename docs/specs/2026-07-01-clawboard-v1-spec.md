# Clawboard v1 Product & Technical Spec

**Date:** 2026-07-01  
**Owner:** Elka  
**Agent partner:** Claw  
**Status:** Draft approved for planning  

## 1. Summary

Clawboard is a standalone, self-hosted task cockpit for Elka's data-engineering work and Claw's agent worklog. It is intentionally separate from Hermes Kanban.

Hermes Kanban is an internal multi-agent worker queue. Clawboard is a human-facing operations cockpit: Elka can manage multiple projects, assign tasks to Claw, track data-engineering execution, see evidence, and review what Claw has done.

**MVP goal:** ship a Docker-deployed web app at `~/clawboard` with project-based Kanban boards, a cross-project cockpit, Claw worklog, REST API, and CLI helper.

## 2. Product Principles

- **Project-first:** Elka manages several concurrent projects; each project gets its own board and task namespace.
- **Evidence-first:** Personal work is not done until validation/evidence exists.
- **Agent-visible:** Claw can create, update, comment, attach evidence, and mark tasks via CLI/API.
- **Human-readable:** Elka should understand state quickly without reading Discord history.
- **Standalone:** no dependency on Hermes internals or Hermes Kanban schema.
- **Lightweight:** no Next.js; no heavy PM-suite complexity.
- **Docker deployed:** reproducible, restartable, easy backup.

## 3. Non-goals for v1

- No multi-tenant SaaS.
- No public unauthenticated access.
- No complex RBAC beyond basic users/actors.
- No real-time WebSockets required in v1.
- No semantic search in v1.
- No native Discord bot integration in v1.
- No replacement for Jira/Linear.
- No automatic Hermes session scraping in v1.

## 4. Target Users / Actors

### Elka

Primary human operator. Personal project operator managing several projects at once.

Needs:
- create and triage project tasks
- assign work to Claw
- track blocked and review items
- switch between project boards
- see daily cockpit across all projects
- inspect evidence and work history

### Claw

Agent operator. Updates tasks while working.

Needs:
- CLI/API to create/update tasks
- append notes and evidence
- mark current focus
- log command/test outputs
- set blocked/done/review states

## 5. Information Architecture

```text
Workspace: Elka Personal
└── Projects
    ├── Project Board
    ├── Tasks
    ├── Activity / Worklog
    └── Evidence / Artifacts
```

The first release supports one workspace implicitly. Projects are the main partition.

## 6. Core Concepts

### 6.1 Project

A project represents a workstream such as Matomo Pipeline, Metabase, Infra, Hermes Ops, Stock Screener, Memory Hub, or GTM Tracking QA.

Fields:
- `id`
- `slug` — short lowercase id, e.g. `matomo`
- `key_prefix` — uppercase task prefix, e.g. `MATOMO`
- `name`
- `description`
- `status` — `active`, `paused`, `archived`
- `color` — UI accent token/hex
- `repo_path` optional
- `service_url` optional
- `created_at`
- `updated_at`

### 6.2 Task

A task is a work item inside one project. It gets a human-friendly key:

```text
MATOMO-14
INFRA-03
HERMES-08
```

Fields:
- `id`
- `project_id`
- `task_key`
- `sequence_number`
- `title`
- `description`
- `status`
- `priority` — `low`, `normal`, `high`, `urgent`
- `assignee` — `el`, `claw`, `shared`, or free-form later
- `created_by` — `el`, `claw`, `system`
- `due_at` optional
- `acceptance_criteria`
- `data_context_json`
- `sort_order`
- `current_focus` boolean
- `archived_at` optional
- `created_at`
- `updated_at`

### 6.3 Task Statuses

Default per-project Kanban columns:

1. `inbox` — raw incoming request
2. `spec` — needs clarification/specification
3. `ready` — clear and ready to execute
4. `in_progress` — actively being worked
5. `blocked` — waiting on input/dependency/approval
6. `validate` — implementation done, needs data/infra validation
7. `review` — waiting for Elka/stakeholder review/handoff
8. `done` — completed with sufficient evidence
9. `archived` — hidden from normal board

Important distinction:
- `validate` is for data-engineering verification.
- `review` is for human/stakeholder handoff.

### 6.4 Data Context

Task-specific metadata for data-engineering work.

Stored as JSON in v1 to stay flexible:

```json
{
  "source_system": "Matomo",
  "dataset": "data_staging",
  "table": "events_pageview",
  "pipeline": "matomo-cloud-run-etl",
  "environment": "prod",
  "schedule": "daily 08:30 WIB",
  "freshness_sla": "D+1 09:00 WIB",
  "affected_dashboard": "Metabase BigQuery Dashboard",
  "quality_checks": ["row_count_match", "latest_partition", "null_rate"]
}
```

UI can expose common fields without needing a migration for every future data context field.

### 6.5 Activity / Worklog

Append-only event stream.

Examples:
- task created
- status changed
- assignee changed
- comment added
- evidence attached
- Claw started task
- Claw marked blocked
- Claw marked done

Fields:
- `id`
- `task_id` nullable for project-level events later
- `project_id`
- `event_type`
- `actor`
- `body`
- `metadata_json`
- `created_at`

### 6.6 Evidence / Artifacts

Evidence is first-class, because data-engineering work needs proof.

Types:
- `link`
- `sql`
- `command_output`
- `log_excerpt`
- `screenshot_path`
- `file_path`
- `metric_snapshot`
- `note`

Fields:
- `id`
- `task_id`
- `artifact_type`
- `title`
- `content`
- `url`
- `file_path`
- `metadata_json`
- `created_at`

## 7. Primary Views

### 7.1 Cockpit View

Default landing page. Cross-project view for daily operating.

Sections:
- **Current Focus** — one or more active focus tasks
- **Needs El** — blocked/review tasks assigned to El or waiting human input
- **Claw Active** — tasks in progress assigned to Claw
- **Due Soon** — due within 7 days
- **Recently Done** — latest completed tasks
- **Project Health Strip** — active projects, open counts, blocked counts

Acceptance criteria:
- User can understand today's priorities in under 10 seconds.
- User can jump from any cockpit item to task detail.

### 7.2 Project Board View

Kanban board for one selected project.

Controls:
- project switcher
- search
- assignee filter
- priority filter
- tag filter
- show archived toggle
- new task button

Columns:
- Inbox
- Spec
- Ready
- In Progress
- Blocked
- Validate
- Review
- Done

Card content:
- task key
- title
- priority marker
- assignee
- tags
- due indicator
- evidence count
- last update time

MVP movement:
- status buttons or dropdown are sufficient
- drag/drop nice-to-have if quick, not required for first working cut

### 7.3 Task Detail Drawer/Page

Shows full task context.

Sections:
- title/status/priority/assignee
- description
- acceptance criteria
- data context
- checklist
- evidence/artifacts
- activity timeline
- comment box
- quick actions: start, block, validate, review, done

### 7.4 Claw Worklog View

Timeline of Claw activity across all projects.

Filters:
- project
- event type
- date range
- task key

Purpose:
- make Claw's work auditable
- reduce need to scroll Discord
- show exactly what changed and when

### 7.5 Projects View

Manage projects.

Features:
- list active/paused/archived projects
- create/edit project
- set color and key prefix
- show counts: open, blocked, review, done this week

## 8. API Design

Base path: `/api`

### 8.1 Auth

v1 uses simple session auth for UI and bearer token for API/CLI.

Environment variables:
- `CLAWBOARD_USERNAME`
- `CLAWBOARD_PASSWORD_HASH` or initial plaintext only for bootstrap
- `CLAWBOARD_API_TOKEN`
- `CLAWBOARD_SECRET_KEY`

No raw secrets should be returned by API.

### 8.2 Project Endpoints

```http
GET    /api/projects
POST   /api/projects
GET    /api/projects/{slug}
PATCH  /api/projects/{slug}
POST   /api/projects/{slug}/archive
```

### 8.3 Task Endpoints

```http
GET    /api/projects/{slug}/tasks
POST   /api/projects/{slug}/tasks
GET    /api/tasks/{task_key}
PATCH  /api/tasks/{task_key}
POST   /api/tasks/{task_key}/status
POST   /api/tasks/{task_key}/start
POST   /api/tasks/{task_key}/block
POST   /api/tasks/{task_key}/done
POST   /api/tasks/{task_key}/archive
```

### 8.4 Comments / Events

```http
GET    /api/tasks/{task_key}/events
POST   /api/tasks/{task_key}/comments
```

### 8.5 Evidence

```http
GET    /api/tasks/{task_key}/artifacts
POST   /api/tasks/{task_key}/artifacts
DELETE /api/artifacts/{artifact_id}
```

### 8.6 Cockpit / Worklog

```http
GET /api/cockpit
GET /api/worklog
GET /api/projects/{slug}/health
```

## 9. CLI Design

Binary/script name: `clawboard`

Examples:

```bash
clawboard projects
clawboard add MATOMO "Investigate mobile multiplepage PV discrepancy" --assignee claw --priority high
clawboard start MATOMO-14
clawboard note MATOMO-14 "Found BigQuery location mismatch; rerunning query in asia-southeast1"
clawboard evidence MATOMO-14 --type sql --title "Validation query" --file /tmp/check.sql
clawboard block MATOMO-14 "Need GTM workspace approval"
clawboard done MATOMO-14 "Validated dashboard and attached row counts"
```

CLI config:

```text
~/.config/clawboard/config.toml
```

Fields:
- `base_url`
- `api_token`
- `default_actor`

For this host, CLI can also read env:
- `CLAWBOARD_URL`
- `CLAWBOARD_API_TOKEN`

## 10. Technical Architecture

### 10.1 Stack

- Backend: FastAPI
- Templates: Jinja2
- Interactivity: HTMX + small vanilla JS
- Styling: static CSS, no Tailwind build requirement for v1
- Database: SQLite WAL
- Migrations: Alembic or simple idempotent SQL migrator
- Server: Uvicorn
- Deployment: Docker Compose
- Reverse proxy: optional later, not required for LAN/VPN

Rationale:
- no Next.js
- no Node build step required
- simple Docker deployment
- reliable for internal ops tooling
- easy for Claw to update through API

### 10.2 Directory Layout

```text
~/clawboard/
  app/
    clawboard/
      __init__.py
      main.py
      config.py
      db.py
      auth.py
      models.py
      schemas.py
      services/
        projects.py
        tasks.py
        events.py
        artifacts.py
        cockpit.py
      routers/
        web.py
        api_projects.py
        api_tasks.py
        api_cockpit.py
      templates/
        base.html
        cockpit.html
        project_board.html
        task_detail.html
        projects.html
        worklog.html
        partials/
      static/
        css/app.css
        js/app.js
    cli/
      clawboard.py
    tests/
      test_projects.py
      test_tasks.py
      test_api.py
      test_cli.py
  data/
    clawboard.db
  uploads/
  docs/
    specs/
      2026-07-01-clawboard-v1-spec.md
    plans/
  Dockerfile
  docker-compose.yml
  .env.example
  README.md
```

### 10.3 Docker Compose

Service:
- `clawboard`

Port:
- host `8791` -> container `8000`

Volumes:
- `./data:/app/data`
- `./uploads:/app/uploads`

Restart policy:
- `unless-stopped`

Healthcheck:
- `GET /healthz`

### 10.4 Config

`.env`:

```env
CLAWBOARD_HOST=0.0.0.0
CLAWBOARD_PORT=8000
CLAWBOARD_DB_PATH=/app/data/clawboard.db
CLAWBOARD_UPLOAD_DIR=/app/uploads
CLAWBOARD_USERNAME=elka
CLAWBOARD_PASSWORD_HASH=
CLAWBOARD_API_TOKEN=
CLAWBOARD_SECRET_KEY=
CLAWBOARD_TIMEZONE=Asia/Jakarta
```

Bootstrap command can generate password hash and API token.

## 11. Database Schema Draft

```sql
CREATE TABLE projects (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  slug TEXT NOT NULL UNIQUE,
  key_prefix TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'active',
  color TEXT NOT NULL DEFAULT 'amber',
  repo_path TEXT,
  service_url TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE tasks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id INTEGER NOT NULL REFERENCES projects(id),
  sequence_number INTEGER NOT NULL,
  task_key TEXT NOT NULL UNIQUE,
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'inbox',
  priority TEXT NOT NULL DEFAULT 'normal',
  assignee TEXT NOT NULL DEFAULT 'shared',
  created_by TEXT NOT NULL DEFAULT 'el',
  due_at TEXT,
  acceptance_criteria TEXT NOT NULL DEFAULT '',
  data_context_json TEXT NOT NULL DEFAULT '{}',
  sort_order REAL NOT NULL DEFAULT 0,
  current_focus INTEGER NOT NULL DEFAULT 0,
  archived_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(project_id, sequence_number)
);

CREATE INDEX idx_tasks_project_status ON tasks(project_id, status, sort_order);
CREATE INDEX idx_tasks_assignee ON tasks(assignee);
CREATE INDEX idx_tasks_due_at ON tasks(due_at);

CREATE TABLE task_checklist_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  label TEXT NOT NULL,
  done INTEGER NOT NULL DEFAULT 0,
  sort_order REAL NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE task_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id INTEGER NOT NULL REFERENCES projects(id),
  task_id INTEGER REFERENCES tasks(id) ON DELETE CASCADE,
  event_type TEXT NOT NULL,
  actor TEXT NOT NULL,
  body TEXT NOT NULL DEFAULT '',
  metadata_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);

CREATE INDEX idx_events_task_created ON task_events(task_id, created_at);
CREATE INDEX idx_events_project_created ON task_events(project_id, created_at);

CREATE TABLE task_artifacts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  artifact_type TEXT NOT NULL,
  title TEXT NOT NULL,
  content TEXT NOT NULL DEFAULT '',
  url TEXT,
  file_path TEXT,
  metadata_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);

CREATE TABLE tags (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE
);

CREATE TABLE task_tags (
  task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
  PRIMARY KEY (task_id, tag_id)
);
```

SQLite PRAGMAs:

```sql
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;
PRAGMA busy_timeout=5000;
```

## 12. UI Design Direction

Name: **Clawboard**

Visual language: **Warm Technical Cockpit**

Rules:
- not Hermes teal
- not Jira corporate
- not generic Trello
- warm charcoal base
- muted amber/green accent
- mono for IDs, timestamps, metrics
- restrained motion
- dense enough for daily ops but not cockpit overload

Suggested palette:

```css
--bg: #171512;
--panel: #211f1a;
--panel-soft: #2a2721;
--line: rgba(245, 220, 170, 0.14);
--text: #f4efe6;
--muted: #a7a096;
--accent: #d6a84f;
--accent-green: #8fae78;
--danger: #c76d5a;
--blue: #7f9fb8;
```

Typography:
- UI: system fallback initially, later Satoshi/Geist if bundled
- Mono: JetBrains Mono fallback stack for IDs

Main layout:

```text
Left rail: projects + filters
Top bar: command/search + current actor
Main: cockpit or board
Right drawer: task detail
Bottom/side strip: recent worklog snippets
```

## 13. Validation / Acceptance Criteria

MVP is complete when:

1. `docker compose up -d` starts Clawboard.
2. `GET /healthz` returns OK.
3. UI is accessible at `http://10.10.20.10:8791`.
4. Login works.
5. User can create a project with key prefix.
6. User can create a task in a project.
7. Task gets key like `MATOMO-1`.
8. User can move task across statuses.
9. User can add comments and evidence.
10. Cockpit shows cross-project current focus, blocked, review, active Claw tasks.
11. Worklog shows task events chronologically.
12. CLI can create/start/note/block/done a task.
13. SQLite database persists across container restart.
14. Docker service has `restart: unless-stopped`.
15. Basic test suite passes.

## 14. Initial Seed Projects

Recommended seed list:

- `matomo` / `MATOMO` — Matomo Pipeline & Tracking QA
- `metabase` / `META` — Metabase / BigQuery dashboards
- `infra` / `INFRA` — Homelab / server ops
- `hermes` / `HERMES` — Hermes operations
- `stock` / `STOCK` — Stock Screener
- `memory` / `MEM` — Memory Hub / GBrain
- `affiliate` / `AFF` — Shopee affiliate systems

Seed is optional but useful for first login.

## 15. Implementation Strategy

Phase 1 — Foundation:
- create repo layout
- Dockerfile + compose
- FastAPI app + healthz
- config/env handling
- SQLite init/migrations

Phase 2 — Core API:
- projects CRUD
- tasks CRUD/status transitions
- event logging
- artifact create/list
- cockpit aggregation

Phase 3 — UI:
- base layout
- login/session
- cockpit view
- project board
- task detail
- worklog

Phase 4 — CLI:
- config discovery
- token auth
- add/start/note/evidence/block/done commands

Phase 5 — QA/deploy:
- tests
- Docker smoke test
- browser check
- document usage

## 16. Open Decisions

These can be decided during implementation:

1. Use cookie session only, or cookie + API token from day one?  
   Recommendation: both from day one.

2. Drag/drop in v1?  
   Recommendation: status dropdown/buttons first; drag/drop if time permits.

3. File uploads in v1?  
   Recommendation: store URL/file path/text artifacts first. Actual upload can be v1.1.

4. Default seed projects?  
   Recommendation: yes, but make idempotent and editable.

5. HTTPS?  
   Recommendation: not in app. Use LAN/Tailscale first, Caddy later if exposed beyond trusted network.

## 17. Risks

- Scope creep into full PM suite. Mitigation: keep v1 focused on cockpit, boards, evidence, worklog.
- Overbuilding UI. Mitigation: HTMX + simple JS; premium CSS, minimal JS complexity.
- Security if exposed publicly. Mitigation: auth required; API token; recommend Tailscale/Caddy for public access.
- Agent forgetting to update board. Mitigation: CLI commands and future skill/memory procedure.

## 18. Future Enhancements

v1.1:
- drag/drop ordering
- file upload attachments
- saved filters
- daily digest cron
- project health checks

v2:
- Hermes session summary attached to tasks
- semantic search
- project templates for data pipelines/backfills/incidents
- scheduled recurring tasks
- BigQuery validation snippets

v3:
- AI triage from rough requests
- automatic spec/checklist drafting
- incident mode
- integration with Discord/Telegram gateway messages

## 19. Final Direction

Build **Clawboard v1** as a standalone Docker-deployed FastAPI + SQLite + HTMX/Jinja app.

Primary identity:

> Clawboard is Elka's personal data-engineering command center and Claw's transparent worklog.

Default port: `8791`.  
Default path: `~/clawboard`.  
Default deployment: Docker Compose.  
Default UI: warm technical cockpit.
