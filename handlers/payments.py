import logging

from aiogram import types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

import database
from utils.keyboards import build_subscribe_keyboard


def register_payment_handlers(dp, bot, payment_service):
    def _subscribe_menu():
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="💳 ЮKassa", callback_data="payment_yookassa")],
            [InlineKeyboardButton(text="⭐ Telegram Stars", callback_data="payment_stars")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="delete_message")],
        ])

    @dp.message(Command("subscribe"))
    async def subscribe(message: types.Message):
        await message.answer("Выберите способ оплаты:", reply_markup=_subscribe_menu())

    @dp.callback_query(lambda c: c.data == "open_subscribe")
    async def open_subscribe_handler(callback_query: types.CallbackQuery):
        await callback_query.message.edit_text("Выберите способ оплаты:", reply_markup=_subscribe_menu())
        await callback_query.answer()

    @dp.callback_query(lambda c: c.data == "back_to_subscribe")
    async def back_to_subscribe_handler(callback_query: types.CallbackQuery):
        await callback_query.message.edit_text("Выберите способ оплаты:", reply_markup=_subscribe_menu())

    @dp.callback_query(lambda c: c.data == "delete_message")
    async def delete_message_handler(callback_query: types.CallbackQuery):
        try:
            await callback_query.message.delete()
            await callback_query.answer()
        except Exception as e:
            logging.error(f"Error deleting message: {e}")
            await callback_query.answer("Не удалось удалить сообщение.", show_alert=True)

    @dp.callback_query(lambda c: c.data == "payment_yookassa")
    async def show_yookassa_options(callback_query: types.CallbackQuery):
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="1 неделя - 99Р", callback_data="yukassa_stub_week")],
            [InlineKeyboardButton(text="1 месяц - 299Р", callback_data="yukassa_stub_month")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_subscribe")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="delete_message")],
        ])
        await callback_query.message.edit_text("Выберите тариф ЮKassa:", reply_markup=keyboard)

    @dp.callback_query(lambda c: c.data.startswith("yukassa_stub_"))
    async def yukassa_stub(callback_query: types.CallbackQuery):
        await callback_query.answer("Эта функция скоро будет доступна!", show_alert=True)

    @dp.callback_query(lambda c: c.data == "crypto_subscribe")
    async def show_crypto_options(callback_query: types.CallbackQuery):
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="1 месяц - 3 USDT", callback_data="subscribe_30_3_USDT")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_subscribe")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="delete_message")],
        ])
        await callback_query.message.edit_text("Выберите тарифный план:", reply_markup=keyboard)

    @dp.callback_query(lambda c: c.data == "payment_stars")
    async def show_stars_options(callback_query: types.CallbackQuery):
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="1 неделя - 49 звезд", callback_data="stars_7_49")],
            [InlineKeyboardButton(text="1 месяц - 199 звезд", callback_data="stars_30_199")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_subscribe")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="delete_message")],
        ])
        await callback_query.message.edit_text("Выберите тариф Telegram Stars:", reply_markup=keyboard)

    @dp.callback_query(lambda c: c.data.startswith("stars_"))
    async def create_stars_invoice(callback_query: types.CallbackQuery):
        try:
            _, duration_days_str, amount_str = callback_query.data.split("_")
            duration_days = int(duration_days_str)
            amount = int(amount_str)
        except (ValueError, IndexError):
            await callback_query.answer("Invalid selection.", show_alert=True)
            return

        try:
            link = await payment_service.create_stars_invoice_link(
                duration_days=duration_days,
                amount=amount,
                user_id=callback_query.from_user.id,
            )
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔗 Оплатить", url=link)],
                [InlineKeyboardButton(text="⬅️ Назад", callback_data="payment_stars")],
                [InlineKeyboardButton(text="❌ Отмена", callback_data="delete_message")],
            ])
            await callback_query.message.edit_text(
                f"Подписка на {duration_days} дней за {amount} Telegram звезд. Нажмите кнопку ниже, чтобы оплатить:",
                reply_markup=keyboard,
            )
            await callback_query.answer()
        except Exception as e:
            logging.error(f"Error creating stars invoice link: {e}")
            await callback_query.answer("Не удалось создать счет. Попробуйте позже.", show_alert=True)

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
                    await bot.send_message(chat_id=message.chat.id, text="Платеж уже был обработан ранее. Спасибо!")
                    return

                duration_days, user_id = payment_service.parse_stars_payload(payment_info.invoice_payload)
                payment_service.apply_subscription(user_id, duration_days)
                payment_service.mark_processed("stars", payment_id)

                await bot.send_message(
                    chat_id=user_id,
                    text=f"✅ Оплата звездами прошла успешно! Вам выдана подписка на {duration_days} дней.",
                )
            except (ValueError, IndexError) as e:
                logging.error(f"Error processing successful stars payment with payload: {payment_info.invoice_payload} - {e}")
                await bot.send_message(
                    chat_id=message.chat.id,
                    text="Произошла ошибка при обработке вашего платежа. Обратитесь в поддержку.",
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
                [InlineKeyboardButton(text="🔗 Оплатить", url=invoice.bot_invoice_url)],
                [InlineKeyboardButton(text="✅ Проверить оплату", callback_data=f"check_{invoice.invoice_id}")],
                [InlineKeyboardButton(text="⬅️ Назад", callback_data="crypto_subscribe")],
                [InlineKeyboardButton(text="❌ Отмена", callback_data="delete_message")],
            ])
            await callback_query.message.edit_text(
                f"Счет на {amount} {currency} создан.",
                reply_markup=payment_keyboard,
            )
        except Exception as e:
            logging.error(f"Error creating invoice: {e}")
            await callback_query.message.answer("Не удалось создать счет. Попробуйте позже.")

        await callback_query.answer()

    @dp.callback_query(lambda c: c.data.startswith("check_"))
    async def process_check_payment(callback_query: types.CallbackQuery):
        logging.info(f"Processing check_payment callback: {callback_query.data}")
        invoice_id = int(callback_query.data.split("_")[1])
        invoice = await payment_service.get_crypto_invoice(invoice_id)

        if invoice and invoice.status == "paid":
            payment_id = str(invoice_id)
            if payment_service.is_processed("cryptopay", payment_id):
                await callback_query.answer("Этот платеж уже обработан.", show_alert=True)
                return

            payload = invoice.payload
            user_id, duration_days = map(int, payload.split(":"))
            payment_service.apply_subscription(user_id, duration_days)
            payment_service.mark_processed("cryptopay", payment_id)
            await callback_query.message.edit_text(f"✅ Оплата прошла успешно! Вам выдана подписка на {duration_days} дней.")
            user_data = database.get_user(user_id)
            if user_data:
                await bot.send_message(user_id, f"Ваш статус обновлен. Подписка действует до {user_data['subscribed_until']}.")
        else:
            await callback_query.answer(
                "❌ Платёж не найден.\n"
                "Убедитесь, что транзакция завершена, и попробуйте проверить снова через пару минут.\n"
                "Если проблема сохранится, обратитесь в поддержку.",
                show_alert=True,
            )
