from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Form, Header, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .auth import SESSION_COOKIE, create_session, read_session, require_api_token, verify_password
from .config import get_settings
from .db import db_conn, init_db
from . import services as svc

settings = get_settings()
init_db(settings.db_path)
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Clawboard", version="0.1.0")
BASE_DIR = Path(__file__).parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
templates.env.globals.update(status_labels=svc.STATUS_LABELS, statuses=svc.STATUSES, project_colors=svc.PROJECT_COLORS, assignees=svc.ASSIGNEES)
templates.env.filters["person_label"] = svc.person_label
templates.env.filters["humanize_text"] = svc.humanize_text


def current_user(request: Request) -> str | None:
    return read_session(request.cookies.get(SESSION_COOKIE), settings.secret_key)


def require_user(request: Request) -> str:
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401)
    return user


def require_api_or_user(request: Request, authorization: str | None = Header(default=None)) -> str:
    if require_api_token(authorization, settings.api_token):
        return "claw"
    user = current_user(request)
    if user:
        return user
    raise HTTPException(status_code=401, detail="authentication required")


def render(request: Request, template: str, context: dict[str, Any]) -> HTMLResponse:
    user = current_user(request)
    with db_conn(settings.db_path) as conn:
        projects = svc.list_projects(conn)
    base = {"request": request, "user": user, "projects_nav": projects}
    base.update(context)
    return templates.TemplateResponse(template, base)


@app.get("/healthz")
def healthz():
    return {"ok": True, "app": "clawboard"}


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, next: str = "/"):
    if current_user(request):
        return RedirectResponse(next, status_code=303)
    return templates.TemplateResponse("login.html", {"request": request, "next": next, "error": ""})


@app.post("/login")
def login(request: Request, username: str = Form(...), password: str = Form(...), next: str = Form(default="/")):
    if username != settings.username or not verify_password(password, settings.password_hash):
        return templates.TemplateResponse("login.html", {"request": request, "next": next, "error": "Invalid username or password"}, status_code=401)
    session = create_session(username, settings.secret_key)
    redirect = RedirectResponse(next or "/", status_code=303)
    redirect.set_cookie(SESSION_COOKIE, session, httponly=True, samesite="lax", max_age=60 * 60 * 24 * 14)
    return redirect


@app.post("/logout")
def logout():
    redirect = RedirectResponse("/login", status_code=303)
    redirect.delete_cookie(SESSION_COOKIE)
    return redirect


@app.middleware("http")
async def auth_gate(request: Request, call_next):
    public = request.url.path.startswith("/static") or request.url.path in ("/login", "/healthz")
    api = request.url.path.startswith("/api")
    if not public and not api and not current_user(request):
        return RedirectResponse(f"/login?next={request.url.path}", status_code=303)
    return await call_next(request)


@app.get("/", response_class=HTMLResponse)
def cockpit_page(request: Request):
    require_user(request)
    with db_conn(settings.db_path) as conn:
        data = svc.cockpit(conn)
        log = svc.worklog(conn, 20)
    return render(request, "cockpit.html", {"cockpit": data, "worklog": log, "title": "Cockpit"})


@app.get("/projects", response_class=HTMLResponse)
def projects_page(request: Request):
    require_user(request)
    with db_conn(settings.db_path) as conn:
        projects = svc.list_projects(conn, include_archived=True)
    return render(request, "projects.html", {"projects": projects, "title": "Projects"})


@app.get("/p/{slug}", response_class=HTMLResponse)
def project_board(request: Request, slug: str):
    require_user(request)
    with db_conn(settings.db_path) as conn:
        project = svc.get_project(conn, slug)
        if not project:
            raise HTTPException(404)
        tasks = svc.list_tasks(conn, slug)
    by_status = {s: [] for s in svc.STATUSES}
    for task in tasks:
        by_status.setdefault(task["status"], []).append(task)
    return render(request, "project_board.html", {"project": project, "by_status": by_status, "title": project["name"]})


@app.get("/tasks/{task_key}", response_class=HTMLResponse)
def task_detail(request: Request, task_key: str):
    require_user(request)
    with db_conn(settings.db_path) as conn:
        task = svc.get_task(conn, task_key)
        if not task:
            raise HTTPException(404)
    return render(request, "task_detail.html", {"task": task, "title": task["task_key"]})


@app.get("/worklog", response_class=HTMLResponse)
def worklog_page(request: Request):
    require_user(request)
    with db_conn(settings.db_path) as conn:
        log = svc.worklog(conn, 300)
    return render(request, "worklog.html", {"worklog": log, "title": "Worklog"})


@app.post("/web/projects")
def web_create_project(request: Request, slug: str = Form(...), key_prefix: str = Form(...), name: str = Form(...), description: str = Form(default=""), color: str = Form(default="amber")):
    require_user(request)
    with db_conn(settings.db_path) as conn:
        project = svc.create_project(conn, {"slug": slug, "key_prefix": key_prefix, "name": name, "description": description, "color": color})
    return RedirectResponse(f"/p/{project['slug']}", status_code=303)


@app.post("/web/projects/{slug}/settings")
def web_update_project(request: Request, slug: str, name: str = Form(...), description: str = Form(default=""), color: str = Form(default="amber")):
    user = require_user(request)
    with db_conn(settings.db_path) as conn:
        project = svc.update_project(conn, slug, {"name": name, "description": description, "color": color}, actor=user)
    return RedirectResponse(f"/p/{project['slug']}", status_code=303)


@app.post("/web/projects/{slug}/archive")
def web_archive_project(request: Request, slug: str):
    user = require_user(request)
    with db_conn(settings.db_path) as conn:
        svc.set_project_status(conn, slug, "archived", actor=user)
    return RedirectResponse("/projects", status_code=303)


@app.post("/web/projects/{slug}/restore")
def web_restore_project(request: Request, slug: str):
    user = require_user(request)
    with db_conn(settings.db_path) as conn:
        svc.set_project_status(conn, slug, "active", actor=user)
    return RedirectResponse("/projects", status_code=303)


@app.post("/web/projects/{slug}/tasks")
def web_create_task(request: Request, slug: str, title: str = Form(...), description: str = Form(default=""), priority: str = Form(default="normal"), assignee: str = Form(default="shared"), status: str = Form(default="inbox"), acceptance_criteria: str = Form(default="")):
    user = require_user(request)
    with db_conn(settings.db_path) as conn:
        svc.create_task(conn, slug, {"title": title, "description": description, "priority": priority, "assignee": assignee, "status": status, "acceptance_criteria": acceptance_criteria}, actor=user)
    return RedirectResponse(f"/p/{slug}", status_code=303)


@app.post("/web/tasks/{task_key}/edit")
def web_update_task(request: Request, task_key: str, title: str = Form(...), description: str = Form(default=""), priority: str = Form(default="normal"), assignee: str = Form(default="shared"), status: str = Form(default="inbox"), acceptance_criteria: str = Form(default=""), redirect_to: str = Form(default="board")):
    user = require_user(request)
    with db_conn(settings.db_path) as conn:
        task = svc.get_task(conn, task_key)
        if not task:
            raise HTTPException(404)
        if task["status"] not in {"inbox", "ready"}:
            raise HTTPException(status_code=403, detail="Tasks can only be edited while in Inbox or Ready")
        svc.update_task(conn, task_key, {"title": title, "description": description, "priority": priority, "assignee": assignee, "acceptance_criteria": acceptance_criteria}, actor=user)
        if status in {"inbox", "ready"} and status != task["status"]:
            svc.set_status(conn, task_key, status, actor=user, note=f"Edited task status to {status}")
    if redirect_to == "detail":
        return RedirectResponse(f"/tasks/{task_key}", status_code=303)
    return RedirectResponse(f"/p/{task['project_slug']}", status_code=303)


@app.post("/web/tasks/{task_key}/status")
def web_set_task_status(request: Request, task_key: str, status: str = Form(...), note: str = Form(default="")):
    user = require_user(request)
    with db_conn(settings.db_path) as conn:
        task = svc.set_status(conn, task_key, status, actor=user, note=note)
    return RedirectResponse(f"/tasks/{task['task_key']}", status_code=303)


@app.post("/web/tasks/{task_key}/comment")
def web_comment(request: Request, task_key: str, body: str = Form(...)):
    user = require_user(request)
    with db_conn(settings.db_path) as conn:
        svc.add_comment(conn, task_key, body, actor=user)
    return RedirectResponse(f"/tasks/{task_key}", status_code=303)


@app.post("/web/tasks/{task_key}/artifact")
def web_artifact(request: Request, task_key: str, artifact_type: str = Form(default="note"), title: str = Form(...), content: str = Form(default=""), url: str = Form(default=""), file_path: str = Form(default="")):
    user = require_user(request)
    with db_conn(settings.db_path) as conn:
        svc.add_artifact(conn, task_key, {"artifact_type": artifact_type, "title": title, "content": content, "url": url or None, "file_path": file_path or None}, actor=user)
    return RedirectResponse(f"/tasks/{task_key}", status_code=303)


@app.get("/api/projects")
def api_projects(request: Request, actor: str = Depends(require_api_or_user)):
    with db_conn(settings.db_path) as conn:
        return svc.list_projects(conn)


@app.post("/api/projects")
async def api_create_project(request: Request, actor: str = Depends(require_api_or_user)):
    payload = await request.json()
    with db_conn(settings.db_path) as conn:
        return svc.create_project(conn, payload)


@app.post("/api/projects/reorder")
async def api_reorder_projects(request: Request, actor: str = Depends(require_api_or_user)):
    payload = await request.json()
    with db_conn(settings.db_path) as conn:
        try:
            return svc.reorder_projects(conn, payload.get("slugs", []), actor=payload.get("actor", actor))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.patch("/api/projects/{slug}")
async def api_update_project(slug: str, request: Request, actor: str = Depends(require_api_or_user)):
    payload = await request.json()
    with db_conn(settings.db_path) as conn:
        return svc.update_project(conn, slug, payload, actor=payload.get("actor", actor))


@app.post("/api/projects/{slug}/archive")
def api_archive_project(slug: str, request: Request, actor: str = Depends(require_api_or_user)):
    with db_conn(settings.db_path) as conn:
        return svc.set_project_status(conn, slug, "archived", actor=actor)


@app.post("/api/projects/{slug}/restore")
def api_restore_project(slug: str, request: Request, actor: str = Depends(require_api_or_user)):
    with db_conn(settings.db_path) as conn:
        return svc.set_project_status(conn, slug, "active", actor=actor)


@app.get("/api/tasks")
def api_tasks(
    request: Request,
    project: str | None = None,
    status: str | None = None,
    assignee: str | None = None,
    actor: str = Depends(require_api_or_user),
):
    with db_conn(settings.db_path) as conn:
        tasks = svc.list_tasks(conn, project)
    if status:
        tasks = [task for task in tasks if task.get("status") == status]
    if assignee:
        normalized_assignee = svc.normalize_person(assignee)
        tasks = [task for task in tasks if svc.normalize_person(task.get("assignee")) == normalized_assignee]
    return tasks


@app.get("/api/projects/{slug}/tasks")
def api_project_tasks(slug: str, request: Request, actor: str = Depends(require_api_or_user)):
    with db_conn(settings.db_path) as conn:
        return svc.list_tasks(conn, slug)


@app.post("/api/projects/{slug}/tasks")
async def api_create_task(slug: str, request: Request, actor: str = Depends(require_api_or_user)):
    payload = await request.json()
    with db_conn(settings.db_path) as conn:
        return svc.create_task(conn, slug, payload, actor=actor)


@app.get("/api/tasks/{task_key}")
def api_get_task(task_key: str, request: Request, actor: str = Depends(require_api_or_user)):
    with db_conn(settings.db_path) as conn:
        task = svc.get_task(conn, task_key)
        if not task:
            raise HTTPException(404)
        return task


@app.patch("/api/tasks/{task_key}")
async def api_update_task(task_key: str, request: Request, actor: str = Depends(require_api_or_user)):
    payload = await request.json()
    with db_conn(settings.db_path) as conn:
        return svc.update_task(conn, task_key, payload, actor=actor)


@app.post("/api/tasks/{task_key}/status")
async def api_task_status(task_key: str, request: Request, actor: str = Depends(require_api_or_user)):
    payload = await request.json()
    with db_conn(settings.db_path) as conn:
        return svc.set_status(conn, task_key, payload.get("status", "ready"), actor=payload.get("actor", actor), note=payload.get("note", ""))


@app.post("/api/tasks/{task_key}/comments")
async def api_comment(task_key: str, request: Request, actor: str = Depends(require_api_or_user)):
    payload = await request.json()
    with db_conn(settings.db_path) as conn:
        svc.add_comment(conn, task_key, payload.get("body", ""), actor=payload.get("actor", actor))
        return {"ok": True}


@app.post("/api/tasks/{task_key}/artifacts")
async def api_artifact(task_key: str, request: Request, actor: str = Depends(require_api_or_user)):
    payload = await request.json()
    with db_conn(settings.db_path) as conn:
        return svc.add_artifact(conn, task_key, payload, actor=payload.get("actor", actor))


@app.post("/api/tasks/{task_key}/done")
async def api_done(task_key: str, request: Request, actor: str = Depends(require_api_or_user)):
    payload = await request.json()
    with db_conn(settings.db_path) as conn:
        return svc.set_status(conn, task_key, "done", actor=payload.get("actor", actor), note=payload.get("note", "Done"))


@app.post("/api/tasks/{task_key}/block")
async def api_block(task_key: str, request: Request, actor: str = Depends(require_api_or_user)):
    payload = await request.json()
    with db_conn(settings.db_path) as conn:
        return svc.set_status(conn, task_key, "blocked", actor=payload.get("actor", actor), note=payload.get("note", "Blocked"))


@app.get("/api/cockpit")
def api_cockpit(request: Request, actor: str = Depends(require_api_or_user)):
    with db_conn(settings.db_path) as conn:
        return svc.cockpit(conn)


@app.get("/api/worklog")
def api_worklog(request: Request, actor: str = Depends(require_api_or_user)):
    with db_conn(settings.db_path) as conn:
        return svc.worklog(conn)
