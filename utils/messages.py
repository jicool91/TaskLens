def limit_reached_text() -> str:
    return "Вы достигли дневного лимита. Нажмите /status, чтобы узнать подробности, или оформите подписку."


def state_active_text() -> str:
    return "У вас есть незавершённое действие. Напишите /cancel чтобы отменить."


def translate_group_only_text() -> str:
    return "Эта команда доступна только в групповых чатах."


def free_models_exhausted_text() -> str:
    return (
        "Лимиты бесплатных моделей на сегодня исчерпаны. "
        "Вы можете оформить подписку, чтобы продолжить пользоваться ботом."
    )


def bonus_applied_text(bonus: int) -> str:
    return f"Готово! Добавлено +{bonus} запросов на сегодня."


def bonus_already_text() -> str:
    return "Бонус на сегодня уже был получен."


def reset_done_text() -> str:
    return "Диалог сброшен."


def cancel_done_text() -> str:
    return "Текущее действие отменено."


def translate_reply_required_text() -> str:
    return "Чтобы перевести, используйте эту команду в ответ на сообщение."


def translate_empty_text() -> str:
    return "Не могу перевести пустое сообщение."


def ai_unavailable_text() -> str:
    return "К сожалению, модель AI сейчас недоступна."


def translate_error_text() -> str:
    return "Произошла ошибка во время перевода."


def group_only_command_text() -> str:
    return "Эта команда предназначена для групповых чатов. В личных сообщениях просто пишите свой вопрос."


def admin_prompt_identifier_text() -> str:
    return "Введите `user_id` или `username`:"


def admin_prompt_days_text() -> str:
    return "На сколько дней выдать подписку:"


def admin_user_not_found_text(identifier: str) -> str:
    return f"Пользователь '{identifier}' не найден."


def admin_grant_success_text(identifier: str, user_id: int, days: int) -> str:
    return f"✅ Пользователю {identifier} (ID: {user_id}) выдана подписка на {days} дней."


def admin_invalid_days_text() -> str:
    return "Это не число. Введите количество дней."


def payment_choose_method_private_text() -> str:
    return (
        "Рекомендуемые тарифы (Standard).\n"
        "Если нужен максимум — откройте PRO."
    )


def payment_choose_method_group_text() -> str:
    return (
        "Рекомендуемые тарифы (Standard).\n"
        "Для чата выберите групповой тариф.\n"
        "Если нужен максимум — откройте PRO."
    )


def payment_delete_failed_text() -> str:
    return "Не удалось удалить сообщение."


def payment_yookassa_choose_text() -> str:
    return "Выберите тариф ЮKassa:"


def payment_yookassa_stub_text() -> str:
    return "Эта функция скоро будет доступна!"


def payment_yookassa_unavailable_text() -> str:
    return "Оплата через ЮKassa временно недоступна. Попробуйте другой способ."


def payment_crypto_choose_text() -> str:
    return "Выберите тарифный план (Crypto):"


def payment_stars_choose_text() -> str:
    return "Выберите тариф Telegram Stars:"


def payment_personal_choose_text() -> str:
    return (
        "Персональные тарифы:\n"
        "• Standard — 30 запросов/день.\n"
        "• PRO — 60 запросов/день и приоритет.\n"
        "Фокус: скорость и качество ответов."
    )


def payment_group_choose_text() -> str:
    return (
        "Групповой тариф (для чата):\n"
        "• Общий лимит: 150 запросов/день.\n"
        "• Приоритет и стабильные ответы."
    )


def payment_topup_choose_text() -> str:
    return "Разовые пакеты: добавляют запросы сверх дневного лимита и не сгорают."


def payment_method_choose_text() -> str:
    return "Выберите способ оплаты:"


def payment_invalid_selection_text() -> str:
    return "Invalid selection."


def payment_stars_invoice_text(days: int, amount: int) -> str:
    return f"Подписка на {days} дней за {amount} Telegram звезд. Нажмите кнопку ниже, чтобы оплатить:"


def payment_topup_invoice_text(extra_requests: int, amount: int) -> str:
    return f"Пакет на {extra_requests} запросов за {amount} Telegram звезд. Нажмите кнопку ниже, чтобы оплатить:"


def payment_invoice_failed_text() -> str:
    return "Не удалось создать счет. Попробуйте позже."


def payment_already_processed_text() -> str:
    return "Платеж уже был обработан ранее. Спасибо!"


def payment_stars_success_text(days: int) -> str:
    return f"✅ Оплата звездами прошла успешно! Вам выдана подписка на {days} дней."


def payment_processing_error_text() -> str:
    return "Произошла ошибка при обработке вашего платежа. Обратитесь в поддержку."


def payment_invoice_created_text(amount: str, currency: str) -> str:
    return f"Счет на {amount} {currency} создан."


def payment_check_already_text() -> str:
    return "Этот платеж уже обработан."


def payment_crypto_success_text(days: int) -> str:
    return f"✅ Оплата прошла успешно! Вам выдана подписка на {days} дней."


def payment_status_updated_text(until_date: str) -> str:
    return f"Ваш статус обновлен. Подписка действует до {until_date}."


def payment_not_found_text() -> str:
    return (
        "❌ Платёж не найден.\n"
        "Убедитесь, что транзакция завершена, и попробуйте проверить снова через пару минут.\n"
        "Если проблема сохранится, обратитесь в поддержку."
    )


def btn_yookassa_text() -> str:
    return "💳 ЮKassa"


def btn_stars_text() -> str:
    return "⭐ Telegram Stars"


def btn_personal_text() -> str:
    return "👤 Персональные тарифы"


def btn_group_text() -> str:
    return "👥 Групповые тарифы"


def btn_topup_text() -> str:
    return "🎁 Разовый пакет запросов"


def btn_crypto_text() -> str:
    return "🪙 Crypto (USDT)"


def btn_stars_method_text() -> str:
    return "⭐ Оплатить Stars"


def btn_yookassa_method_text() -> str:
    return "💳 Оплатить ЮKassa"


def btn_cancel_text() -> str:
    return "❌ Отмена"


def btn_back_text() -> str:
    return "⬅️ Назад"


def btn_pay_text() -> str:
    return "🔗 Оплатить"


def btn_check_payment_text() -> str:
    return "✅ Проверить оплату"


def btn_delete_text() -> str:
    return "❌ Закрыть"


def btn_bonus_text(bonus: int) -> str:
    return f"🎁 Добавить +{bonus} запросов на сегодня"


def plan_yookassa_week_text() -> str:
    return "1 неделя - 99Р"


def plan_yookassa_month_text() -> str:
    return "1 месяц - 299Р"


def plan_crypto_month_text() -> str:
    return "1 месяц (стандарт) - 3 USDT"


def _format_stars_price(stars: int) -> str:
    try:
        from config import STAR_RUB_RATE
        rub = int(round(stars * STAR_RUB_RATE))
        return f"{stars} ⭐ (~{rub} ₽)"
    except Exception:
        return f"{stars} ⭐"


def plan_personal_week_text() -> str:
    return f"Неделя · {_format_stars_price(69)}"


def plan_personal_month_text() -> str:
    return f"Месяц · {_format_stars_price(299)}"


def plan_personal_quarter_text() -> str:
    return f"Квартал · {_format_stars_price(799)}"


def plan_personal_pro_month_text() -> str:
    return f"Месяц · {_format_stars_price(499)}"


def plan_personal_pro_quarter_text() -> str:
    return f"Квартал · {_format_stars_price(1299)}"


def plan_group_month_text() -> str:
    return f"Группа (месяц) — Рекомендуем · {_format_stars_price(999)}"


def plan_group_quarter_text() -> str:
    return f"Группа (квартал) — Выгодно · {_format_stars_price(2499)}"


def plan_topup_50_text() -> str:
    return f"+50 запросов - {_format_stars_price(49)}"


def plan_topup_150_text() -> str:
    return f"+150 запросов - {_format_stars_price(129)}"


def plan_stars_month_text() -> str:
    return "1 месяц - 199 звезд"


def admin_stats_text(stats: dict) -> str:
    return (
        "📊 <b>Статистика бота</b>\n\n"
        f"👥 Всего пользователей: <b>{stats['total_users']}</b>\n"
        f"🌱 Новых сегодня: <b>{stats['new_users_today']}</b>\n"
        f"🚶 Активных сегодня: <b>{stats['active_today']}</b>\n"
        f"💎 Активных подписок: <b>{stats['active_subscriptions']}</b>\n\n"
        f"💬 Сообщений в группах (всего): <b>{stats['group_messages_total']}</b>\n\n"
        "<b>— Запросы за сегодня —</b>\n"
        f"🔢 Всего запросов: <b>{stats.get('total_requests_today', 0)}</b>\n"
        f"🆓 Бесплатных: <b>{stats.get('free_requests_today', 0)}</b>\n"
        f"💎 Платных: <b>{stats.get('paid_requests_today', 0)}</b>\n\n"
        "<b>— Доходы за сегодня —</b>\n"
        f"⭐ Stars: <b>{stats.get('stars_amount_today', 0):.0f}</b> (~{stats.get('stars_rub_today', 0):.0f} ₽)\n"
        f"🪙 USDT: <b>{stats.get('usdt_amount_today', 0):.2f}</b>\n"
        f"👤 Платящих пользователей: <b>{stats.get('paying_users_today', 0)}</b>\n"
        f"📈 ARPU (₽, Stars): <b>{stats.get('arpu_rub_today', 0):.2f}</b>\n"
        f"📊 ARPPU (₽, Stars): <b>{stats.get('arppu_rub_today', 0):.2f}</b>\n\n"
        "<b>— Расходы за сегодня —</b>\n"
        f"📈 Входные токены: <b>{stats['prompt_tokens_today']:,}</b>\n"
        f"📉 Выходные токены: <b>{stats['completion_tokens_today']:,}</b>\n"
        f"💰 Примерная стоимость: <b>${stats['cost_today']:.4f}</b>\n"
        f"🧮 Стоимость / запрос: <b>${stats.get('cost_per_request_today', 0):.4f}</b>"
    )


def ai_empty_response_text() -> str:
    return "К сожалению, не удалось сгенерировать содержательный ответ."


def ai_blocked_text() -> str:
    return "Мой ответ был заблокирован из-за политики безопасности. Пожалуйста, переформулируйте ваш запрос."


def ai_error_text() -> str:
    return "Произошла ошибка при обращении к AI. Попробуйте повторить запрос через пару секунд."


def welcome_text() -> str:
    return (
        "Привет! 👋\n\n"
        "Я — ваш персональный AI-ассистент.\n\n"
        "Вы можете общаться со мной на любую тему — <b>просто задайте вопрос прямо здесь, в чате.</b>\n\n"
        "А для управления подпиской или сброса диалога используйте команды в 'Меню' ↙️"
    )


def subscription_expired_text() -> str:
    return "Срок вашей подписки истек."


def status_free_text(requests_today: int, limit: int) -> str:
    return (
        f"👤 <b>Ваш статус: Бесплатный</b>\n"
        f"Использовано сегодня: <b>{requests_today} из {limit}</b> запросов."
    )


def status_paid_text(expiry_iso: str, remaining_days: int, limit: int) -> str:
    return (
        "✨ <b>Ваш статус: Подписка активна</b>\n"
        f"Действует до: <b>{expiry_iso}</b> (осталось {remaining_days} дн.)\n"
        f"Лимит: <b>{limit}</b> запросов в день."
    )


def bonus_line_text(bonus: int) -> str:
    return f"\n🎁 Бонус на сегодня: <b>+{bonus}</b> запросов."


def extra_requests_line_text(extra_requests: int) -> str:
    return f"\n📦 Разовые запросы: <b>{extra_requests}</b> осталось."


def invite_text(link: str, bonus: int) -> str:
    return (
        "Приглашай друзей и получай бонусы.\n"
        f"Бонус за оплату другом: +{bonus} запросов.\n\n"
        f"Твоя ссылка:\n{link}"
    )


def referral_bonus_text(bonus: int) -> str:
    return f"🎉 Вам начислен бонус за приглашенного пользователя: +{bonus} запросов."


def translate_placeholder_text() -> str:
    return "⏳ Перевожу на английский..."


def reply_placeholder_text() -> str:
    return "⏳ Генерирую ответ..."


def group_ask_placeholder_text() -> str:
    return "⏳ Собираю контекст и генерирую ответ..."


def goal_menu_text() -> str:
    return "Выберите цель помощника. Она влияет на стиль и формат ответов."


def goal_set_text(title: str) -> str:
    return f"Готово! Текущая цель: {title}"


def summary_placeholder_text() -> str:
    return "⏳ Готовлю саммари..."


def summary_no_new_messages_text() -> str:
    return "Похоже, после вашего последнего сообщения новых сообщений нет."


def summary_fallback_recent_text(limit: int) -> str:
    return f"Не нашел ваше предыдущее сообщение в истории бота. Суммирую последние {limit} сообщений."


def summary_insufficient_data_text() -> str:
    return "Недостаточно сообщений для осмысленного саммари."


def summary_menu_text() -> str:
    return "Выберите период или количество сообщений для саммари:"
