# Analysis Reports

Reports live in this folder and follow the naming pattern `<type>_<NNN>.md`.

Use `scripts/analysis_reports.py` to create and manage reports:

- Create: `python scripts/analysis_reports.py new --type refactoring --title "Refactoring sweep"`
- Latest open: `python scripts/analysis_reports.py latest --status open`
- List tasks: `python scripts/analysis_reports.py tasks --file <path>`
- Mark done: `python scripts/analysis_reports.py check --file <path> --numbers 1,3`
- Close: `python scripts/analysis_reports.py close --file <path> --archive`

Reports should keep tasks as checkboxes under the `# Tasks` section.
