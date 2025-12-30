import logging
from datetime import datetime, timedelta, timezone

from aiogram.filters import Command
from handlers.response import generate_and_send_reply
from utils.context_format import build_group_prompt, build_group_summary_prompt
from utils.messages import (
    limit_reached_text,
    group_only_command_text,
    group_ask_placeholder_text,
    summary_placeholder_text,
    summary_no_new_messages_text,
    summary_fallback_recent_text,
    summary_insufficient_data_text,
    summary_menu_text,
)


def register_group_handlers(dp, bot, ai_service, context_service, limits_service, ask_command_question: str, get_ai_service, repo):
    def _extract_message_text(message) -> str | None:
        if not message:
            return None
        text = message.text if hasattr(message, "text") else None
        if text:
            return text
        caption = getattr(message, "caption", None)
        if caption:
            return caption
        return None

    def _parse_summary_args(text: str):
        if not text:
            return None
        parts = text.strip().split(maxsplit=1)
        if len(parts) < 2:
            return None
        arg = parts[1].strip().lower()
        if arg in {"since", "since_me", "me", "from_me"}:
            return ("since_me", None)
        if arg.startswith("last"):
            try:
                value = int(arg.replace("last", "").strip() or "0")
                if value > 0:
                    return ("last", value)
            except Exception:
                return None
        # allow plain number as last N
        if arg.isdigit():
            return ("last", int(arg))
        # hours like 1h, 3h, 6h, 1ч
        if arg.endswith(("h", "ч")):
            num = arg[:-1]
            if num.isdigit():
                return ("hours", int(num))
        return None

    def _coverage_line(messages: list[dict]) -> str | None:
        if not messages:
            return None
        try:
            first_ts = messages[0].get("timestamp")
            last_ts = messages[-1].get("timestamp")
            return f"Покрытие: {len(messages)} сообщений, период: {first_ts} — {last_ts}"
        except Exception:
            return f"Покрытие: {len(messages)} сообщений"

    async def _run_summary(message, user, mode: str, value: int | None):
        allowance = limits_service.check_allowance(user.id, message.chat.type, chat_id=message.chat.id)
        if not allowance.allowed:
            import config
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
            user_data = repo.get_user(user.id)
            status = user_data["status"] if user_data else "free"
            selected_ai_service = get_ai_service(status)

        context_messages = []
        if mode == "since_me":
            last_user_message_id = repo.get_last_user_message_id(message.chat.id, user.id)
            if last_user_message_id is None:
                fallback_limit = 60
                context_messages = repo.get_recent_group_messages(message.chat.id, limit=fallback_limit)
                if not context_messages:
                    await message.reply(summary_insufficient_data_text())
                    return
                await message.reply(summary_fallback_recent_text(fallback_limit))
            else:
                context_messages = repo.get_group_messages_after(message.chat.id, last_user_message_id, limit=120)
                if not context_messages:
                    await message.reply(summary_no_new_messages_text())
                    return
        elif mode == "last":
            limit = max(10, min(int(value or 50), 200))
            context_messages = repo.get_recent_group_messages(message.chat.id, limit=limit)
        elif mode == "hours":
            hours = max(1, min(int(value or 1), 6))
            since = datetime.now(timezone.utc) - timedelta(hours=hours)
            context_messages = repo.get_group_messages_since(message.chat.id, since.isoformat(), limit=200)

        if not context_messages:
            await message.reply(summary_insufficient_data_text())
            return

        coverage = _coverage_line(context_messages)
        prompt = build_group_summary_prompt(
            context_messages,
            output_char_limit=900,
            max_bullets=6,
            coverage_line=coverage,
        )
        await generate_and_send_reply(
            bot=bot,
            ai_service=selected_ai_service,
            context_service=context_service,
            repo=repo,
            reply_message=message,
            prompt_text=prompt,
            history=[],
            user_id=user.id,
            context_label="group",
            command_label="/summary",
            update_context=False,
            increment_count=True,
            effective_limit=allowance.limit,
            consume_extra=allowance.consume_extra,
            placeholder_text=summary_placeholder_text(),
            allowance=allowance,
        )
    @dp.message(Command("ask"))
    async def ask_in_group(message):
        if message.chat.type in ["group", "supergroup"] and message.reply_to_message:
            original_message = message.reply_to_message
            original_text = _extract_message_text(original_message)
            if not original_text:
                await message.reply(group_only_command_text())
                return
            user = message.from_user
            allowance = limits_service.check_allowance(user.id, message.chat.type, chat_id=original_message.chat.id)
            group_plan_active = allowance.group_plan_active
            if group_plan_active:
                selected_ai_service = get_ai_service("paid")
            else:
                user_data = repo.get_user(user.id)
                status = user_data["status"] if user_data else "free"
                selected_ai_service = get_ai_service(status)

            context_messages = repo.get_contextual_messages(
                chat_id=original_message.chat.id,
                message_id=original_message.message_id,
                limit=5,
            )

            # Make sure the replied message is present in stored context.
            if original_text:
                repo.log_group_message(
                    message_id=original_message.message_id,
                    chat_id=original_message.chat.id,
                    user_id=original_message.from_user.id if original_message.from_user else 0,
                    username=original_message.from_user.username if original_message.from_user else None,
                    message_text=original_text,
                    timestamp=original_message.date.isoformat() if original_message.date else message.date.isoformat(),
                )

            question_text = build_group_prompt(context_messages, original_text)

            repo.add_or_update_user(user.id, user.username, user.first_name)

            if not allowance.allowed:
                logging.warning("Limit reached user_id=%s chat_type=%s", user.id, message.chat.type)
                from utils.keyboards import build_subscribe_keyboard
                import config
                user_data = repo.get_user(user.id) or {}
                include_topup = user_data.get("status") == "paid" and user_data.get("plan_code") == "pro"
                await message.reply(
                    limit_reached_text(),
                    reply_markup=build_subscribe_keyboard(config.BONUS_REQUESTS, include_topup=include_topup),
                )
                return
            ok = await generate_and_send_reply(
                bot=bot,
                ai_service=selected_ai_service,
                context_service=context_service,
                repo=repo,
                reply_message=original_message,
                prompt_text=question_text,
                history=[],
                user_id=user.id,
                context_label="group",
                command_label="/ask",
                update_context=False,
                increment_count=True,
                effective_limit=allowance.limit,
                consume_extra=allowance.consume_extra,
                placeholder_text=group_ask_placeholder_text(),
                allowance=allowance,
            )
            # Учет списаний централизован через allowance.apply_success в response_service

        elif message.chat.type in ["group", "supergroup"]:
            await message.reply(ask_command_question)
        else:
            await message.reply(group_only_command_text())

    @dp.message(Command("summary"))
    async def summary_in_group(message):
        if message.chat.type not in ["group", "supergroup"]:
            await message.reply(group_only_command_text())
            return

        user = message.from_user
        repo.add_or_update_user(user.id, user.username, user.first_name)
        parsed = _parse_summary_args(message.text or "")
        if parsed:
            mode, value = parsed
            await _run_summary(message, user, mode, value)
            return

        from utils.keyboards import build_summary_keyboard
        await message.reply(summary_menu_text(), reply_markup=build_summary_keyboard())

    @dp.callback_query(lambda c: c.data.startswith("summary_"))
    async def summary_menu_callback(callback_query):
        if callback_query.message.chat.type not in ["group", "supergroup"]:
            await callback_query.answer()
            return
        user = callback_query.from_user
        repo.add_or_update_user(user.id, user.username, user.first_name)
        data = callback_query.data
        if data in {"summary_label_hours", "summary_label_msgs"}:
            await callback_query.answer()
            return
        if data == "summary_since_me":
            await _run_summary(callback_query.message, user, "since_me", None)
        elif data.startswith("summary_last_"):
            value = int(data.split("_")[-1])
            await _run_summary(callback_query.message, user, "last", value)
        elif data == "summary_1h":
            await _run_summary(callback_query.message, user, "hours", 1)
        elif data == "summary_3h":
            await _run_summary(callback_query.message, user, "hours", 3)
        elif data == "summary_6h":
            await _run_summary(callback_query.message, user, "hours", 6)
        await callback_query.answer()
