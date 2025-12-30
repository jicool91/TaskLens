import logging

from aiogram import types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

import config

from utils.messages import (
    payment_choose_method_private_text,
    payment_choose_method_group_text,
    payment_delete_failed_text,
    payment_yookassa_stub_text,
    payment_group_choose_text,
    payment_topup_choose_text,
    payment_method_choose_text,
    payment_invalid_selection_text,
    payment_stars_invoice_text,
    payment_topup_invoice_text,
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
    btn_personal_text,
    btn_group_text,
    btn_topup_text,
    btn_crypto_text,
    btn_stars_method_text,
    btn_yookassa_method_text,
    btn_cancel_text,
    btn_back_text,
    btn_pay_text,
    btn_check_payment_text,
    plan_personal_week_text,
    plan_personal_month_text,
    plan_personal_quarter_text,
    plan_personal_pro_month_text,
    plan_personal_pro_quarter_text,
    plan_group_month_text,
    plan_group_quarter_text,
    plan_topup_50_text,
    plan_topup_150_text,
)


def register_payment_handlers(dp, bot, payment_service, repo):
    def _crypto_amount_from_stars(stars_amount: int) -> int:
        base_stars = 299
        base_usdt = 3
        if stars_amount <= 0:
            return base_usdt
        return max(1, int(round(base_usdt * (stars_amount / base_stars))))

    def _standard_menu(chat_type: str):
        rows = [
            [InlineKeyboardButton(text=plan_personal_week_text(), callback_data="plan_personal_standard_7_69")],
            [InlineKeyboardButton(text=plan_personal_month_text(), callback_data="plan_personal_standard_30_299")],
            [InlineKeyboardButton(text=plan_personal_quarter_text(), callback_data="plan_personal_standard_90_799")],
            [InlineKeyboardButton(text="🚀 Открыть PRO", callback_data="payment_pro")],
        ]
        if chat_type in {"group", "supergroup"}:
            rows.append([InlineKeyboardButton(text=btn_group_text(), callback_data="payment_group")])
        rows.append([InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")])
        return InlineKeyboardMarkup(inline_keyboard=rows)

    @dp.message(Command("subscribe"))
    async def subscribe(message: types.Message):
        text = payment_choose_method_group_text() if message.chat.type in {"group", "supergroup"} else payment_choose_method_private_text()
        await message.answer(text, reply_markup=_standard_menu(message.chat.type))

    @dp.callback_query(lambda c: c.data == "open_subscribe")
    async def open_subscribe_handler(callback_query: types.CallbackQuery):
        text = payment_choose_method_group_text() if callback_query.message.chat.type in {"group", "supergroup"} else payment_choose_method_private_text()
        await callback_query.message.edit_text(
            text,
            reply_markup=_standard_menu(callback_query.message.chat.type),
        )
        await callback_query.answer()

    @dp.callback_query(lambda c: c.data == "back_to_subscribe")
    async def back_to_subscribe_handler(callback_query: types.CallbackQuery):
        text = payment_choose_method_group_text() if callback_query.message.chat.type in {"group", "supergroup"} else payment_choose_method_private_text()
        await callback_query.message.edit_text(
            text,
            reply_markup=_standard_menu(callback_query.message.chat.type),
        )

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
        await callback_query.answer(payment_yookassa_stub_text(), show_alert=True)

    @dp.callback_query(lambda c: c.data.startswith("yukassa_stub_"))
    async def yukassa_stub(callback_query: types.CallbackQuery):
        await callback_query.answer(payment_yookassa_stub_text(), show_alert=True)

    @dp.callback_query(lambda c: c.data == "payment_standard")
    async def show_standard_options(callback_query: types.CallbackQuery):
        await callback_query.message.edit_text(
            payment_choose_method_group_text() if callback_query.message.chat.type in {"group", "supergroup"} else payment_choose_method_private_text(),
            reply_markup=_standard_menu(callback_query.message.chat.type),
        )

    @dp.callback_query(lambda c: c.data == "payment_group")
    async def show_group_options(callback_query: types.CallbackQuery):
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=plan_group_month_text(), callback_data="plan_group_standard_30_999")],
            [InlineKeyboardButton(text=plan_group_quarter_text(), callback_data="plan_group_standard_90_2499")],
            [InlineKeyboardButton(text=btn_back_text(), callback_data="back_to_subscribe")],
            [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
        ])
        await callback_query.message.edit_text(payment_group_choose_text(), reply_markup=keyboard)

    @dp.callback_query(lambda c: c.data == "payment_pro")
    async def show_pro_options(callback_query: types.CallbackQuery):
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=plan_personal_pro_month_text(), callback_data="plan_personal_pro_30_499")],
            [InlineKeyboardButton(text=plan_personal_pro_quarter_text(), callback_data="plan_personal_pro_90_1299")],
            [InlineKeyboardButton(text=btn_back_text(), callback_data="payment_standard")],
            [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
        ])
        await callback_query.message.edit_text("PRO тарифы: максимум запросов и приоритет.", reply_markup=keyboard)

    @dp.callback_query(lambda c: c.data == "payment_topup")
    async def show_topup_options(callback_query: types.CallbackQuery):
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=plan_topup_50_text(), callback_data="plan_topup_50_49")],
            [InlineKeyboardButton(text=plan_topup_150_text(), callback_data="plan_topup_150_129")],
            [InlineKeyboardButton(text=btn_back_text(), callback_data="back_to_subscribe")],
            [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
        ])
        await callback_query.message.edit_text(payment_topup_choose_text(), reply_markup=keyboard)

    def _method_menu_for_plan(category: str, plan_code: str | None, duration_days: int | None, amount: int | None):
        rows = [[InlineKeyboardButton(text=btn_stars_method_text(), callback_data=f"pay_stars_{category}_{plan_code}_{duration_days}_{amount}")]]
        if category == "personal" and amount is not None and duration_days is not None:
            crypto_amount = _crypto_amount_from_stars(amount)
            rows.append([InlineKeyboardButton(text=btn_crypto_text(), callback_data=f"pay_crypto_user_{plan_code}_{duration_days}_{crypto_amount}_USDT")])
        rows.append([InlineKeyboardButton(text=btn_yookassa_method_text(), callback_data="payment_yookassa")])
        if category == "personal":
            back_target = "payment_pro" if plan_code == "pro" else "payment_standard"
        else:
            back_target = f"payment_{category}"
        rows.append([InlineKeyboardButton(text=btn_back_text(), callback_data=back_target)])
        rows.append([InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")])
        return InlineKeyboardMarkup(inline_keyboard=rows)

    @dp.callback_query(lambda c: c.data.startswith("plan_"))
    async def choose_payment_method(callback_query: types.CallbackQuery):
        try:
            parts = callback_query.data.split("_")
            if len(parts) != 5:
                raise ValueError("Invalid plan callback")
            _, category, plan_code, duration_days_str, amount_str = parts
            duration_days = int(duration_days_str)
            amount = int(amount_str)
            if category == "group" and callback_query.message.chat.type == "private":
                await callback_query.answer("Групповой тариф можно оформить только в групповом чате.", show_alert=True)
                return
            if category == "topup":
                # topup handled separately
                await callback_query.answer(payment_invalid_selection_text(), show_alert=True)
                return
        except (ValueError, IndexError):
            await callback_query.answer(payment_invalid_selection_text(), show_alert=True)
            return

        keyboard = _method_menu_for_plan(category, plan_code, duration_days, amount)
        await callback_query.message.edit_text(payment_method_choose_text(), reply_markup=keyboard)
        await callback_query.answer()

    @dp.callback_query(lambda c: c.data.startswith("plan_topup_"))
    async def choose_payment_method_topup(callback_query: types.CallbackQuery):
        try:
            _, _, extra_requests_str, amount_str = callback_query.data.split("_")
            extra_requests = int(extra_requests_str)
            amount = int(amount_str)
        except (ValueError, IndexError):
            await callback_query.answer(payment_invalid_selection_text(), show_alert=True)
            return

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=btn_stars_method_text(), callback_data=f"pay_stars_topup_{extra_requests}_{amount}")],
            [InlineKeyboardButton(text=btn_back_text(), callback_data="payment_topup")],
            [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
        ])
        await callback_query.message.edit_text(payment_method_choose_text(), reply_markup=keyboard)
        await callback_query.answer()

    @dp.callback_query(lambda c: c.data.startswith("pay_stars_"))
    async def create_stars_invoice(callback_query: types.CallbackQuery):
        try:
            parts = callback_query.data.split("_")
            if len(parts) < 4:
                raise ValueError("Invalid stars callback")
            category = parts[2]
            if category == "topup":
                extra_requests = int(parts[3])
                amount = int(parts[4])
                link = await payment_service.create_stars_invoice_link(
                    duration_days=None,
                    amount=amount,
                    target_id=callback_query.from_user.id,
                    target_type="topup",
                    extra_requests=extra_requests,
                )
                invoice_text = payment_topup_invoice_text(extra_requests, amount)
                back_target = "payment_topup"
            else:
                if len(parts) != 6:
                    raise ValueError("Invalid stars callback")
                plan_code = parts[3]
                duration_days = int(parts[4])
                amount = int(parts[5])
                if category == "group" and callback_query.message.chat.type == "private":
                    await callback_query.answer("Групповой тариф можно оформить только в групповом чате.", show_alert=True)
                    return
                target_type = "group" if category == "group" else "user"
                target_id = callback_query.message.chat.id if target_type == "group" else callback_query.from_user.id
                link = await payment_service.create_stars_invoice_link(
                    duration_days=duration_days,
                    amount=amount,
                    target_id=target_id,
                    target_type=target_type,
                    plan_code=plan_code,
                )
                invoice_text = payment_stars_invoice_text(duration_days, amount)
                back_target = f"payment_{category}"
        except (ValueError, IndexError):
            await callback_query.answer(payment_invalid_selection_text(), show_alert=True)
            return

        try:
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=btn_pay_text(), url=link)],
                [InlineKeyboardButton(text=btn_back_text(), callback_data=back_target)],
                [InlineKeyboardButton(text=btn_cancel_text(), callback_data="delete_message")],
            ])
            await callback_query.message.edit_text(
                invoice_text,
                reply_markup=keyboard,
            )
            await callback_query.answer()
        except Exception as e:
            logging.error(f"Error creating stars invoice link: {e}")
            await callback_query.answer(payment_invoice_failed_text(), show_alert=True)

    @dp.callback_query(lambda c: c.data.startswith("pay_crypto_"))
    async def create_crypto_invoice_for_plan(callback_query: types.CallbackQuery):
        try:
            parts = callback_query.data.split("_")
            if len(parts) != 7:
                raise ValueError("Invalid crypto callback")
            _, _, target_type, plan_code, duration_days_str, amount_str, currency = parts
        except Exception:
            await callback_query.answer(payment_invalid_selection_text(), show_alert=True)
            return

        try:
            duration_days = int(duration_days_str)
            amount = amount_str
        except Exception:
            await callback_query.answer(payment_invalid_selection_text(), show_alert=True)
            return

        if target_type != "user":
            await callback_query.answer("Crypto доступен только для персональных тарифов.", show_alert=True)
            return

        try:
            invoice = await payment_service.create_crypto_invoice(
                duration_days=duration_days,
                amount=amount,
                currency=currency,
                user_id=callback_query.from_user.id,
                plan_code=plan_code or "standard",
            )
            payment_keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=btn_pay_text(), url=invoice.bot_invoice_url)],
                [InlineKeyboardButton(text=btn_check_payment_text(), callback_data=f"check_{invoice.invoice_id}")],
                [InlineKeyboardButton(text=btn_back_text(), callback_data="payment_standard")],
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

                payload = payment_service.parse_stars_payload(payment_info.invoice_payload)
                if payload["type"] == "topup":
                    payment_service.apply_topup(payload["user_id"], payload["extra_requests"])
                    repo.record_payment_event(
                        provider="stars",
                        amount=float(payment_info.total_amount),
                        currency="XTR",
                        user_id=payload["user_id"],
                        chat_id=None,
                        target_type="topup",
                        plan_code=None,
                    )
                elif payload["type"] == "group":
                    payment_service.apply_group_subscription(
                        payload["target_id"],
                        payload["duration_days"],
                        payload["plan_code"],
                    )
                    repo.record_payment_event(
                        provider="stars",
                        amount=float(payment_info.total_amount),
                        currency="XTR",
                        user_id=None,
                        chat_id=payload["target_id"],
                        target_type="group",
                        plan_code=payload["plan_code"],
                    )
                else:
                    payment_service.apply_user_subscription(
                        payload["target_id"],
                        payload["duration_days"],
                        payload["plan_code"],
                    )
                    repo.record_payment_event(
                        provider="stars",
                        amount=float(payment_info.total_amount),
                        currency="XTR",
                        user_id=payload["target_id"],
                        chat_id=None,
                        target_type="user",
                        plan_code=payload["plan_code"],
                    )
                payment_service.mark_processed("stars", payment_id)

                if payload["type"] == "topup":
                    await bot.send_message(
                        chat_id=payload["user_id"],
                        text=f"✅ Пакет {payload['extra_requests']} запросов активирован.",
                    )
                else:
                    if payload["type"] == "group":
                        await bot.send_message(
                            chat_id=payload["target_id"],
                            text=f"✅ Групповой тариф активирован на {payload['duration_days']} дней.",
                        )
                    else:
                        await bot.send_message(
                            chat_id=payload.get("target_id", message.chat.id),
                            text=payment_stars_success_text(payload["duration_days"]),
                        )

                    if payload["type"] == "user":
                        ref_info = repo.get_referrer_info(payload["target_id"]) or {}
                        referrer_id = ref_info.get("referred_by")
                        bonus_granted = bool(ref_info.get("referral_bonus_granted"))
                        if referrer_id and not bonus_granted:
                            repo.add_extra_requests(referrer_id, config.REFERRAL_BONUS_REQUESTS)
                            repo.increment_referrals_count(referrer_id)
                            repo.mark_referral_bonus_granted(payload["target_id"])
                            await bot.send_message(
                                chat_id=referrer_id,
                                text=f"🎉 Вам начислен бонус за приглашенного пользователя: +{config.REFERRAL_BONUS_REQUESTS} запросов.",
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
                plan_code="standard",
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
            parts = payload.split(":")
            if len(parts) == 4 and parts[0] == "user":
                user_id = int(parts[1])
                duration_days = int(parts[2])
                plan_code = parts[3]
            else:
                user_id, duration_days = map(int, payload.split(":"))
                plan_code = "standard"
            payment_service.apply_user_subscription(user_id, duration_days, plan_code)
            repo.record_payment_event(
                provider="cryptopay",
                amount=float(invoice.amount),
                currency=str(invoice.asset),
                user_id=user_id,
                chat_id=None,
                target_type="user",
                plan_code=plan_code,
            )
            payment_service.mark_processed("cryptopay", payment_id)
            await callback_query.message.edit_text(payment_crypto_success_text(duration_days))
            user_data = repo.get_user(user_id)
            if user_data:
                await bot.send_message(user_id, payment_status_updated_text(user_data['subscribed_until']))
            ref_info = repo.get_referrer_info(user_id) or {}
            referrer_id = ref_info.get("referred_by")
            bonus_granted = bool(ref_info.get("referral_bonus_granted"))
            if referrer_id and not bonus_granted:
                repo.add_extra_requests(referrer_id, config.REFERRAL_BONUS_REQUESTS)
                repo.increment_referrals_count(referrer_id)
                repo.mark_referral_bonus_granted(user_id)
                await bot.send_message(
                    chat_id=referrer_id,
                    text=f"🎉 Вам начислен бонус за приглашенного пользователя: +{config.REFERRAL_BONUS_REQUESTS} запросов.",
                )
        else:
            if invoice and invoice.status:
                payment_service.set_status("cryptopay", str(invoice_id), invoice.status)
            await callback_query.answer(payment_not_found_text(), show_alert=True)
