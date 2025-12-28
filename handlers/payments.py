import logging

from aiogram import types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from utils.keyboards import build_subscribe_keyboard
from utils.messages import (
    payment_choose_method_text,
    payment_delete_failed_text,
    payment_yookassa_choose_text,
    payment_yookassa_stub_text,
    payment_crypto_choose_text,
    payment_stars_choose_text,
    payment_invalid_selection_text,
    payment_stars_invoice_text,
    payment_invoice_failed_text,
    payment_already_processed_text,
    payment_stars_success_text,
    payment_processing_error_text,
    payment_invoice_created_text,
    payment_check_already_text,
    payment_crypto_success_text,
    payment_status_updated_text,
    payment_not_found_text,
    btn_yookassa_text,
    btn_stars_text,
    btn_cancel_text,
    btn_back_text,
    btn_pay_text,
    btn_check_payment_text,
    plan_yookassa_week_text,
    plan_yookassa_month_text,
    plan_crypto_month_text,
    plan_stars_week_text,
    plan_stars_month_text,
)


def register_payment_handlers(dp, bot, payment_service, repo):
    def _subscribe_menu():
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=btn_yookassa_text(), callback_data="payment_yookassa")],
            [InlineKeyboardButton(text=btn_stars_text(), callback_data="payment_stars")],
            [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
        ])

    @dp.message(Command("subscribe"))
    async def subscribe(message: types.Message):
        await message.answer(payment_choose_method_text(), reply_markup=_subscribe_menu())

    @dp.callback_query(lambda c: c.data == "open_subscribe")
    async def open_subscribe_handler(callback_query: types.CallbackQuery):
        await callback_query.message.edit_text(payment_choose_method_text(), reply_markup=_subscribe_menu())
        await callback_query.answer()

    @dp.callback_query(lambda c: c.data == "back_to_subscribe")
    async def back_to_subscribe_handler(callback_query: types.CallbackQuery):
        await callback_query.message.edit_text(payment_choose_method_text(), reply_markup=_subscribe_menu())

    @dp.callback_query(lambda c: c.data == "delete_message")
    async def delete_message_handler(callback_query: types.CallbackQuery):
        try:
            await callback_query.message.delete()
            await callback_query.answer()
        except Exception as e:
            logging.error(f"Error deleting message: {e}")
            await callback_query.answer(payment_delete_failed_text(), show_alert=True)

    @dp.callback_query(lambda c: c.data == "payment_yookassa")
    async def show_yookassa_options(callback_query: types.CallbackQuery):
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=plan_yookassa_week_text(), callback_data="yukassa_stub_week")],
            [InlineKeyboardButton(text=plan_yookassa_month_text(), callback_data="yukassa_stub_month")],
            [InlineKeyboardButton(text=btn_back_text(), callback_data="back_to_subscribe")],
            [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
        ])
        await callback_query.message.edit_text(payment_yookassa_choose_text(), reply_markup=keyboard)

    @dp.callback_query(lambda c: c.data.startswith("yukassa_stub_"))
    async def yukassa_stub(callback_query: types.CallbackQuery):
        await callback_query.answer(payment_yookassa_stub_text(), show_alert=True)

    @dp.callback_query(lambda c: c.data == "crypto_subscribe")
    async def show_crypto_options(callback_query: types.CallbackQuery):
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=plan_crypto_month_text(), callback_data="subscribe_30_3_USDT")],
            [InlineKeyboardButton(text=btn_back_text(), callback_data="back_to_subscribe")],
            [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
        ])
        await callback_query.message.edit_text(payment_crypto_choose_text(), reply_markup=keyboard)

    @dp.callback_query(lambda c: c.data == "payment_stars")
    async def show_stars_options(callback_query: types.CallbackQuery):
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=plan_stars_week_text(), callback_data="stars_7_49")],
            [InlineKeyboardButton(text=plan_stars_month_text(), callback_data="stars_30_199")],
            [InlineKeyboardButton(text=btn_back_text(), callback_data="back_to_subscribe")],
            [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
        ])
        await callback_query.message.edit_text(payment_stars_choose_text(), reply_markup=keyboard)

    @dp.callback_query(lambda c: c.data.startswith("stars_"))
    async def create_stars_invoice(callback_query: types.CallbackQuery):
        try:
            _, duration_days_str, amount_str = callback_query.data.split("_")
            duration_days = int(duration_days_str)
            amount = int(amount_str)
        except (ValueError, IndexError):
            await callback_query.answer(payment_invalid_selection_text(), show_alert=True)
            return

        try:
            link = await payment_service.create_stars_invoice_link(
                duration_days=duration_days,
                amount=amount,
                user_id=callback_query.from_user.id,
            )
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=btn_pay_text(), url=link)],
                [InlineKeyboardButton(text=btn_back_text(), callback_data="payment_stars")],
                [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
            ])
            await callback_query.message.edit_text(
                payment_stars_invoice_text(duration_days, amount),
                reply_markup=keyboard,
            )
            await callback_query.answer()
        except Exception as e:
            logging.error(f"Error creating stars invoice link: {e}")
            await callback_query.answer(payment_invoice_failed_text(), show_alert=True)

    @dp.pre_checkout_query(lambda query: True)
    async def pre_checkout_query_handler(pre_checkout_q: types.PreCheckoutQuery):
        await bot.answer_pre_checkout_query(pre_checkout_q.id, ok=True)

    @dp.message(lambda message: message.successful_payment is not None)
    async def successful_payment_handler(message: types.Message):
        payment_info = message.successful_payment
        currency = payment_info.currency
        if currency == "XTR":
            try:
                payment_id = payment_info.telegram_payment_charge_id
                if payment_service.is_processed("stars", payment_id):
                    await bot.send_message(chat_id=message.chat.id, text=payment_already_processed_text())
                    return

                duration_days, user_id = payment_service.parse_stars_payload(payment_info.invoice_payload)
                payment_service.apply_subscription(user_id, duration_days)
                payment_service.mark_processed("stars", payment_id)

                await bot.send_message(
                    chat_id=user_id,
                    text=payment_stars_success_text(duration_days),
                )
            except (ValueError, IndexError) as e:
                logging.error(f"Error processing successful stars payment with payload: {payment_info.invoice_payload} - {e}")
                await bot.send_message(
                    chat_id=message.chat.id,
                    text=payment_processing_error_text(),
                )

    @dp.callback_query(lambda c: c.data.startswith("subscribe_"))
    async def process_subscription(callback_query: types.CallbackQuery):
        logging.info(f"Processing subscription callback: {callback_query.data}")
        _, duration, amount, currency = callback_query.data.split("_")
        try:
            invoice = await payment_service.create_crypto_invoice(
                duration_days=int(duration),
                amount=amount,
                currency=currency,
                user_id=callback_query.from_user.id,
            )
            payment_keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=btn_pay_text(), url=invoice.bot_invoice_url)],
                [InlineKeyboardButton(text=btn_check_payment_text(), callback_data=f"check_{invoice.invoice_id}")],
                [InlineKeyboardButton(text=btn_back_text(), callback_data="crypto_subscribe")],
                [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
            ])
            await callback_query.message.edit_text(
                payment_invoice_created_text(amount, currency),
                reply_markup=payment_keyboard,
            )
        except Exception as e:
            logging.error(f"Error creating invoice: {e}")
            await callback_query.message.answer(payment_invoice_failed_text())

        await callback_query.answer()

    @dp.callback_query(lambda c: c.data.startswith("check_"))
    async def process_check_payment(callback_query: types.CallbackQuery):
        logging.info(f"Processing check_payment callback: {callback_query.data}")
        invoice_id = int(callback_query.data.split("_")[1])
        current_status = payment_service.get_status("cryptopay", str(invoice_id))
        if current_status == "expired":
            await callback_query.answer(payment_not_found_text(), show_alert=True)
            return
        invoice = await payment_service.get_crypto_invoice(invoice_id)

        if invoice and invoice.status == "paid":
            payment_id = str(invoice_id)
            if payment_service.is_processed("cryptopay", payment_id):
                await callback_query.answer(payment_check_already_text(), show_alert=True)
                return

            payload = invoice.payload
            user_id, duration_days = map(int, payload.split(":"))
            payment_service.apply_subscription(user_id, duration_days)
            payment_service.mark_processed("cryptopay", payment_id)
            await callback_query.message.edit_text(payment_crypto_success_text(duration_days))
            user_data = repo.get_user(user_id)
            if user_data:
                await bot.send_message(user_id, payment_status_updated_text(user_data['subscribed_until']))
        else:
            if invoice and invoice.status:
                payment_service.set_status("cryptopay", str(invoice_id), invoice.status)
            await callback_query.answer(payment_not_found_text(), show_alert=True)
