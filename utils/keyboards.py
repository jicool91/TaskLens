from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from utils.messages import btn_delete_text, btn_bonus_text, btn_topup_text
from utils.goal_modes import list_goal_modes


def build_subscribe_keyboard(bonus_requests: int | None = None, include_topup: bool = False) -> InlineKeyboardMarkup:
    rows = []
    if bonus_requests and bonus_requests > 0:
        rows.append(
            [InlineKeyboardButton(text=btn_bonus_text(bonus_requests), callback_data="bonus_requests")]
        )
    if include_topup:
        rows.append([InlineKeyboardButton(text=btn_topup_text(), callback_data="payment_topup")])
    rows.append([InlineKeyboardButton(text="💎 Оформить подписку", callback_data="open_subscribe")])
    rows.append([InlineKeyboardButton(text=btn_delete_text(), callback_data="delete_message")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_summary_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="🟢 С последнего моего сообщения", callback_data="summary_since_me")],
        [InlineKeyboardButton(text="⏱ Количество часов", callback_data="summary_label_hours")],
        [
            InlineKeyboardButton(text="⏱ 1 час", callback_data="summary_1h"),
            InlineKeyboardButton(text="🕒 3 часа", callback_data="summary_3h"),
        ],
        [InlineKeyboardButton(text="🕕 6 часов", callback_data="summary_6h")],
        [InlineKeyboardButton(text="📌 Количество сообщений", callback_data="summary_label_msgs")],
        [
            InlineKeyboardButton(text="50", callback_data="summary_last_50"),
            InlineKeyboardButton(text="100", callback_data="summary_last_100"),
            InlineKeyboardButton(text="150", callback_data="summary_last_150"),
        ],
        [InlineKeyboardButton(text=btn_delete_text(), callback_data="delete_message")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_goal_keyboard() -> InlineKeyboardMarkup:
    rows = []
    for key, title in list_goal_modes():
        rows.append([InlineKeyboardButton(text=title, callback_data=f"goal_set_{key}")])
    rows.append([InlineKeyboardButton(text=btn_delete_text(), callback_data="delete_message")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
