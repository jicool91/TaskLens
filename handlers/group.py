import logging

from aiogram.filters import Command
from handlers.response import generate_and_send_reply
from utils.messages import limit_reached_text, group_only_command_text, group_ask_placeholder_text


def register_group_handlers(dp, bot, ai_service, context_service, limits_service, ask_command_question: str, get_ai_service, repo):
    @dp.message(Command("ask"))
    async def ask_in_group(message):
        if message.chat.type in ["group", "supergroup"] and message.reply_to_message and message.reply_to_message.text:
            original_message = message.reply_to_message
            user = message.from_user
            allowance = limits_service.check_allowance(user.id, message.chat.type, chat_id=original_message.chat.id)
            group_plan_active = allowance.get("group_plan_active", False)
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

            if not context_messages:
                question_text = original_message.text
            else:
                formatted_context = ""
                for msg in context_messages:
                    user_display_name = msg["username"] or msg["first_name"] or "Unknown User"
                    formatted_context += f"{user_display_name}: {msg['message_text']}\n"

                question_text = (
                    "Проанализируй следующий диалог из группового чата:\n\n"
                    f"--- Начало диалога ---\n{formatted_context.strip()}\n--- Конец диалога ---\n\n"
                    "Основываясь на этом диалоге, дай развернутый ответ на последний вопрос. "
                    "Используй HTML-теги для форматирования: <b> для жирного, <i> для курсива, <code> для кода."
                )

            repo.add_or_update_user(user.id, user.username, user.first_name)

            if not allowance["allowed"]:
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
                increment_count=not group_plan_active,
                effective_limit=allowance["limit"],
                consume_extra=allowance.get("consume_extra", False),
                placeholder_text=group_ask_placeholder_text(),
            )
            if ok and group_plan_active:
                repo.increment_group_request_count(original_message.chat.id)

        elif message.chat.type in ["group", "supergroup"]:
            await message.reply(ask_command_question)
        else:
            await message.reply(group_only_command_text())
