# Session Summary

## Scope of Work Completed
- Dockerized the app with Redis + Postgres services.
- Added Redis-backed context storage with summary when history truncates.
- Refactored code into services, handlers, and utilities with shared message/keyboard helpers.
- Added OpenRouter integration with free-model pool and Gemini fallback for paid.
- Added model stats in Redis and daily reset for routing decisions.
- Added free/paid token accounting and cost tracking.
- Split limits by chat scope (private vs group) + bonus requests per day.
- Implemented payment idempotency + payment status tracking with TTL.
- Migrated SQLite → Postgres (script + verified counts).
- Added SQL migrations folder for Postgres.
- Added structured logging of AI success and provider failures.

## Key Architecture
- Handlers: `handlers/user.py`, `handlers/group.py`, `handlers/payments.py`, `handlers/admin.py`, `handlers/response.py`.
- Services: `services/ai.py`, `services/openrouter.py`, `services/ai_router.py`, `services/context.py`, `services/limits.py`, `services/payments.py`, `services/model_stats.py`.
- Utilities: `utils/text.py`, `utils/messages.py`, `utils/keyboards.py`, `utils/logging_utils.py`.
- Entry: `main.py` wires dependencies and starts polling.

## Database & Storage
- Postgres is primary DB; SQLite retained for local/dev and migration.
- New tables/fields:
  - `processed_payments` for idempotency.
  - `payment_statuses` for pending/paid/expired.
  - `users`: scoped request counters for private/group.
  - `daily_stats`: paid/free token breakdown and paid cost.
- Redis used for FSM, context cache, model stats.

## Logging
- JSON success logs with sampling.
- Detailed OpenRouter errors (reason + attempts).
- Warnings when user hits limits.

## Docker & Runtime
- Compose services: bot + redis + postgres.
- Healthchecks for bot and redis.
- Dev compose supports live mounts.

## Tests
- Added baseline unit tests (context, limits, AI, sanitization, payments).
- Run: `venv/bin/python -m unittest discover -s tests`

## Current Status
- Bot runs with Postgres/Redis, hybrid LLM routing, paid/free accounting.
- Commands and admin menu working.
- Daily stats split by paid/free models.

## Latest Changes
- Перестроен flow подписок: Standard → PRO → пакеты (апсейл по лимиту).
- Обновлены лимиты: free 10 / standard 30 / pro 60 / group 150.
- Групповые тарифы доступны в группах, персональные — в личке.
- Добавлены бейджи тарифов (Тест/Рекомендуем/Выгодно/Быстро/Максимум).
- Рефералка: `/invite`, бонус за оплату приглашенного пользователя.
- Админ‑статистика: выручка (Stars/USDT), ARPU/ARPPU, cost/request.
- Добавлен режим цели помощника (goal_mode) для пользователей; при старте бот сам добавит колонку в БД.
