import logging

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
)


def register_group_handlers(dp, bot, ai_service, context_service, limits_service, ask_command_question: str, get_ai_service, repo):
    @dp.message(Command("ask"))
    async def ask_in_group(message):
        if message.chat.type in ["group", "supergroup"] and message.reply_to_message and message.reply_to_message.text:
            original_message = message.reply_to_message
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

            question_text = build_group_prompt(context_messages, original_message.text)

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

        last_user_message_id = repo.get_last_user_message_id(message.chat.id, user.id)
        summary_limit = 120
        fallback_limit = 60
        if last_user_message_id is None:
            context_messages = repo.get_recent_group_messages(message.chat.id, limit=fallback_limit)
            if not context_messages:
                await message.reply(summary_insufficient_data_text())
                return
            await message.reply(summary_fallback_recent_text(fallback_limit))
        else:
            context_messages = repo.get_group_messages_after(message.chat.id, last_user_message_id, limit=summary_limit)
            if not context_messages:
                await message.reply(summary_no_new_messages_text())
                return

        prompt = build_group_summary_prompt(context_messages)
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
