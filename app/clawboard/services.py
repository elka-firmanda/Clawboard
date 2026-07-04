from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

from .db import decode_json, now_iso, rows_to_dicts

STATUSES = ["inbox", "ready", "in_progress", "blocked", "review", "done"]
STATUS_LABELS = {
    "inbox": "Inbox",
    "ready": "Ready",
    "in_progress": "In Progress",
    "blocked": "Blocked",
    "review": "Review",
    "done": "Done",
}
PRIORITIES = ["low", "normal", "high", "urgent"]
ASSIGNEES = ["human", "claw", "shared"]
PROJECT_COLORS = ["amber", "blue", "green", "teal", "rose", "violet", "sand", "slate"]


def normalize_person(value: Any) -> str:
    normalized = str(value or "").strip().lower()
    if normalized in {"el", "elka", "human"}:
        return "human"
    if normalized in {"claw", "shared"}:
        return normalized
    return normalized or "shared"


def person_label(value: Any) -> str:
    labels = {"human": "Human", "el": "Human", "elka": "Human", "claw": "Claw", "shared": "Shared"}
    normalized = str(value or "").strip().lower()
    return labels.get(normalized, str(value or "").strip().title() or "Shared")


def humanize_text(value: Any) -> str:
    return re.sub(r"\b(?:Elka|elka|El|el)\b", "Human", str(value or ""))


def list_projects(conn: sqlite3.Connection, include_archived: bool = False) -> list[dict[str, Any]]:
    where = "" if include_archived else "WHERE status != 'archived'"
    rows = conn.execute(f"SELECT * FROM projects {where} ORDER BY status, sort_order, name").fetchall()
    projects = rows_to_dicts(rows)
    for p in projects:
        counts = conn.execute(
            "SELECT status, COUNT(*) c FROM tasks WHERE project_id=? AND archived_at IS NULL GROUP BY status",
            (p["id"],),
        ).fetchall()
        p["counts"] = {r["status"]: r["c"] for r in counts}
    return projects


def get_project(conn: sqlite3.Connection, slug: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM projects WHERE slug=?", (slug,)).fetchone()
    return dict(row) if row else None


def create_project(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    ts = now_iso()
    slug = data["slug"].strip().lower().replace(" ", "-")
    prefix = data.get("key_prefix") or slug[:5].upper()
    color = data.get("color", "amber")
    if color not in PROJECT_COLORS:
        color = "amber"
    sort_order = conn.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 n FROM projects").fetchone()["n"]
    conn.execute(
        """
        INSERT INTO projects(slug, key_prefix, name, description, color, sort_order, repo_path, service_url, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (slug, prefix.upper(), data["name"].strip(), data.get("description", ""), color, float(sort_order), data.get("repo_path"), data.get("service_url"), ts, ts),
    )
    return get_project(conn, slug)  # type: ignore[return-value]


def reorder_projects(conn: sqlite3.Connection, slugs: list[str], actor: str = "human") -> list[dict[str, Any]]:
    clean_slugs = [str(slug).strip().lower() for slug in slugs if str(slug).strip()]
    if not clean_slugs:
        raise ValueError("at least one project slug is required")
    existing = {row["slug"]: dict(row) for row in conn.execute("SELECT * FROM projects WHERE status != 'archived'").fetchall()}
    missing = [slug for slug in clean_slugs if slug not in existing]
    if missing:
        raise ValueError(f"unknown project slug(s): {', '.join(missing)}")
    ts = now_iso()
    seen: set[str] = set()
    ordered_slugs: list[str] = []
    for slug in clean_slugs:
        if slug not in seen:
            ordered_slugs.append(slug)
            seen.add(slug)
    remaining = [slug for slug in existing if slug not in seen]
    for index, slug in enumerate(ordered_slugs + remaining, start=1):
        project = existing[slug]
        conn.execute("UPDATE projects SET sort_order=?, updated_at=? WHERE slug=?", (float(index), ts, slug))
        if slug in seen:
            add_event(conn, project["id"], None, "project_reordered", actor, "Reordered project in sidebar", {"sort_order": index})
    return list_projects(conn)


def update_project(conn: sqlite3.Connection, slug: str, data: dict[str, Any], actor: str = "human") -> dict[str, Any]:
    project = get_project(conn, slug)
    if not project:
        raise ValueError("project not found")
    color = data.get("color") or project["color"]
    if color not in PROJECT_COLORS:
        color = project["color"]
    ts = now_iso()
    conn.execute(
        "UPDATE projects SET name=?, description=?, color=?, updated_at=? WHERE id=?",
        (
            (data.get("name") or project["name"]).strip(),
            data.get("description", project["description"]),
            color,
            ts,
            project["id"],
        ),
    )
    add_event(
        conn,
        project["id"],
        None,
        "project_updated",
        actor,
        "Updated project settings",
        {"fields": ["name", "description", "color"]},
    )
    return get_project(conn, slug)  # type: ignore[return-value]


def set_project_status(conn: sqlite3.Connection, slug: str, status: str, actor: str = "human") -> dict[str, Any]:
    if status not in {"active", "paused", "archived"}:
        raise ValueError("invalid project status")
    project = get_project(conn, slug)
    if not project:
        raise ValueError("project not found")
    ts = now_iso()
    conn.execute("UPDATE projects SET status=?, updated_at=? WHERE id=?", (status, ts, project["id"]))
    add_event(
        conn,
        project["id"],
        None,
        "project_status_changed",
        actor,
        f"Project moved to {status}",
        {"from": project["status"], "to": status},
    )
    return get_project(conn, slug)  # type: ignore[return-value]


def add_event(conn: sqlite3.Connection, project_id: int, task_id: int | None, event_type: str, actor: str, body: str = "", metadata: dict[str, Any] | None = None) -> None:
    actor = normalize_person(actor)
    conn.execute(
        "INSERT INTO task_events(project_id, task_id, event_type, actor, body, metadata_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (project_id, task_id, event_type, actor, body, json.dumps(metadata or {}), now_iso()),
    )


def _next_sequence(conn: sqlite3.Connection, project_id: int) -> int:
    row = conn.execute("SELECT COALESCE(MAX(sequence_number), 0) + 1 n FROM tasks WHERE project_id=?", (project_id,)).fetchone()
    return int(row["n"])


def create_task(conn: sqlite3.Connection, project_slug: str, data: dict[str, Any], actor: str = "human") -> dict[str, Any]:
    project = get_project(conn, project_slug)
    if not project:
        raise ValueError("project not found")
    seq = _next_sequence(conn, project["id"])
    task_key = f"{project['key_prefix']}-{seq}"
    ts = now_iso()
    status = data.get("status") or "inbox"
    if status not in STATUSES:
        status = "inbox"
    priority = data.get("priority") or "normal"
    if priority not in PRIORITIES:
        priority = "normal"
    assignee = normalize_person(data.get("assignee") or "shared")
    if assignee not in ASSIGNEES:
        assignee = "shared"
    conn.execute(
        """
        INSERT INTO tasks(project_id, sequence_number, task_key, title, description, status, priority, assignee, created_by,
                          due_at, acceptance_criteria, data_context_json, sort_order, current_focus, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (project["id"], seq, task_key, data["title"].strip(), data.get("description", ""), status, priority, assignee, actor,
         data.get("due_at"), data.get("acceptance_criteria", ""), json.dumps(data.get("data_context") or {}), float(seq), int(bool(data.get("current_focus"))), ts, ts),
    )
    task = get_task(conn, task_key)
    add_event(conn, project["id"], task["id"], "task_created", actor, f"Created {task_key}", {"status": status})
    return task


def list_tasks(conn: sqlite3.Connection, project_slug: str | None = None, include_archived: bool = False) -> list[dict[str, Any]]:
    params: list[Any] = []
    where = []
    if project_slug:
        where.append("p.slug=?")
        params.append(project_slug)
    if not include_archived:
        where.append("t.archived_at IS NULL")
    sql_where = "WHERE " + " AND ".join(where) if where else ""
    rows = conn.execute(
        f"""
        SELECT t.*, p.slug project_slug, p.name project_name, p.key_prefix
        FROM tasks t JOIN projects p ON p.id=t.project_id
        {sql_where}
        ORDER BY p.name, t.status, t.updated_at DESC, t.id DESC
        """,
        params,
    ).fetchall()
    tasks = rows_to_dicts(rows)
    for t in tasks:
        t["data_context"] = decode_json(t.get("data_context_json"), {})
        t["artifact_count"] = conn.execute("SELECT COUNT(*) c FROM task_artifacts WHERE task_id=?", (t["id"],)).fetchone()["c"]
    return tasks


def get_task(conn: sqlite3.Connection, task_key: str) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT t.*, p.slug project_slug, p.name project_name, p.key_prefix
        FROM tasks t JOIN projects p ON p.id=t.project_id WHERE t.task_key=?
        """,
        (task_key.upper(),),
    ).fetchone()
    if not row:
        return None
    task = dict(row)
    task["data_context"] = decode_json(task.get("data_context_json"), {})
    task["events"] = rows_to_dicts(conn.execute("SELECT * FROM task_events WHERE task_id=? ORDER BY created_at DESC, id DESC LIMIT 100", (task["id"],)).fetchall())
    task["artifacts"] = rows_to_dicts(conn.execute("SELECT * FROM task_artifacts WHERE task_id=? ORDER BY created_at DESC, id DESC", (task["id"],)).fetchall())
    task["checklist"] = rows_to_dicts(conn.execute("SELECT * FROM task_checklist_items WHERE task_id=? ORDER BY sort_order, id", (task["id"],)).fetchall())
    return task


def update_task(conn: sqlite3.Connection, task_key: str, data: dict[str, Any], actor: str = "claw") -> dict[str, Any]:
    task = get_task(conn, task_key)
    if not task:
        raise ValueError("task not found")
    allowed = ["title", "description", "priority", "assignee", "due_at", "acceptance_criteria"]
    sets = []
    params: list[Any] = []
    for key in allowed:
        if key in data:
            sets.append(f"{key}=?")
            params.append(normalize_person(data[key]) if key == "assignee" else data[key])
    if "data_context" in data:
        sets.append("data_context_json=?")
        params.append(json.dumps(data["data_context"] or {}))
    if not sets:
        return task
    sets.append("updated_at=?")
    params.append(now_iso())
    params.append(task["id"])
    conn.execute(f"UPDATE tasks SET {', '.join(sets)} WHERE id=?", params)
    add_event(conn, task["project_id"], task["id"], "task_updated", actor, "Updated task", {"fields": list(data.keys())})
    return get_task(conn, task_key)  # type: ignore[return-value]


def set_status(conn: sqlite3.Connection, task_key: str, status: str, actor: str = "claw", note: str = "") -> dict[str, Any]:
    if status not in STATUSES:
        raise ValueError("invalid status")
    task = get_task(conn, task_key)
    if not task:
        raise ValueError("task not found")
    conn.execute("UPDATE tasks SET status=?, current_focus=?, updated_at=? WHERE id=?", (status, 1 if status == "in_progress" else task["current_focus"], now_iso(), task["id"]))
    add_event(conn, task["project_id"], task["id"], "status_changed", actor, note or f"Moved to {STATUS_LABELS[status]}", {"from": task["status"], "to": status})
    return get_task(conn, task_key)  # type: ignore[return-value]


def add_comment(conn: sqlite3.Connection, task_key: str, body: str, actor: str = "claw") -> None:
    task = get_task(conn, task_key)
    if not task:
        raise ValueError("task not found")
    add_event(conn, task["project_id"], task["id"], "comment", actor, body)
    conn.execute("UPDATE tasks SET updated_at=? WHERE id=?", (now_iso(), task["id"]))


def add_artifact(conn: sqlite3.Connection, task_key: str, data: dict[str, Any], actor: str = "claw") -> dict[str, Any]:
    task = get_task(conn, task_key)
    if not task:
        raise ValueError("task not found")
    cur = conn.execute(
        """
        INSERT INTO task_artifacts(task_id, artifact_type, title, content, url, file_path, metadata_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (task["id"], data.get("artifact_type", "note"), data.get("title", "Evidence"), data.get("content", ""), data.get("url"), data.get("file_path"), json.dumps(data.get("metadata") or {}), now_iso()),
    )
    add_event(conn, task["project_id"], task["id"], "artifact_added", actor, data.get("title", "Evidence attached"), {"artifact_id": cur.lastrowid, "type": data.get("artifact_type", "note")})
    return dict(conn.execute("SELECT * FROM task_artifacts WHERE id=?", (cur.lastrowid,)).fetchone())


def archive_task(conn: sqlite3.Connection, task_key: str, actor: str = "claw") -> dict[str, Any]:
    task = get_task(conn, task_key)
    if not task:
        raise ValueError("task not found")
    conn.execute("UPDATE tasks SET archived_at=?, updated_at=? WHERE id=?", (now_iso(), now_iso(), task["id"]))
    add_event(conn, task["project_id"], task["id"], "task_archived", actor, "Archived task")
    return get_task(conn, task_key)  # type: ignore[return-value]


def cockpit(conn: sqlite3.Connection) -> dict[str, Any]:
    all_tasks = list_tasks(conn)
    return {
        "focus": [t for t in all_tasks if t["current_focus"] and t["status"] not in ("done",)],
        "needs_human": [t for t in all_tasks if t["status"] in ("blocked", "review") or normalize_person(t["assignee"]) == "human"],
        "needs_el": [t for t in all_tasks if t["status"] in ("blocked", "review") or normalize_person(t["assignee"]) == "human"],
        "claw_active": [t for t in all_tasks if t["assignee"] == "claw" and t["status"] == "in_progress"],
        "due_soon": [t for t in all_tasks if t.get("due_at") and t["status"] != "done"][:20],
        "recent_done": [t for t in all_tasks if t["status"] == "done"][-10:],
        "projects": list_projects(conn),
    }


def worklog(conn: sqlite3.Connection, limit: int = 200) -> list[dict[str, Any]]:
    return rows_to_dicts(conn.execute(
        """
        SELECT e.*, t.task_key, t.title task_title, p.slug project_slug, p.name project_name
        FROM task_events e
        JOIN projects p ON p.id=e.project_id
        LEFT JOIN tasks t ON t.id=e.task_id
        ORDER BY e.created_at DESC, e.id DESC LIMIT ?
        """,
        (limit,),
    ).fetchall())
