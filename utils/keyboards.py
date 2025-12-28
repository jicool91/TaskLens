from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def build_subscribe_keyboard(bonus_requests: int | None = None) -> InlineKeyboardMarkup:
    rows = []
    if bonus_requests and bonus_requests > 0:
        rows.append(
            [InlineKeyboardButton(text=f"🎁 Добавить +{bonus_requests} запросов на сегодня", callback_data="bonus_requests")]
        )
    rows.append([InlineKeyboardButton(text="💎 Оформить подписку", callback_data="open_subscribe")])
    rows.append([InlineKeyboardButton(text="❌ Закрыть", callback_data="delete_message")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
