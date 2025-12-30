---
type: refactoring
title: Refactoring analysis
status: open
created_at: 2025-12-30
updated_at: 2025-12-30
---

# Summary
- Цели: снизить связность между хендлерами, лимитами, платежами и AI‑интеграцией; упростить тестирование потоков.
- Область: `main.py`, `handlers/*`, `services/*`, `database.py`, `utils/messages.py`, `utils/keyboards.py`.
- Риски: регрессии в лимитах/подписках, некорректные payload платежей, потеря контекста/логов.

# UX Analysis (personal + group bot)
- Цели и сценарии: быстрый ответ в личке; /ask в группе по реплаю; /translate для реплая; покупка/пополнение.
- Онбординг и discoverability: `/start` + меню команд; `/status` и `/invite` как опоры для удержания.
- Ошибки и восстановление: тексты `ai_unavailable`, `limit_reached`, retry через покупку; placeholder‑ответы.
- Контекст и приватность: `ContextStore` с Redis/памятью; логирование групповых сообщений в БД.
- Латентность и темп: стриминг + редактирование placeholder; чанкинг 4096 символов.

# Bot Logic & Reliability
- Состояние: FSM в `handlers/user.py`, TTL‑очистка через `UserStateService`.
- Права и групповые лимиты: `LimitsService.check_allowance` + групповая подписка в `handlers/group.py`.
- Платежи и квоты: `handlers/payments.py` + `PaymentService`; топапы `extra_requests`.
- Логи и наблюдаемость: `log_ai_success`, логирование групповых сообщений и платежных статусов.
- Отказы и фоллбэки: `OpenRouter` fallback, недоступность AI, Redis→память.

# Findings
- Основные боли и причины вынесены в задачи ниже, без дублирования.

# Tasks
Use task IDs like [T1], [T2] so approvals can reference them.
- [x] [T1] Сцепка «генерация ответа + лимиты + статистика + контекст» в `handlers/response.py`, `handlers/user.py`, `handlers/group.py`: разобрать полный поток запроса, проверить где считаются лимиты/extra_requests/групповые квоты и как пишутся метрики, выделить отдельные use‑case сервисы; результат — чёткие интерфейсы и возможность модульных тестов без Telegram‑объектов.
- [x] [T2] Разрыв слоя данных между `services/limits.py` и `services/repository.py`: проследить все места чтения/обновления счетчиков/подписок, проверить транзакционные зависимости и единый источник правды; результат — единый репозиторий/DAO для доменных запросов.
- [x] [T3] Дублирование платежных схем в `handlers/payments.py` и `services/payments.py`: проанализировать все варианты payload (stars/crypto/topup/group), проверить обратную совместимость, вынести генерацию/парсинг в один модуль; результат — стабильные payload‑контракты и одно место изменения тарифов.
- [x] [T4] Контекст групповых ответов в `handlers/group.py` + `context_store.py`: проверить правила формирования истории (лимит, summary, формат), исследовать риск утечки приватного текста и HTML‑инъекций; результат — единый форматтер контекста и явные политики приватности.
- [x] [T5] Логирование и метрики в `main.py`, `handlers/response.py`, `utils/logging_utils.py`: собрать карту событий и полей, проверить дубли/пропуски и зависимости от провайдера; результат — согласованная схема событий и минимальные побочные эффекты в хендлерах.

# Decisions
- Approved: 
- Deferred: 

# Status
- Owner: 
- Reviewers: 
