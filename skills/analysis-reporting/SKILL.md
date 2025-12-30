---
name: analysis-reporting
description: Create and execute analysis reports for Telegram bots (UX and logic), refactoring audits, or reliability reviews. Use when the user asks to analyze UX, bot logic, flows, or to turn findings into actionable tasks, and when asked to pick the latest open report and execute approved tasks.
---

# Analysis Reporting

## Overview

Create structured analysis reports in `docs/analyses/`, turn findings into task checklists, and drive an approval → execution → closure workflow.

## Workflow

### 1) Create a report

- Use `python scripts/analysis_reports.py new --type <type> --title "<title>"` to create a report file.
- Fill in the report sections, focusing on: UX analysis, bot logic/reliability, findings, and tasks.
- Keep tasks atomic, testable, and written as checkboxes under `# Tasks`.

### 2) Collect approvals

- Find the latest open report: `python scripts/analysis_reports.py latest --status open [--type <type>]`.
- List tasks for approval: `python scripts/analysis_reports.py tasks --file <path>`.
- Ask the user to approve by number (e.g., “1 yes, 2 no, 3 yes”).
- Only execute approved tasks; defer or leave others unchecked.

### 3) Execute tasks

- Apply changes for the approved tasks.
- Update the report as tasks are completed (`python scripts/analysis_reports.py check --file <path> --numbers 1,3`).
- If a task is declined, document it in `# Decisions` and leave it unchecked.

### 4) Close or archive

- When all approved tasks are done, close the report:
  - Close: `python scripts/analysis_reports.py close --file <path>`
  - Close + archive: `python scripts/analysis_reports.py close --file <path> --archive`
  - Close + delete: `python scripts/analysis_reports.py close --file <path> --delete`

### 5) Run/verify and commit (only with user confirmation)

- If the user requests it, run the app (`python main.py`) or tests, and summarize results.
- Only commit if the repo is a git repo and the user explicitly asks; otherwise report that no commit was made.

## Reference material

- For UX + bot-logic analysis criteria, read `references/best-practices.md`.
- The report template is produced by `scripts/analysis_reports.py`.
