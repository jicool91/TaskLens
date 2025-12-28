# Operations

## Local run
- `python main.py`

## Docker (dev)
- `docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build`

## Docker (prod-like)
- `docker compose -f docker-compose.yml up --build`

## Migrations
- Postgres SQL scripts: `migrations/`
- SQLite → Postgres: `python migrate_sqlite_to_postgres.py` (run inside bot container recommended)

## Logs
- Container logs: `docker logs -f ai_assistant_bot-bot-1`
- Bot logs: `logs/bot.log` (если включена ротация)

## Diagnostics
- Проверка модели Gemini: `python check_models.py`
- Снимок БД в JSON: `python print_db_as_json.py`
