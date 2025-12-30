import logging

from aiogram import types
from aiogram.filters import Command

import config
from services.payment_payloads import (
    parse_pay_stars_callback,
    parse_pay_yookassa_callback,
    parse_crypto_callback,
    parse_crypto_invoice_payload,
    parse_plan_callback,
    parse_topup_callback,
    build_yookassa_payload,
    parse_yookassa_payload,
)
from services.payment_ui import (
    build_crypto_invoice_keyboard,
    build_group_menu,
    build_method_menu_for_plan,
    build_pro_menu,
    build_standard_menu,
    build_stars_invoice_keyboard,
    build_topup_menu,
    build_topup_method_menu,
)

from utils.messages import (
    payment_choose_method_private_text,
    payment_choose_method_group_text,
    payment_delete_failed_text,
    payment_yookassa_stub_text,
    payment_yookassa_unavailable_text,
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
)


def register_payment_handlers(dp, bot, payment_service, repo):
    @dp.message(Command("subscribe"))
    async def subscribe(message: types.Message):
        text = payment_choose_method_group_text() if message.chat.type in {"group", "supergroup"} else payment_choose_method_private_text()
        await message.answer(text, reply_markup=build_standard_menu(message.chat.type))

    @dp.callback_query(lambda c: c.data == "open_subscribe")
    async def open_subscribe_handler(callback_query: types.CallbackQuery):
        text = payment_choose_method_group_text() if callback_query.message.chat.type in {"group", "supergroup"} else payment_choose_method_private_text()
        await callback_query.message.edit_text(
            text,
            reply_markup=build_standard_menu(callback_query.message.chat.type),
        )
        await callback_query.answer()

    @dp.callback_query(lambda c: c.data == "back_to_subscribe")
    async def back_to_subscribe_handler(callback_query: types.CallbackQuery):
        text = payment_choose_method_group_text() if callback_query.message.chat.type in {"group", "supergroup"} else payment_choose_method_private_text()
        await callback_query.message.edit_text(
            text,
            reply_markup=build_standard_menu(callback_query.message.chat.type),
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
            reply_markup=build_standard_menu(callback_query.message.chat.type),
        )

    @dp.callback_query(lambda c: c.data == "payment_group")
    async def show_group_options(callback_query: types.CallbackQuery):
        await callback_query.message.edit_text(payment_group_choose_text(), reply_markup=build_group_menu())

    @dp.callback_query(lambda c: c.data == "payment_pro")
    async def show_pro_options(callback_query: types.CallbackQuery):
        await callback_query.message.edit_text("PRO тарифы: максимум запросов и приоритет.", reply_markup=build_pro_menu())

    @dp.callback_query(lambda c: c.data == "payment_topup")
    async def show_topup_options(callback_query: types.CallbackQuery):
        await callback_query.message.edit_text(payment_topup_choose_text(), reply_markup=build_topup_menu())

    @dp.callback_query(lambda c: c.data.startswith("plan_"))
    async def choose_payment_method(callback_query: types.CallbackQuery):
        try:
            payload = parse_plan_callback(callback_query.data)
            category = payload["category"]
            plan_code = payload["plan_code"]
            duration_days = payload["duration_days"]
            amount = payload["amount"]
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

        await callback_query.message.edit_text(
            payment_method_choose_text(),
            reply_markup=build_method_menu_for_plan(category, plan_code, duration_days, amount),
        )
        await callback_query.answer()

    @dp.callback_query(lambda c: c.data.startswith("plan_topup_"))
    async def choose_payment_method_topup(callback_query: types.CallbackQuery):
        try:
            payload = parse_topup_callback(callback_query.data)
            extra_requests = payload["extra_requests"]
            amount = payload["amount"]
        except (ValueError, IndexError):
            await callback_query.answer(payment_invalid_selection_text(), show_alert=True)
            return

        await callback_query.message.edit_text(
            payment_method_choose_text(),
            reply_markup=build_topup_method_menu(extra_requests, amount),
        )
        await callback_query.answer()

    @dp.callback_query(lambda c: c.data.startswith("pay_stars_"))
    async def create_stars_invoice(callback_query: types.CallbackQuery):
        try:
            payload = parse_pay_stars_callback(callback_query.data)
            if payload["type"] == "topup":
                extra_requests = payload["extra_requests"]
                amount = payload["amount"]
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
                category = payload["category"]
                plan_code = payload["plan_code"]
                duration_days = payload["duration_days"]
                amount = payload["amount"]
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
            await callback_query.message.edit_text(
                invoice_text,
                reply_markup=build_stars_invoice_keyboard(link, back_target),
            )
            await callback_query.answer()
        except Exception as e:
            logging.error(f"Error creating stars invoice link: {e}")
            await callback_query.answer(payment_invoice_failed_text(), show_alert=True)

    @dp.callback_query(lambda c: c.data.startswith("pay_yk_"))
    async def create_yookassa_invoice(callback_query: types.CallbackQuery):
        try:
            payload = parse_pay_yookassa_callback(callback_query.data)
            category = payload["category"]
            plan_code = payload["plan_code"]
            duration_days = payload["duration_days"]
            amount = payload["amount"]
            if category == "group" and callback_query.message.chat.type == "private":
                await callback_query.answer("Групповой тариф можно оформить только в групповом чате.", show_alert=True)
                return
        except (ValueError, IndexError):
            await callback_query.answer(payment_invalid_selection_text(), show_alert=True)
            return

        if not config.YOOKASSA_PROVIDER_TOKEN:
            await callback_query.answer(payment_yookassa_unavailable_text(), show_alert=True)
            return
        token = config.YOOKASSA_PROVIDER_TOKEN or ""
        token_mode = "test" if token.startswith("test_") else "live" if token.startswith("live_") else "unknown"
        logging.info(
            "YooKassa token check: present=%s mode=%s length=%s bot_id=%s",
            bool(token),
            token_mode,
            len(token),
            callback_query.bot.id if callback_query.bot else None,
        )

        target_type = "group" if category == "group" else "user"
        target_id = callback_query.message.chat.id if target_type == "group" else callback_query.from_user.id
        yk_payload = build_yookassa_payload(
            target_type=target_type,
            target_id=target_id,
            duration_days=duration_days,
            plan_code=plan_code,
        )
        amount_rub = int(round(amount * config.STAR_RUB_RATE))
        amount_rub = max(1, amount_rub)
        prices = [types.LabeledPrice(label=f"Подписка {duration_days} дней", amount=amount_rub * 100)]
        try:
            await bot.send_invoice(
                chat_id=callback_query.from_user.id,
                title="Премиум подписка",
                description=f"Оплата подписки на {duration_days} дней.",
                payload=yk_payload,
                provider_token=config.YOOKASSA_PROVIDER_TOKEN,
                currency="RUB",
                prices=prices,
            )
            await callback_query.answer("Счет отправлен вам в личные сообщения.", show_alert=True)
        except Exception as e:
            logging.error(f"Error creating YooKassa invoice: {e}")
            await callback_query.answer(payment_invoice_failed_text(), show_alert=True)

    @dp.callback_query(lambda c: c.data.startswith("pay_crypto_"))
    async def create_crypto_invoice_for_plan(callback_query: types.CallbackQuery):
        try:
            payload = parse_crypto_callback(callback_query.data)
            target_type = payload["target_type"]
            plan_code = payload["plan_code"]
            duration_days = payload["duration_days"]
            amount = payload["amount"]
            currency = payload["currency"]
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
            await callback_query.message.edit_text(
                payment_invoice_created_text(amount, currency),
                reply_markup=build_crypto_invoice_keyboard(invoice.bot_invoice_url, invoice.invoice_id, "payment_standard"),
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
        elif currency == "RUB":
            try:
                provider_charge_id = payment_info.provider_payment_charge_id or payment_info.telegram_payment_charge_id
                if not provider_charge_id:
                    await bot.send_message(chat_id=message.chat.id, text=payment_processing_error_text())
                    return
                if payment_service.is_processed("yookassa", provider_charge_id):
                    await bot.send_message(chat_id=message.chat.id, text=payment_already_processed_text())
                    return

                payload = parse_yookassa_payload(payment_info.invoice_payload)
                if payload["type"] == "group":
                    payment_service.apply_group_subscription(
                        payload["target_id"],
                        payload["duration_days"],
                        payload["plan_code"],
                    )
                    repo.record_payment_event(
                        provider="yookassa",
                        amount=float(payment_info.total_amount) / 100,
                        currency="RUB",
                        user_id=None,
                        chat_id=payload["target_id"],
                        target_type="group",
                        plan_code=payload["plan_code"],
                    )
                    await bot.send_message(
                        chat_id=payload["target_id"],
                        text=f"✅ Групповой тариф активирован на {payload['duration_days']} дней.",
                    )
                else:
                    payment_service.apply_user_subscription(
                        payload["target_id"],
                        payload["duration_days"],
                        payload["plan_code"],
                    )
                    repo.record_payment_event(
                        provider="yookassa",
                        amount=float(payment_info.total_amount) / 100,
                        currency="RUB",
                        user_id=payload["target_id"],
                        chat_id=None,
                        target_type="user",
                        plan_code=payload["plan_code"],
                    )
                    user_data = repo.get_user(payload["target_id"])
                    if user_data:
                        await bot.send_message(
                            payload["target_id"],
                            payment_status_updated_text(user_data["subscribed_until"]),
                        )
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
                payment_service.mark_processed("yookassa", provider_charge_id)
            except Exception as e:
                logging.error(f"Error processing YooKassa payment payload: {payment_info.invoice_payload} - {e}")
                await bot.send_message(chat_id=message.chat.id, text=payment_processing_error_text())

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
            await callback_query.message.edit_text(
                payment_invoice_created_text(amount, currency),
                reply_markup=build_crypto_invoice_keyboard(invoice.bot_invoice_url, invoice.invoice_id, "crypto_subscribe"),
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

            payload = parse_crypto_invoice_payload(invoice.payload)
            user_id = payload["user_id"]
            duration_days = payload["duration_days"]
            plan_code = payload["plan_code"]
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
