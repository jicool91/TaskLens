from aiogram.filters import Command

import database
from handlers.response import generate_and_send_reply
from utils.messages import limit_reached_text


def register_group_handlers(dp, bot, ai_service, context_service, limits_service, ask_command_question: str, get_ai_service):
    @dp.message(Command("ask"))
    async def ask_in_group(message):
        if message.chat.type in ["group", "supergroup"] and message.reply_to_message and message.reply_to_message.text:
            original_message = message.reply_to_message
            user = message.from_user
            user_data = database.get_user(user.id)
            status = user_data["status"] if user_data else "free"
            selected_ai_service = get_ai_service(status)

            context_messages = database.get_contextual_messages(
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

            database.add_or_update_user(user.id, user.username, user.first_name)

            if not limits_service.is_allowed(user.id):
                from utils.keyboards import build_subscribe_keyboard
                import config
                await message.reply(
                    limit_reached_text(),
                    reply_markup=build_subscribe_keyboard(config.BONUS_REQUESTS),
                )
                return

            await generate_and_send_reply(
                bot=bot,
                ai_service=selected_ai_service,
                context_service=context_service,
                reply_message=original_message,
                prompt_text=question_text,
                history=[],
                user_id=user.id,
                context_label="group",
                command_label="/ask",
                update_context=False,
                increment_count=True,
                placeholder_text="⏳ Собираю контекст и генерирую ответ...",
            )

        elif message.chat.type in ["group", "supergroup"]:
            await message.reply(ask_command_question)
        else:
            await message.reply("Эта команда предназначена для групповых чатов. В личных сообщениях просто пишите свой вопрос.")
