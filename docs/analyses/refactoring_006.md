---
type: refactoring
title: Refactoring analysis
status: open
created_at: 2025-12-30
updated_at: 2025-12-30
---

# Summary
- Goals: сократить связанность модулей, упростить поддержку лимитов/платежей/контекста, улучшить читаемость потоков.
- Scope: `handlers/*.py`, `services/*.py`, `database.py`, `context_store.py`, `utils/*`.
- Risks: регрессии лимитов, неверная обработка оплат, потеря контекста, несогласованные состояния.

# UX Analysis (personal + group bot)
- User goals & journeys: диалог в личке; /ask в группе через ответ; /translate в группе; /subscribe и проверка статуса.
- Onboarding & command discovery: команды через меню, CTA при лимитах, приглашение через /invite.
- Error handling & recovery: ошибки AI/платежей показываются пользователю; /reset и /cancel очищают состояние.
- Context retention & privacy: контекст хранится в Redis/памяти, групповые сообщения логируются в БД.
- Response latency & pacing: стриминг ответа с placeholder и разбивкой на части.

# Bot Logic & Reliability
- State handling: FSM + TTL в `UserStateService`, сброс по таймауту и командам.
- Permissions & group limits: лимиты по статусу/плану + групповая подписка с отдельным счетчиком.
- Payments & quota enforcement: Stars/CryptoPay, статусы/ивенты в БД, topup → extra_requests.
- Logging & observability: логирование в `main.py`, метрики через `MetricsService`.
- Failure modes / fallbacks: нет Redis → память; ошибки LLM → безопасные ответы.

# Findings
- Бизнес‑логика лимитов и списаний распределена между `handlers/*`, `services/limits.py`, `database.py`, что усложняет контроль консистентности.
- Платежные сценарии и UI‑меню всё ещё тесно связаны, что мешает тестированию и локальным изменениям.
- Поток генерации ответа сложен для локального изменения без регрессий, особенно на ошибках и edge‑случаях.

# Tasks
Use task IDs like [T1], [T2] so approvals can reference them.
- [ ] [T1] Централизовать учет лимитов/списаний: пройти цепочку `handlers/user.py` + `handlers/group.py` → `services/limits.py` → `database.py`, глубоко проверить extra_requests и групповые подписки, сверить переходы по датам; ожидаемый результат — единая политика списаний и стабильные лимиты в личке/группе.
- [ ] [T2] Разгрузить платежные потоки: в `handlers/payments.py`, `services/payments.py`, `services/payment_payloads.py` отделить парсинг/валидацию/бизнес‑логику от UI‑клавиатур, проверить связку со статусами платежей и рефералкой; ожидаемый результат — компактные хендлеры и тестируемые функции.
- [ ] [T3] Декомпозировать генерацию ответов: в `services/response_service.py` и `services/metrics.py` разделить этапы стриминга, чанкинга, метрик и сохранения контекста, проверить обработку ошибок; ожидаемый результат — модульные шаги с минимальными побочными эффектами.

# Decisions
- Approved: 
- Deferred: 

# Status
- Owner: 
- Reviewers: 
