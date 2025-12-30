import logging
from datetime import date, datetime

from aiogram import F
from aiogram.filters import Command, CommandStart

import database
import config
from handlers.response import generate_and_send_reply
from utils.goal_modes import get_goal_prompt, get_goal_title
from utils.messages import (
    limit_reached_text,
    state_active_text,
    translate_group_only_text,
    bonus_applied_text,
    bonus_already_text,
    reset_done_text,
    cancel_done_text,
    translate_reply_required_text,
    translate_empty_text,
    ai_unavailable_text,
    translate_error_text,
    welcome_text,
    subscription_expired_text,
    status_free_text,
    status_paid_text,
    bonus_line_text,
    extra_requests_line_text,
    translate_placeholder_text,
    reply_placeholder_text,
    invite_text,
    goal_menu_text,
    goal_set_text,
)


def register_user_handlers(
    dp,
    bot,
    ai_service,
    context_service,
    limits_service,
    ask_command_question: str,
    get_bot_id,
    get_ai_service,
    state_service,
    repo,
):
    def _goal_prompt_for_user(user_data) -> str:
        return get_goal_prompt(user_data.get("goal_mode") if user_data else None)

    def _resolve_ai_service(user):
        repo.add_or_update_user(user.id, user.username, user.first_name)
        user_data = repo.get_user(user.id)
        status = user_data["status"] if user_data else "free"
        return get_ai_service(status)

    @dp.message(CommandStart())
    async def send_welcome(message):
        repo.add_or_update_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
        try:
            ref_arg = message.get_args() if hasattr(message, "get_args") else ""
            if ref_arg:
                ref_id = int(ref_arg)
                if ref_id != message.from_user.id:
                    repo.set_referrer(message.from_user.id, ref_id)
        except Exception:
            pass
        await message.reply(welcome_text())

    @dp.message(Command("invite"))
    async def invite_friend(message):
        bot_info = await bot.get_me()
        link = f"https://t.me/{bot_info.username}?start={message.from_user.id}"
        await message.reply(invite_text(link, config.REFERRAL_BONUS_REQUESTS))

    @dp.message(Command("reset"))
    async def reset_conversation(message, state):
        await state.clear()
        chat_id = message.chat.id
        await context_service.clear(chat_id)
        await message.reply(reset_done_text())

    @dp.message(Command("cancel"))
    async def cancel_state(message, state):
        logging.info("Cancel state requested by user_id=%s", message.from_user.id)
        await state.clear()
        await message.reply(cancel_done_text())

    @dp.message(Command("status"))
    async def show_status(message):
        user = message.from_user
        repo.add_or_update_user(user.id, user.username, user.first_name)
        user_data = repo.get_user(user.id)
        if user_data:
            today = datetime.now().date()
            raw_status = user_data.get("status") or "free"
            status, plan_code, is_active = limits_service.resolve_user_status(user_data)
            requests_today = limits_service.get_requests_today(user_data, "private")
            limit = limits_service.get_limit_for_status(status, plan_code)
            effective_limit = limits_service.get_effective_limit(user_data, "private")
            bonus_today = effective_limit - limit
            status_message = status_free_text(requests_today, effective_limit)
            if raw_status == "paid" and user_data.get("subscribed_until"):
                expiry_raw = user_data["subscribed_until"]
                if isinstance(expiry_raw, datetime):
                    expiry_date = expiry_raw.date()
                elif isinstance(expiry_raw, date):
                    expiry_date = expiry_raw
                else:
                    expiry_date = datetime.fromisoformat(expiry_raw).date()
                remaining_days = (expiry_date - today).days
                if is_active and remaining_days >= 0:
                    status_message = status_paid_text(expiry_date.isoformat(), remaining_days, effective_limit)
                else:
                    status_message = f"{subscription_expired_text()}\n{status_free_text(requests_today, effective_limit)}"
            if bonus_today > 0:
                status_message += bonus_line_text(bonus_today)
            extra_requests = int(user_data.get("extra_requests") or 0)
            if extra_requests > 0:
                status_message += extra_requests_line_text(extra_requests)
            goal_title = get_goal_title(user_data.get("goal_mode"))
            status_message += f"\n🎯 Цель помощника: <b>{goal_title}</b>"
            await message.answer(status_message)

    @dp.message(Command("goal"))
    async def show_goal_menu(message):
        if message.chat.type != "private":
            return
        from utils.keyboards import build_goal_keyboard
        await message.reply(goal_menu_text(), reply_markup=build_goal_keyboard())

    @dp.callback_query(lambda c: c.data.startswith("goal_set_"))
    async def set_goal_mode(callback_query):
        mode = callback_query.data.replace("goal_set_", "", 1)
        repo.set_user_goal_mode(callback_query.from_user.id, mode)
        await callback_query.message.edit_text(goal_set_text(get_goal_title(mode)))
        await callback_query.answer()

    @dp.message(Command("translate"))
    async def translate_command_handler(message):
        if message.chat.type == "private":
            await message.reply(translate_group_only_text())
            return

        if not message.reply_to_message or not message.reply_to_message.text:
            await message.reply(translate_reply_required_text())
            return

        original_message = message.reply_to_message
        original_text = original_message.text

        if not original_text.strip():
            await message.reply(translate_empty_text())
            return

        prompt = (
            "Translate the following Russian text to English. Your task is to make it grammatically correct and natural-sounding in English, "
            "while preserving the original meaning as closely as possible. Do not add any extra information or change the core message. "
            "Just provide the corrected English translation.\n\n"
            f"Original text:\n\"{original_text}\"\n\n"
            "Corrected English Translation:"
        )

        try:
            user = message.from_user
            allowance = limits_service.check_allowance(user.id, "group", chat_id=message.chat.id)
            if not allowance.allowed:
                logging.warning("Limit reached user_id=%s chat_type=%s", user.id, message.chat.type)
                from utils.keyboards import build_subscribe_keyboard
                user_data = repo.get_user(user.id) or {}
                include_topup = user_data.get("status") == "paid" and user_data.get("plan_code") == "pro"
                await message.reply(
                    limit_reached_text(),
                    reply_markup=build_subscribe_keyboard(config.BONUS_REQUESTS, include_topup=include_topup),
                )
                return

            if allowance.group_plan_active:
                selected_ai_service = get_ai_service("paid")
            else:
                selected_ai_service = _resolve_ai_service(user)
            if not selected_ai_service.is_ready():
                await message.reply(ai_unavailable_text())
                return

            await generate_and_send_reply(
                bot=bot,
                ai_service=selected_ai_service,
                context_service=context_service,
                repo=repo,
                reply_message=original_message,
                prompt_text=prompt,
                history=[],
                user_id=message.from_user.id,
                context_label="group",
                command_label="/translate",
                update_context=False,
                increment_count=True,
                effective_limit=allowance.limit,
                consume_extra=allowance.consume_extra,
                placeholder_text=translate_placeholder_text(),
                allowance=allowance,
            )
        except Exception as e:
            logging.error(f"Error during /translate command for message {original_message.message_id}: {e}")
            await message.reply(translate_error_text())

    @dp.message(F.text & ~F.text.startswith("/"))
    async def generate_response(message, state):
        logging.info(
            "Incoming message user_id=%s chat_type=%s text=%s",
            message.from_user.id if message.from_user else None,
            message.chat.type,
            message.text[:200] if message.text else None,
        )
        if message.chat.type in ["group", "supergroup"] and message.text:
            if message.from_user and not message.from_user.is_bot:
                repo.add_or_update_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
            repo.log_group_message(
                message_id=message.message_id,
                chat_id=message.chat.id,
                user_id=message.from_user.id,
                username=message.from_user.username,
                message_text=message.text,
                timestamp=message.date.isoformat(),
            )

        current_state = await state.get_state()
        if current_state is not None:
            if await state_service.clear_if_expired(state):
                logging.info("Expired state cleared for user_id=%s", message.from_user.id)
            else:
                logging.info("State active for user_id=%s state=%s", message.from_user.id, current_state)
                if message.chat.type == "private":
                    await message.reply(state_active_text())
                return

        is_reply_to_bot_ask = (
            message.chat.type in ["group", "supergroup"]
            and message.reply_to_message
            and message.reply_to_message.from_user.id == get_bot_id()
            and ask_command_question in message.reply_to_message.text
        )

        if not (message.chat.type == "private" or is_reply_to_bot_ask):
            logging.info("Message ignored: not private or reply-to-ask. chat_type=%s", message.chat.type)
            return

        user = message.from_user
        repo.add_or_update_user(user.id, user.username, user.first_name)
        selected_ai_service = _resolve_ai_service(user)

        chat_id = message.chat.id if is_reply_to_bot_ask else None
        allowance = limits_service.check_allowance(user.id, message.chat.type, chat_id=chat_id)
        if not allowance.allowed:
            logging.warning("Limit reached user_id=%s chat_type=%s", user.id, message.chat.type)
            from utils.keyboards import build_subscribe_keyboard
            user_data = repo.get_user(user.id) or {}
            include_topup = user_data.get("status") == "paid" and user_data.get("plan_code") == "pro"
            await message.reply(
                limit_reached_text(),
                reply_markup=build_subscribe_keyboard(config.BONUS_REQUESTS, include_topup=include_topup),
            )
            return

        history = await context_service.get_history(message.chat.id)
        if message.chat.type == "private":
            user_data = repo.get_user(user.id) or {}
            goal_prompt = _goal_prompt_for_user(user_data)
            history = [{"role": "user", "parts": [goal_prompt]}] + history
        await generate_and_send_reply(
            bot=bot,
            ai_service=selected_ai_service,
            context_service=context_service,
            repo=repo,
            reply_message=message,
            prompt_text=message.text,
            history=history,
            user_id=user.id,
            context_label=message.chat.type,
            command_label="message",
            update_context=True,
            increment_count=True,
            effective_limit=allowance.limit,
            consume_extra=allowance.consume_extra,
            placeholder_text=reply_placeholder_text(),
            allowance=allowance,
        )

    @dp.callback_query(lambda c: c.data == "bonus_requests")
    async def bonus_requests_handler(callback_query):
        applied = repo.apply_daily_bonus(callback_query.from_user.id, config.BONUS_REQUESTS)
        if applied:
            await callback_query.answer(bonus_applied_text(config.BONUS_REQUESTS), show_alert=True)
        else:
            await callback_query.answer(bonus_already_text(), show_alert=True)
