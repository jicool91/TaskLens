import logging
from datetime import datetime

from aiogram.filters import Command, CommandStart

import database
from handlers.response import generate_and_send_reply
from utils.text import sanitize_html


def register_user_handlers(
    dp,
    bot,
    ai_service,
    context_service,
    limits_service,
    ask_command_question: str,
    get_bot_id,
):
    @dp.message(CommandStart())
    async def send_welcome(message):
        database.add_or_update_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
        welcome_text = (
            "Привет! 👋\n\n"
            "Я — ваш персональный AI-ассистент.\n\n"
            "Вы можете общаться со мной на любую тему — **просто задайте вопрос прямо здесь, в чате.**\n\n"
            "А для управления подпиской или сброса диалога используйте команды в 'Меню' ↙️"
        )
        await message.reply(welcome_text, parse_mode="Markdown")

    @dp.message(Command("reset"))
    async def reset_conversation(message, state):
        await state.clear()
        chat_id = message.chat.id
        await context_service.clear(chat_id)
        await message.reply("Диалог сброшен.")

    @dp.message(Command("status"))
    async def show_status(message):
        user = message.from_user
        database.add_or_update_user(user.id, user.username, user.first_name)
        user_data = database.get_user(user.id)
        if user_data:
            today = datetime.now().date()
            requests_today = 0
            if "last_request_date" in user_data and user_data["last_request_date"]:
                last_request_date = datetime.fromisoformat(user_data["last_request_date"]).date()
                if last_request_date == today:
                    requests_today = user_data["daily_requests"]

            status_message = f"👤 **Ваш статус: Бесплатный**\nИспользовано сегодня: **{requests_today} из {limits_service.free_tier_limit}** запросов."
            if user_data["status"] == "paid" and user_data["subscribed_until"]:
                expiry_date = datetime.fromisoformat(user_data["subscribed_until"]).date()
                remaining_days = (expiry_date - today).days
                if remaining_days >= 0:
                    status_message = f"✨ **Ваш статус: Подписка активна**\nДействует до: **{expiry_date.isoformat()}** (осталось {remaining_days} дн.)"
                else:
                    status_message = "Срок вашей подписки истек."
            await message.answer(status_message, parse_mode="Markdown")

    @dp.message(Command("translate"))
    async def translate_command_handler(message):
        if not message.reply_to_message or not message.reply_to_message.text:
            await message.reply("Чтобы перевести, используйте эту команду в ответ на сообщение.")
            return

        original_message = message.reply_to_message
        original_text = original_message.text

        if not original_text.strip():
            await message.reply("Не могу перевести пустое сообщение.")
            return

        prompt = (
            "Translate the following Russian text to English. Your task is to make it grammatically correct and natural-sounding in English, "
            "while preserving the original meaning as closely as possible. Do not add any extra information or change the core message. "
            "Just provide the corrected English translation.\n\n"
            f"Original text:\n\"{original_text}\"\n\n"
            "Corrected English Translation:"
        )

        placeholder = None
        try:
            if not ai_service.is_ready():
                await message.reply("К сожалению, модель AI сейчас недоступна.")
                return

            placeholder = await original_message.reply("⏳ Перевожу на английский...")

            chat_session = ai_service.start_chat(history=[])
            if chat_session is None:
                await placeholder.edit_text("К сожалению, модель AI сейчас недоступна.")
                return

            response = await chat_session.send_message_async(prompt)
            translated_text = sanitize_html(response.text)

            if not translated_text.strip():
                await placeholder.edit_text("Не удалось получить перевод.")
                return

            await placeholder.edit_text(translated_text)

        except Exception as e:
            logging.error(f"Error during /translate command for message {original_message.message_id}: {e}")
            if placeholder:
                await placeholder.edit_text("Произошла ошибка во время перевода.")
            else:
                await message.reply("Произошла ошибка во время перевода.")

    @dp.message()
    async def generate_response(message, state):
        if message.chat.type in ["group", "supergroup"] and message.text:
            if message.from_user and not message.from_user.is_bot:
                database.add_or_update_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
            database.log_group_message(
                message_id=message.message_id,
                chat_id=message.chat.id,
                user_id=message.from_user.id,
                username=message.from_user.username,
                message_text=message.text,
                timestamp=message.date.isoformat(),
            )

        if await state.get_state() is not None:
            return

        is_reply_to_bot_ask = (
            message.chat.type in ["group", "supergroup"]
            and message.reply_to_message
            and message.reply_to_message.from_user.id == get_bot_id()
            and ask_command_question in message.reply_to_message.text
        )

        if not (message.chat.type == "private" or is_reply_to_bot_ask):
            return

        user = message.from_user
        database.add_or_update_user(user.id, user.username, user.first_name)

        if not limits_service.is_allowed(user.id):
            await message.reply("Вы достигли дневного лимита. Нажмите /status, чтобы узнать подробности, или /subscribe для оформления подписки.")
            return

        history = await context_service.get_history(message.chat.id)
        await generate_and_send_reply(
            bot=bot,
            ai_service=ai_service,
            context_service=context_service,
            reply_message=message,
            prompt_text=message.text,
            history=history,
            user_id=user.id,
            context_label=message.chat.type,
            command_label="message",
            update_context=True,
            increment_count=True,
            placeholder_text="⏳ Генерирую ответ...",
        )
