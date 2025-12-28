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
