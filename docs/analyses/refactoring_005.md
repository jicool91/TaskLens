---
type: refactoring
title: Refactoring analysis
status: open
created_at: 2025-12-30
updated_at: 2025-12-30
---

# Summary
- Goals: упростить сопровождение, снизить связанность платежей/лимитов/контекста, улучшить наблюдаемость.
- Scope: `main.py`, `handlers/*.py`, `services/*.py`, `database.py`, `context_store.py`, `utils/*`.
- Risks: регрессии лимитов/подписок, разрыв контекста, некорректная статистика/платежные статусы.

# UX Analysis (personal + group bot)
- User goals & journeys: /start → диалог; /ask в группе через ответ; /translate через ответ; /subscribe → выбор тарифа/метода.
- Onboarding & command discovery: команды задаются меню в `main.py`, есть CTA на подписку при лимитах.
- Error handling & recovery: ошибки AI/платежей показываются алертами/сообщениями; /reset и /cancel очищают состояние.
- Context retention & privacy: контекст хранится в Redis/памяти, групповые сообщения логируются в БД.
- Response latency & pacing: стриминг ответа с placeholder и разбиением на части.

# Bot Logic & Reliability
- State handling: FSM с TTL через `UserStateService`, очистка по таймауту и командам.
- Permissions & group limits: лимиты зависят от статуса/плана + групповая подписка с отдельным счетчиком.
- Payments & quota enforcement: Stars и CryptoPay, статусы/ивенты в БД, topup → extra_requests.
- Logging & observability: логирование в `main.py`, метрики через `MetricsService` и `logging_utils`.
- Failure modes / fallbacks: нет Redis → память; ошибки LLM → предсказуемые сообщения.

# Findings
- Монолитность потоков в `handlers/payments.py` затрудняет тестирование и локальные изменения.
- Бизнес‑правила лимитов размазаны между `handlers/*`, `services/limits.py`, `database.py`.
- Логика стриминга/метрик/контекста в `services/response_service.py` чувствительна к ошибкам и требует четкой изоляции.

# Tasks
Use task IDs like [T1], [T2] so approvals can reference them.
- [x] [T1] Стабилизировать потоки лимитов и списаний: проследить цепочку `handlers/user.py` + `handlers/group.py` → `services/limits.py` → `database.py`, глубоко проверить сценарии extra_requests и групповых подписок, сверить обновления счетчиков; ожидаемый результат — единая политика списаний и предсказуемые лимиты в личке/группе.
- [x] [T2] Разделить платежные сценарии и UI: в `handlers/payments.py`, `services/payments.py`, `services/payment_payloads.py` изучить связки меню/парсинга/бизнес‑логики, проверить взаимосвязи со статусами платежей и рефералкой; ожидаемый результат — компактные хендлеры и тестируемые функции обработки.
- [x] [T3] Упростить и обезопасить обработку ответов: в `services/response_service.py` и `services/metrics.py` разобрать шаги стриминга, чанкинга, метрик и контекста, проверить обработку ошибок; ожидаемый результат — модульная структура с минимальным риском частичных ответов.

# Decisions
- Approved: 
- Deferred: 

# Status
- Owner: 
- Reviewers: 
