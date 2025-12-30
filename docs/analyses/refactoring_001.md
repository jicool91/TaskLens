---
type: refactoring
title: Refactoring analysis
status: open
created_at: 2025-12-30
updated_at: 2025-12-30
---

# Summary
- Goals: reduce duplicated allowance + subscription handling, clarify provider selection, clean up dead code paths.
- Scope: request flow (user/group handlers), limits + subscription checks, main startup wiring/logging.
- Risks: refactor may change quota enforcement, group-plan routing, or payment state transitions.

# UX Analysis (personal + group bot)
- User goals & journeys: private chat is primary Q&A; group flow relies on /ask + reply; ensure both have consistent limits + messaging.
- Onboarding & command discovery: menus cover core commands; group asks still require a bot reply prompt → risk of missed hints in busy chats.
- Error handling & recovery: AI unavailable + empty response are handled; retry guidance is minimal; add clearer “try again/upgrade” path.
- Context retention & privacy: group context uses last N logged messages; clarify that only recent messages are used and skip bot messages.
- Response latency & pacing: placeholder message helps; no progress updates beyond the placeholder, so long streams can feel stuck.

# Bot Logic & Reliability
- State handling: FSM expiry clears on interaction; active state blocks responses without recovery hint in groups.
- Permissions & group limits: group plan check happens in /ask flow, but reply-to-ask flow uses user limits only.
- Payments & quota enforcement: paid limits do not appear to check subscription expiry when enforcing user limits.
- Logging & observability: logging is broad; AI success logs include provider + cost; stray duplicate init suggests drift.
- Failure modes / fallbacks: OpenRouter free-model exhaustion path is explicit; generic errors return a single fallback message.

# Findings
- [x] [F1] (severity: high) Expired paid subscriptions still receive paid limits because allowance checks ignore `subscribed_until` for users. (`services/limits.py`)
- [x] [F2] (severity: high) Group-plan subscriptions are ignored in reply-to-ask flow; `check_allowance` is called without `chat_id`, so group limits never apply for those replies. (`handlers/user.py`)
- [x] [F3] (severity: low) `main.py` ends with a duplicate `stats_store` assignment outside `__main__`, which is dead/confusing and risks drift. (`main.py`)

# Tasks
Use task IDs like [T1], [T2] so approvals can reference them.
- [ ] [T1] Enforce subscription expiry in user allowance checks (treat expired paid users as free for limits and status).
- [ ] [T2] Pass `chat_id` into `check_allowance` for reply-to-ask group flow to honor active group plans.
- [ ] [T3] Remove the stray `stats_store = ModelStatsStore(...)` line at the end of `main.py`.

# Decisions
- Approved: 
- Deferred: 

# Status
- Owner: 
- Reviewers: 
