from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from utils.messages import btn_delete_text, btn_bonus_text, btn_topup_text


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
