from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from services.payment_payloads import (
    build_pay_stars_callback,
    build_plan_callback,
    build_pay_stars_topup_callback,
    build_topup_callback,
    build_pay_yookassa_callback,
)
from utils.messages import (
    btn_back_text,
    btn_cancel_text,
    btn_crypto_text,
    btn_group_text,
    btn_pay_text,
    btn_check_payment_text,
    btn_stars_method_text,
    btn_yookassa_method_text,
    plan_group_month_text,
    plan_group_quarter_text,
    plan_personal_week_text,
    plan_personal_month_text,
    plan_personal_quarter_text,
    plan_personal_pro_month_text,
    plan_personal_pro_quarter_text,
    plan_topup_50_text,
    plan_topup_150_text,
)


def crypto_amount_from_stars(stars_amount: int) -> int:
    base_stars = 299
    base_usdt = 3
    if stars_amount <= 0:
        return base_usdt
    return max(1, int(round(base_usdt * (stars_amount / base_stars))))


def build_standard_menu(chat_type: str) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=plan_personal_week_text(), callback_data=build_plan_callback("personal", "standard", 7, 69))],
        [InlineKeyboardButton(text=plan_personal_month_text(), callback_data=build_plan_callback("personal", "standard", 30, 299))],
        [InlineKeyboardButton(text=plan_personal_quarter_text(), callback_data=build_plan_callback("personal", "standard", 90, 799))],
        [InlineKeyboardButton(text="🚀 Открыть PRO", callback_data="payment_pro")],
    ]
    if chat_type in {"group", "supergroup"}:
        rows.append([InlineKeyboardButton(text=btn_group_text(), callback_data="payment_group")])
    rows.append([InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_group_menu() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=plan_group_month_text(), callback_data=build_plan_callback("group", "standard", 30, 999))],
        [InlineKeyboardButton(text=plan_group_quarter_text(), callback_data=build_plan_callback("group", "standard", 90, 2499))],
        [InlineKeyboardButton(text=btn_back_text(), callback_data="back_to_subscribe")],
        [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_pro_menu() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=plan_personal_pro_month_text(), callback_data=build_plan_callback("personal", "pro", 30, 499))],
        [InlineKeyboardButton(text=plan_personal_pro_quarter_text(), callback_data=build_plan_callback("personal", "pro", 90, 1299))],
        [InlineKeyboardButton(text=btn_back_text(), callback_data="payment_standard")],
        [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_topup_menu() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=plan_topup_50_text(), callback_data=build_topup_callback(50, 49))],
        [InlineKeyboardButton(text=plan_topup_150_text(), callback_data=build_topup_callback(150, 129))],
        [InlineKeyboardButton(text=btn_back_text(), callback_data="back_to_subscribe")],
        [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_method_menu_for_plan(category: str, plan_code: str | None, duration_days: int | None, amount: int | None) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=btn_stars_method_text(), callback_data=build_pay_stars_callback(category, plan_code, duration_days, amount))]]
    if category != "topup":
        rows.append([InlineKeyboardButton(text=btn_yookassa_method_text(), callback_data=build_pay_yookassa_callback(category, plan_code, duration_days, amount))])
    if category == "personal" and amount is not None and duration_days is not None:
        crypto_amount = crypto_amount_from_stars(amount)
        rows.append([InlineKeyboardButton(text=btn_crypto_text(), callback_data=f"pay_crypto_user_{plan_code}_{duration_days}_{crypto_amount}_USDT")])
    back_target = "payment_pro" if category == "personal" and plan_code == "pro" else f"payment_{category if category != 'personal' else 'standard'}"
    rows.append([InlineKeyboardButton(text=btn_back_text(), callback_data=back_target)])
    rows.append([InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_topup_method_menu(extra_requests: int, amount: int) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=btn_stars_method_text(), callback_data=build_pay_stars_topup_callback(extra_requests, amount))],
        [InlineKeyboardButton(text=btn_back_text(), callback_data="payment_topup")],
        [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_stars_invoice_keyboard(link: str, back_target: str) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=btn_pay_text(), url=link)],
        [InlineKeyboardButton(text=btn_back_text(), callback_data=back_target)],
        [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_crypto_invoice_keyboard(link: str, invoice_id: int, back_target: str) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=btn_pay_text(), url=link)],
        [InlineKeyboardButton(text=btn_check_payment_text(), callback_data=f"check_{invoice_id}")],
        [InlineKeyboardButton(text=btn_back_text(), callback_data=back_target)],
        [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)
