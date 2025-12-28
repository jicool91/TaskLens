import logging
from datetime import datetime

from aiogram import F
from aiogram.filters import Command, CommandStart

import database
import config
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
    get_ai_service,
    state_service,
):
    def _resolve_ai_service(user):
        database.add_or_update_user(user.id, user.username, user.first_name)
        user_data = database.get_user(user.id)
        status = user_data["status"] if user_data else "free"
        return get_ai_service(status)

    @dp.message(CommandStart())
    async def send_welcome(message):
        database.add_or_update_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
        welcome_text = (
            "Привет! 👋\n\n"
            "Я — ваш персональный AI-ассистент.\n\n"
            "Вы можете общаться со мной на любую тему — <b>просто задайте вопрос прямо здесь, в чате.</b>\n\n"
            "А для управления подпиской или сброса диалога используйте команды в 'Меню' ↙️"
        )
        await message.reply(welcome_text)

    @dp.message(Command("reset"))
    async def reset_conversation(message, state):
        await state.clear()
        chat_id = message.chat.id
        await context_service.clear(chat_id)
        await message.reply("Диалог сброшен.")

    @dp.message(Command("cancel"))
    async def cancel_state(message, state):
        logging.info("Cancel state requested by user_id=%s", message.from_user.id)
        await state.clear()
        await message.reply("Текущее действие отменено.")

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

            limit = limits_service.get_limit_for_status(user_data["status"])
            effective_limit = limits_service.get_effective_limit(user_data)
            bonus_today = effective_limit - limit
            status_message = (
                f"👤 <b>Ваш статус: Бесплатный</b>\n"
                f"Использовано сегодня: <b>{requests_today} из {effective_limit}</b> запросов."
            )
            if user_data["status"] == "paid" and user_data["subscribed_until"]:
                expiry_date = datetime.fromisoformat(user_data["subscribed_until"]).date()
                remaining_days = (expiry_date - today).days
                if remaining_days >= 0:
                    status_message = (
                        "✨ <b>Ваш статус: Подписка активна</b>\n"
                        f"Действует до: <b>{expiry_date.isoformat()}</b> (осталось {remaining_days} дн.)\n"
                        f"Лимит: <b>{effective_limit}</b> запросов в день."
                    )
                else:
                    status_message = "Срок вашей подписки истек."
            if bonus_today > 0:
                status_message += f"\n🎁 Бонус на сегодня: <b>+{bonus_today}</b> запросов."
            await message.answer(status_message)

    @dp.message(Command("translate"))
    async def translate_command_handler(message):
        if message.chat.type == "private":
            await message.reply("Эта команда доступна только в групповых чатах.")
            return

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
            selected_ai_service = _resolve_ai_service(message.from_user)
            if not selected_ai_service.is_ready():
                await message.reply("К сожалению, модель AI сейчас недоступна.")
                return

            placeholder = await original_message.reply("⏳ Перевожу на английский...")

            chat_session = selected_ai_service.start_chat(history=[])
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
                database.add_or_update_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
            database.log_group_message(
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
                    await message.reply("У вас есть незавершённое действие. Напишите /cancel чтобы отменить.")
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
        database.add_or_update_user(user.id, user.username, user.first_name)
        selected_ai_service = _resolve_ai_service(user)

        if not limits_service.is_allowed(user.id):
            from utils.keyboards import build_subscribe_keyboard
            await message.reply(
                "Вы достигли дневного лимита. Нажмите /status, чтобы узнать подробности, или оформите подписку.",
                reply_markup=build_subscribe_keyboard(config.BONUS_REQUESTS),
            )
            return

        history = await context_service.get_history(message.chat.id)
        await generate_and_send_reply(
            bot=bot,
            ai_service=selected_ai_service,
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

    @dp.callback_query(lambda c: c.data == "bonus_requests")
    async def bonus_requests_handler(callback_query):
        applied = database.apply_daily_bonus(callback_query.from_user.id, config.BONUS_REQUESTS)
        if applied:
            await callback_query.answer(f"Готово! Добавлено +{config.BONUS_REQUESTS} запросов на сегодня.", show_alert=True)
        else:
            await callback_query.answer("Бонус на сегодня уже был получен.", show_alert=True)
