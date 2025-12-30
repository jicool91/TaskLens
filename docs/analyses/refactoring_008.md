---
type: refactoring
title: Refactoring analysis
status: open
created_at: 2025-12-30
updated_at: 2025-12-30
---

# Summary
- Goals: выявить новые узкие места в хранении контекста и данных, улучшить наблюдаемость и здоровье сервиса, снизить риск неконтролируемого роста БД.
- Scope: `context_store.py`, `utils/context_format.py`, `database.py`, `main.py`, `healthcheck.py`, `services/metrics.py`, `utils/logging_utils.py`.
- Risks: рост объёма данных, деградация качества контекста, ложное ощущение “здорового” сервиса при сетевых сбоях.

# UX Analysis (personal + group bot)
- User goals & journeys: быстрые ответы в личке и релевантные ответы в группе с учетом контекста.
- Onboarding & command discovery: меню команд + /invite, но в группе поведение “молча игнорирует” вне reply‑to‑ask.
- Error handling & recovery: сообщение об ошибке должно давать ясное действие (повторить/подождать), а не сброс.
- Context retention & privacy: контекст живет в Redis/памяти, групповой контекст берется из логов БД и форматируется.
- Response latency & pacing: стриминг + чанкинг, но качество ответа зависит от полноты контекста.

# Bot Logic & Reliability
- State handling: FSM + TTL; контекст отдельно от FSM.
- Permissions & group limits: раздельные лимиты лички/групп; групповая подписка действует на chat_id.
- Payments & quota enforcement: Stars/CryptoPay, статусы в БД, топапы как extra_requests.
- Logging & observability: есть логирование успехов и ошибок, но healthcheck проверяет только Redis.
- Failure modes / fallbacks: OpenRouter fallback и Redis‑fallback в память, но сетевые сбои Telegram не отражаются в healthcheck.

# Findings
- `ContextStore` накапливает summary без явного общего лимита, что может раздувать память/Redis и ухудшать качество prompt.
- Логи групповых сообщений (`group_messages`) растут без ретенции; нет фоновой очистки или архивации.
- Healthcheck сервиса не проверяет доступность Telegram API/LLM, поэтому контейнер может считаться “healthy” при фактическом простое.

# Tasks
Use task IDs like [T1], [T2] so approvals can reference them.
- [x] [T1] Ограничить рост контекстного summary: в `context_store.py` и `utils/context_format.py` изучить текущий механизм накопления, проверить взаимодействие с TTL и размером истории; ожидаемый результат — общий лимит summary и предсказуемый размер prompt без деградации качества.
- [x] [T2] Ввести ретенцию для `group_messages`: в `database.py` и `services/repository.py` проверить поток логирования и выборки, определить безопасный срок хранения и стратегию очистки; ожидаемый результат — контролируемый рост БД и сохранение достаточного контекста для /ask.
- [x] [T3] Расширить healthcheck и сигнализацию сбоев: в `healthcheck.py`, `services/metrics.py`, `utils/logging_utils.py` проверить, как детектируются сетевые ошибки Telegram/LLM, и добавить минимальную проверку доступности внешних API или сигнал в метриках; ожидаемый результат — корректная индикация “здоровья” при сетевых сбоях.

# Decisions
- Approved: 
- Deferred: 

# Status
- Owner: 
- Reviewers: 
