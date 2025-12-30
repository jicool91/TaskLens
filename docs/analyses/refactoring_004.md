---
type: refactoring
title: Refactoring analysis
status: open
created_at: 2025-12-30
updated_at: 2025-12-30
---

# Summary
- Goals: сократить дублирование (DB/платежи/ответы), упростить чтение потоков, повысить надежность учета лимитов.
- Scope: `main.py`, `database.py`, `handlers/user.py`, `handlers/group.py`, `handlers/payments.py`, `services/response_service.py`, `services/limits.py`, `context_store.py`.
- Risks: регрессии лимитов и подписок, расхождение статистики, потеря истории контекста, изменение UX в группах.

# UX Analysis (personal + group bot)
- User goals & journeys: /start → диалог в личке; /ask в группе через ответ; /translate в группе через ответ; /subscribe → выбор тарифа/способа оплаты; /status → текущий лимит и подписка.
- Onboarding & command discovery: команды задаются меню в `main.py`; в группе `/ask` подсказывает вопрос-«заглушку» и требует ответ на сообщение.
- Error handling & recovery: лимиты возвращают CTA на подписку; ошибки оплаты и AI показываются алертами/сообщениями; есть /reset и /cancel.
- Context retention & privacy: история хранится в Redis/памяти (`context_store.py`), в группе логируются сообщения в БД (`handlers/user.py` → `repo.log_group_message`).
- Response latency & pacing: стриминг ответа и разбивка на части по 4096 символов с placeholder-сообщением (`services/response_service.py`).

# Bot Logic & Reliability
- State handling: FSM с TTL очищается через `UserStateService`, ручной сброс /reset и /cancel (`handlers/user.py`).
- Permissions & group limits: лимиты зависят от статуса/плана пользователя и групповой подписки (`services/limits.py`), учет групповых запросов отдельно.
- Payments & quota enforcement: обработка Stars + CryptoPay в `handlers/payments.py`, запись статусов/ивентов в БД, топапы добавляют extra_requests.
- Logging & observability: логирование в `main.py`, метрики токенов/стоимости через `MetricsService` + `database.update_token_usage`.
- Failure modes / fallbacks: отсутствие Redis → память; ошибки LLM → пользовательские тексты, OpenRouter free-fallback.

# Findings
- Дублирование схем и миграций между SQLite и Postgres в `database.py` усложняет поддержку и повышает риск рассинхрона колонок/дефолтов.
- `handlers/payments.py` смешивает UI-меню, парсинг payload, бизнес-логику и side-effects, что затрудняет тестирование и повторное использование.
- Логика ответа (стриминг, куски, метрики, инкременты) сконцентрирована в одном методе `AIResponseService.generate_and_send`, что мешает изолированному тестированию и точечным изменениям.
- Единый поток учета лимитов/extra_requests/групповой подписки раскидан между `handlers/*`, `services/limits.py` и `services/repository.py`, что усложняет проверку корректности списаний.

# Tasks
Use task IDs like [T1], [T2] so approvals can reference them.
- [x] [T1] Свести дублирование схем/миграций SQLite/Postgres: изучить `database.py` (блоки `setup_database`, ALTER/UPDATE), сопоставить поля и дефолты, проверить связку с `services/repository.py`; итог — единый слой миграций или генерация схем, уменьшающая расхождения и облегченная проверка совместимости.
- [x] [T2] Разнести платежные сценарии: в `handlers/payments.py` и `services/payments.py` выделить построение меню/клавиатур, парсинг callback и бизнес-операции; глубоко проверить взаимосвязи с `database.py` (payment_statuses/processed_payments) и реферальными бонусами; итог — отдельные модули потоков оплаты с тестируемыми входами/выходами и меньшим объемом хендлеров.
- [x] [T3] Упростить поток генерации ответа: в `services/response_service.py` выделить шаги стриминга, разбиения, метрик и учета лимитов, проверить связи с `MetricsService`, `ContextService`, `LimitsService`; итог — декомпозиция на функции/классы с ясной ответственностью и возможностью точечных тестов.
- [x] [T4] Централизовать учет лимитов и списаний: проследить цепочку `handlers/user.py` + `handlers/group.py` → `LimitsService` → `Repository` → `database.py`, проверить сценарии extra_requests, group_plan_active, и статус подписки; итог — единая политика списаний/уведомлений и устранение расхождений между личными и групповыми потоками.

# Decisions
- Approved: 
- Deferred: 

# Status
- Owner: 
- Reviewers: 
