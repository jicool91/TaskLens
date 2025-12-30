# Configuration

## Required
- `TELEGRAM_BOT_TOKEN`
- `GEMINI_API_KEY`
- `CRYPTO_PAY_TOKEN`
- `YOOKASSA_PROVIDER_TOKEN` (для оплат через Telegram/ЮKassa)

## Optional
- `OPENROUTER_API_KEY`
- `OPENROUTER_BASE_URL` (default: `https://openrouter.ai/api/v1`)
- `OPENROUTER_MODEL`
- `OPENROUTER_FREE_MODEL`
- `OPENROUTER_FREE_MODELS` (comma separated)
- `OPENROUTER_HTTP_REFERER`
- `OPENROUTER_APP_TITLE`
- `OPENROUTER_AUTO_UPDATE_FREE_MODELS` (true/false)
- `OPENROUTER_FREE_MODELS_REFRESH_SECONDS`
- `LLM_PROVIDER` (`gemini`, `openrouter`, `hybrid`)
- `FREE_TIER_LIMIT` / `PAID_TIER_LIMIT` (via `config.py` defaults)
- `BONUS_REQUESTS`
- `REFERRAL_BONUS_REQUESTS` (бонус за приглашенного пользователя)
- `ADMIN_ID`
- `REDIS_URL`
- `CONTEXT_TTL_SECONDS`
- `FSM_STATE_TTL_SECONDS`
- `DB_PATH`
- `DATABASE_URL` (Postgres)
- `PG_POOL_MIN`, `PG_POOL_MAX`
- `STAR_RUB_RATE` (курс Stars к рублю, по умолчанию 2.09)

## Notes
- Если `DATABASE_URL` задан, используется Postgres.
- Для гибридного режима нужны оба ключа: Gemini + OpenRouter.
