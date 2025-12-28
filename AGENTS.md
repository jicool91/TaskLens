# Repository Guidelines

## Project Structure & Module Organization
- `main.py` is the entry point for the Telegram bot (aiogram handlers, Gemini calls, payments).
- `database.py` owns SQLite access and user/statistics helpers; the DB file is `bot_database.db`.
- `services/` contains modular logic for AI integration, context storage, limits, payments, and admin stats.
- `handlers/` contains Telegram command/callback handlers split by domain (user/group/admin/payments).
- `utils/` contains shared helpers (text sanitization, structured logging).
- `check_models.py` validates the configured Gemini model; `print_db_as_json.py` dumps DB tables.
- `logs/` holds rotating log files (for example `logs/bot.log`).
- Environment templates live in `.env.example` and `env.example`; use `.env` locally.
- `venv/` is a local virtualenv; do not rely on it for repo configuration.
- Docker files are `Dockerfile`, `docker-compose.yml`, and `docker-compose.dev.yml`.

## Build, Test, and Development Commands
- Create/activate venv and install deps:
  - `python -m venv venv`
  - `source venv/bin/activate`
  - `pip install -r requirements.txt`
- Run the bot locally: `python main.py`.
- Verify Gemini model access: `python check_models.py` (requires `GEMINI_API_KEY`).
- Inspect DB contents: `python print_db_as_json.py`.
- Docker dev (bot + Redis, live code): `docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build`.
- Docker prod-like (no bind mount): `docker compose -f docker-compose.yml up --build`.
- Admin metrics: `/admin_stats` shows user totals, token costs, and total logged group messages.
- Tests: `venv/bin/python -m unittest discover -s tests`.

## Coding Style & Naming Conventions
- Python 3.12+ syntax, 4‑space indentation, keep functions small and focused.
- Use descriptive snake_case for functions/variables (`update_token_usage`).
- Constants are ALL_CAPS at module scope (`FREE_TIER_LIMIT`).
- Prefer logging over print statements; logs should go through the configured logger.

## Testing Guidelines
- No automated test suite is present yet.
- If you add tests, place them under `tests/` and name files `test_*.py`.
- Keep tests deterministic and isolate DB access (use a temporary SQLite file).

## Commit & Pull Request Guidelines
- This directory is not a Git repo, so no commit conventions are visible.
- Suggested commit format: short imperative subject (for example `Add premium status checks`).
- PRs should describe the user-facing change, include relevant logs or screenshots, and note any new env vars.

## Security & Configuration Tips
- Required secrets: `TELEGRAM_BOT_TOKEN`, `GEMINI_API_KEY`, `CRYPTO_PAY_TOKEN` in `.env`.
- Optional: `DB_PATH` to override SQLite location (Docker uses `/app/data/bot_database.db`).
- Optional: `LOG_SUCCESS` and `LOG_SUCCESS_SAMPLE_RATE` to control success-response logging volume.
- Optional: `REDIS_URL` and `CONTEXT_TTL_SECONDS` to control context storage.
- Never commit `.env` or `bot_database.db`; treat them as local state.
- If changing database schema, update `database.py` and document migration steps.
