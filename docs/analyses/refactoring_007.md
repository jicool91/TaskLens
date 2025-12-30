---
type: refactoring
title: Refactoring analysis
status: open
created_at: 2025-12-30
updated_at: 2025-12-30
---

# Summary
- Goals: выявить новые точки риска после последних рефакторингов, улучшить стабильность роутинга моделей и управляемость контекста, повысить наблюдаемость.
- Scope: `services/openrouter.py`, `services/ai_router.py`, `services/model_stats.py`, `services/metrics.py`, `context_store.py`, `utils/context_format.py`, `main.py`, `utils/logging_utils.py`.
- Risks: деградация качества маршрутизации моделей, непредсказуемые ответы из‑за контекста, шумные логи/сложность диагностики.

# UX Analysis (personal + group bot)
- User goals & journeys: быстрые ответы в личке; корректные ответы в группе по контексту; прозрачное поведение при лимитах и ошибках.
- Onboarding & command discovery: команды через меню и подсказки в группах; /invite и тарифы в /subscribe.
- Error handling & recovery: понятные тексты при ошибках LLM и лимитах, повторная попытка через тот же поток.
- Context retention & privacy: контекст хранится в Redis/памяти, групповой контекст строится из последних сообщений и очищается по TTL.
- Response latency & pacing: стриминг с placeholder; видимый темп зависит от маршрутизации модели и чанкинга.

# Bot Logic & Reliability
- State handling: FSM с TTL + очистка; контекст диалога отделён от FSM.
- Permissions & group limits: лимиты по статусу/плану, отдельные счётчики для групп и лички.
- Payments & quota enforcement: подписки и топапы в БД, статусы платежей учитываются по провайдерам.
- Logging & observability: логирование ошибок OpenRouter/LLM, метрики токенов и латентности.
- Failure modes / fallbacks: OpenRouter fallback на платную модель, отключение Redis → память.

# Findings
- Роутинг OpenRouter зависит от метрик `ModelStatsStore`, но дневной сброс/TTL и fail‑streak влияют на порядок моделей — нужен аудит связки с логикой блокировок.
- Контекст группового запроса формируется из текста и username, но экранирование/усечение и размер контекста могут влиять на качество ответа и приватность.
- Логи ошибок классифицируются, но нет единого места, где эти причины агрегируются и сопоставляются с метриками качества/успеха.

# Tasks
Use task IDs like [T1], [T2] so approvals can reference them.
- [x] [T1] Провести аудит маршрутизации OpenRouter: в `services/openrouter.py`, `services/ai_router.py`, `services/model_stats.py` изучить механизм выбора моделей, дневной сброс и блокировки, проверить передачу `_provider/_model/_billing` в `services/metrics.py`; ожидаемый результат — предсказуемый порядок фоллбеков и корректная атрибуция провайдера/стоимости.
- [x] [T2] Проверить формирование группового контекста: в `context_store.py` и `utils/context_format.py` изучить усечение, экранирование и лимиты, сверить, как контекст используется в `handlers/group.py`; ожидаемый результат — стабильный размер prompt без утечек PII и без деградации смысла.
- [x] [T3] Свести причины ошибок LLM в наблюдаемость: в `utils/logging_utils.py`, `services/openrouter.py`, `services/metrics.py` проанализировать классификацию ошибок и её отражение в логах/метриках; ожидаемый результат — единая таксономия причин и измеримая доля ошибок по типам.

# Decisions
- Approved: 
- Deferred: 

# Status
- Owner: 
- Reviewers: 
