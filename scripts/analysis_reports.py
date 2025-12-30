#!/usr/bin/env python3
"""Create and manage analysis report files in docs/analyses."""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sys
from pathlib import Path

TASK_RE = re.compile(r"^\s*- \[( |x|X)\]\s+(.*)$")
FRONTMATTER_BOUNDARY = "---"


def _today() -> str:
    return dt.date.today().isoformat()


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def _parse_frontmatter(text: str) -> tuple[dict[str, str], list[str]]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != FRONTMATTER_BOUNDARY:
        return {}, lines
    data: dict[str, str] = {}
    i = 1
    while i < len(lines) and lines[i].strip() != FRONTMATTER_BOUNDARY:
        line = lines[i]
        if ":" in line:
            key, value = line.split(":", 1)
            data[key.strip()] = value.strip()
        i += 1
    body = lines[i + 1 :] if i < len(lines) else []
    return data, body


def _update_frontmatter(text: str, updates: dict[str, str]) -> str:
    data, body = _parse_frontmatter(text)
    data.update(updates)
    fm_lines = [FRONTMATTER_BOUNDARY]
    for key, value in data.items():
        fm_lines.append(f"{key}: {value}")
    fm_lines.append(FRONTMATTER_BOUNDARY)
    return "\n".join(fm_lines + body) + "\n"


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _next_sequence(base_dir: Path, report_type: str) -> int:
    pattern = f"{report_type}_*.md"
    max_seq = 0
    for path in base_dir.glob(pattern):
        match = re.search(r"_(\d+)\.md$", path.name)
        if match:
            max_seq = max(max_seq, int(match.group(1)))
    return max_seq + 1


def _template(report_type: str, title: str) -> str:
    today = _today()
    return (
        "---\n"
        f"type: {report_type}\n"
        f"title: {title}\n"
        "status: open\n"
        f"created_at: {today}\n"
        f"updated_at: {today}\n"
        "---\n\n"
        "# Summary\n"
        "- Goals: \n"
        "- Scope: \n"
        "- Risks: \n\n"
        "# UX Analysis (personal + group bot)\n"
        "- User goals & journeys:\n"
        "- Onboarding & command discovery:\n"
        "- Error handling & recovery:\n"
        "- Context retention & privacy:\n"
        "- Response latency & pacing:\n\n"
        "# Bot Logic & Reliability\n"
        "- State handling:\n"
        "- Permissions & group limits:\n"
        "- Payments & quota enforcement:\n"
        "- Logging & observability:\n"
        "- Failure modes / fallbacks:\n\n"
        "# Tasks\n"
        "Use task IDs like [T1], [T2] so approvals can reference them.\n"
        "- [ ] [T1] \n"
        "- [ ] [T2] \n\n"
        "# Decisions\n"
        "- Approved: \n"
        "- Deferred: \n\n"
        "# Status\n"
        "- Owner: \n"
        "- Reviewers: \n"
    )


def cmd_new(args: argparse.Namespace) -> int:
    base_dir = Path(args.dir)
    _ensure_dir(base_dir)
    seq = _next_sequence(base_dir, args.type)
    filename = f"{args.type}_{seq:03d}.md"
    path = base_dir / filename
    if path.exists():
        print(f"error: {path} already exists", file=sys.stderr)
        return 1
    content = _template(args.type, args.title)
    _write_text(path, content)
    print(path)
    return 0


def _is_open(path: Path) -> bool:
    text = _read_text(path)
    data, _ = _parse_frontmatter(text)
    return data.get("status", "open").lower() == "open"


def _created_at(path: Path) -> str:
    text = _read_text(path)
    data, _ = _parse_frontmatter(text)
    return data.get("created_at", "")


def cmd_latest(args: argparse.Namespace) -> int:
    base_dir = Path(args.dir)
    if not base_dir.exists():
        print("", end="")
        return 1
    candidates = []
    for path in base_dir.glob("*.md"):
        if args.type and not path.name.startswith(f"{args.type}_"):
            continue
        if args.status == "open" and not _is_open(path):
            continue
        candidates.append(path)
    if not candidates:
        print("", end="")
        return 1
    candidates.sort(key=lambda p: (_created_at(p), p.name))
    print(candidates[-1])
    return 0


def _extract_tasks(lines: list[str]) -> list[dict[str, object]]:
    tasks = []
    for idx, line in enumerate(lines, start=1):
        match = TASK_RE.match(line)
        if match:
            done = match.group(1).lower() == "x"
            text = match.group(2).strip()
            tasks.append({"index": len(tasks) + 1, "done": done, "text": text, "line": idx})
    return tasks


def cmd_tasks(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if not path.exists():
        print(f"error: {path} not found", file=sys.stderr)
        return 1
    lines = _read_text(path).splitlines()
    tasks = _extract_tasks(lines)
    if args.status == "open":
        tasks = [t for t in tasks if not t["done"]]
    for task in tasks:
        mark = "x" if task["done"] else " "
        print(f"{task['index']}) [{mark}] {task['text']}")
    return 0


def _update_tasks(path: Path, numbers: set[int], done: bool) -> int:
    lines = _read_text(path).splitlines()
    tasks = _extract_tasks(lines)
    if not tasks:
        print("error: no tasks found", file=sys.stderr)
        return 1
    target_indices = {t["index"]: t for t in tasks}
    for number in numbers:
        if number not in target_indices:
            print(f"error: task {number} not found", file=sys.stderr)
            return 1
    for number in numbers:
        task = target_indices[number]
        line_idx = task["line"] - 1
        if done:
            lines[line_idx] = TASK_RE.sub(lambda m: f"- [x] {m.group(2).strip()}", lines[line_idx])
        else:
            lines[line_idx] = TASK_RE.sub(lambda m: f"- [ ] {m.group(2).strip()}", lines[line_idx])
    updated_text = "\n".join(lines) + "\n"
    updated_text = _update_frontmatter(updated_text, {"updated_at": _today()})
    _write_text(path, updated_text)
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    path = Path(args.file)
    numbers = {int(n) for n in args.numbers.split(",") if n.strip()}
    return _update_tasks(path, numbers, True)


def cmd_uncheck(args: argparse.Namespace) -> int:
    path = Path(args.file)
    numbers = {int(n) for n in args.numbers.split(",") if n.strip()}
    return _update_tasks(path, numbers, False)


def cmd_status(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if not path.exists():
        print(f"error: {path} not found", file=sys.stderr)
        return 1
    text = _read_text(path)
    updated = _update_frontmatter(text, {"status": args.status, "updated_at": _today()})
    _write_text(path, updated)
    return 0


def cmd_close(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if not path.exists():
        print(f"error: {path} not found", file=sys.stderr)
        return 1
    text = _read_text(path)
    updated = _update_frontmatter(text, {"status": "closed", "updated_at": _today()})
    _write_text(path, updated)

    if args.delete:
        path.unlink()
        return 0

    if args.archive:
        archive_dir = Path(args.archive_dir)
        _ensure_dir(archive_dir)
        target = archive_dir / path.name
        path.replace(target)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage analysis reports in docs/analyses")
    parser.add_argument("--dir", default="docs/analyses", help="Base directory for reports")
    subparsers = parser.add_subparsers(dest="command", required=True)

    new_parser = subparsers.add_parser("new", help="Create a new report")
    new_parser.add_argument("--type", required=True, help="Report type, e.g. refactoring")
    new_parser.add_argument("--title", required=True, help="Report title")
    new_parser.set_defaults(func=cmd_new)

    latest_parser = subparsers.add_parser("latest", help="Print latest report path")
    latest_parser.add_argument("--status", default="open", choices=["open", "any"], help="Filter by status")
    latest_parser.add_argument("--type", help="Filter by report type")
    latest_parser.set_defaults(func=cmd_latest)

    tasks_parser = subparsers.add_parser("tasks", help="List tasks in a report")
    tasks_parser.add_argument("--file", required=True, help="Report file path")
    tasks_parser.add_argument("--status", default="all", choices=["all", "open"], help="Filter tasks")
    tasks_parser.set_defaults(func=cmd_tasks)

    check_parser = subparsers.add_parser("check", help="Mark tasks as done")
    check_parser.add_argument("--file", required=True, help="Report file path")
    check_parser.add_argument("--numbers", required=True, help="Comma-separated task numbers")
    check_parser.set_defaults(func=cmd_check)

    uncheck_parser = subparsers.add_parser("uncheck", help="Mark tasks as not done")
    uncheck_parser.add_argument("--file", required=True, help="Report file path")
    uncheck_parser.add_argument("--numbers", required=True, help="Comma-separated task numbers")
    uncheck_parser.set_defaults(func=cmd_uncheck)

    status_parser = subparsers.add_parser("status", help="Set report status")
    status_parser.add_argument("--file", required=True, help="Report file path")
    status_parser.add_argument("--status", required=True, choices=["open", "closed"], help="New status")
    status_parser.set_defaults(func=cmd_status)

    close_parser = subparsers.add_parser("close", help="Close a report")
    close_parser.add_argument("--file", required=True, help="Report file path")
    close_parser.add_argument("--archive", action="store_true", help="Move to archive directory")
    close_parser.add_argument("--archive-dir", default="docs/analyses/closed", help="Archive directory")
    close_parser.add_argument("--delete", action="store_true", help="Delete the report after closing")
    close_parser.set_defaults(func=cmd_close)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
