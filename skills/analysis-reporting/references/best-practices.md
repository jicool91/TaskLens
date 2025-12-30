# UX + Bot Logic Review Notes (Condensed)

Use these as a checklist when writing analysis reports.

## UX

- Start from user goals and journeys (personal vs group usage).
- Minimize user effort: short prompts, clear next steps, easy “back” or “cancel”.
- Communicate system status quickly (acknowledge actions, show progress or delays).
- Handle errors gracefully and offer recovery paths.
- Keep responses concise; chunk long content into steps.
- Make discovery easy: short command hints, buttons where possible.
- Avoid surprise behavior; be transparent about what the bot can do.

## Bot logic & reliability

- Validate permissions and chat type (private vs group) before actions.
- Ensure state transitions are explicit and reversible when possible.
- Use safe fallbacks when intent is unclear; avoid silent failures.
- Enforce quotas and paid features consistently, with clear messaging.
- Log key decisions and errors for support/debugging.
- Protect privacy: minimize data stored and avoid leaking user context in groups.

## Report quality

- Findings should map to specific tasks.
- Tasks should be atomic and testable.
- Highlight risks and dependencies.
