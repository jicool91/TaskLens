# Architecture

## High-level flow
1) Telegram update приходит в `main.py`.
2) Aiogram маршрутизирует в нужный handler.
3) Handler проверяет лимиты/контекст, вызывает `generate_and_send_reply`.
4) `generate_and_send_reply` вызывает LLM сервис, считает usage, пишет статистику и сохраняет контекст.

## Handlers
- `handlers/user.py` — личка, /status, /reset, /subscribe, бонусы.
- `handlers/group.py` — /ask и /translate в группах.
- `handlers/payments.py` — оплата (CryptoBot, Stars).
- `handlers/admin.py` — админ‑команды.
- `handlers/response.py` — единая логика общения с LLM.

## Services
- `services/ai.py` — Gemini клиент и расчет стоимости.
- `services/openrouter.py` — OpenRouter клиент + роутинг по бесплатным моделям.
- `services/ai_router.py` — Free‑then‑Paid стратегия.
- `services/limits.py` — лимиты и бонусы.
- `services/context.py` — контекст диалога.
- `services/model_stats.py` — метрики моделей (latency/успех).
- `services/payments.py` — платежи, idempotency, статусы.
- `services/repository.py` — обертка над DB.

## Storage
- PostgreSQL: пользователи, статистика токенов, сообщения групп, платежи.
- Redis: FSM, контекст, модельные метрики.

## LLM routing
- Free users: OpenRouter free pool → fallback по статистике/успехам.
- Paid users: Gemini (или OpenRouter paid в будущем).

## Limits
- Раздельные лимиты для лички и групп.
- Бонус +N запросов в день.
