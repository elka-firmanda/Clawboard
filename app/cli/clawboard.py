from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

BASE_URL = os.getenv("CLAWBOARD_URL", "http://127.0.0.1:8791").rstrip("/")
API_TOKEN = os.getenv("CLAWBOARD_API_TOKEN", "")


def request(method: str, path: str, payload: dict | None = None):
    data = json.dumps(payload or {}).encode() if payload is not None else None
    req = urllib.request.Request(
        BASE_URL + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {API_TOKEN}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        print(exc.read().decode(), file=sys.stderr)
        raise SystemExit(exc.code)


def main():
    parser = argparse.ArgumentParser(prog="clawboard")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("projects")
    add = sub.add_parser("add")
    add.add_argument("project")
    add.add_argument("title")
    add.add_argument("--description", default="")
    add.add_argument("--assignee", default="claw")
    add.add_argument("--priority", default="normal")
    add.add_argument("--status", default="inbox")
    start = sub.add_parser("start"); start.add_argument("task_key")
    note = sub.add_parser("note"); note.add_argument("task_key"); note.add_argument("body")
    block = sub.add_parser("block"); block.add_argument("task_key"); block.add_argument("note")
    done = sub.add_parser("done"); done.add_argument("task_key"); done.add_argument("note", nargs="?", default="Done")
    evidence = sub.add_parser("evidence")
    evidence.add_argument("task_key"); evidence.add_argument("--type", default="note"); evidence.add_argument("--title", required=True); evidence.add_argument("--content", default=""); evidence.add_argument("--url", default=None); evidence.add_argument("--file-path", default=None)
    args = parser.parse_args()
    if not API_TOKEN:
        raise SystemExit("CLAWBOARD_API_TOKEN is required")
    if args.cmd == "projects":
        print(json.dumps(request("GET", "/api/projects"), indent=2))
    elif args.cmd == "add":
        print(json.dumps(request("POST", f"/api/projects/{args.project}/tasks", vars(args)), indent=2))
    elif args.cmd == "start":
        print(json.dumps(request("POST", f"/api/tasks/{args.task_key}/status", {"status": "in_progress", "note": "Claw started work"}), indent=2))
    elif args.cmd == "note":
        print(json.dumps(request("POST", f"/api/tasks/{args.task_key}/comments", {"body": args.body}), indent=2))
    elif args.cmd == "block":
        print(json.dumps(request("POST", f"/api/tasks/{args.task_key}/block", {"note": args.note}), indent=2))
    elif args.cmd == "done":
        print(json.dumps(request("POST", f"/api/tasks/{args.task_key}/done", {"note": args.note}), indent=2))
    elif args.cmd == "evidence":
        print(json.dumps(request("POST", f"/api/tasks/{args.task_key}/artifacts", {"artifact_type": args.type, "title": args.title, "content": args.content, "url": args.url, "file_path": args.file_path}), indent=2))


if __name__ == "__main__":
    main()
