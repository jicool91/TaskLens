import asyncio
import logging
import logging.handlers # New import for RotatingFileHandler
import os
import re # For HTML sanitization
import time
import json
from datetime import datetime, timedelta

# Third-party libraries
import google.generativeai as genai
from aiogram import Bot, Dispatcher, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode, ChatAction
from aiogram.filters import Command, CommandStart
from aiogram.types import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv
from aiocryptopay import AioCryptoPay, Networks

# Local application imports
import database
from context_store import ContextStore

def sanitize_html(text: str) -> str:
    """
    Cleans up AI-generated text to be safe and readable for Telegram HTML mode.
    - Converts common Markdown to HTML.
    - Removes unsupported HTML tags.
    - Collapses excessive newlines.
    """
    if not isinstance(text, str):
        return ""
        
    # 1. Convert common Markdown to HTML
    text = re.sub(r'\*\*(.*?)\*\*', r'<b>\\1</b>', text)
    text = re.sub(r'\*(.*?)\*', r'<i>\\1</i>', text)

    # 2. Handle specific unsupported block tags by replacing them with newlines
    unsupported_block_tags = ['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'div', 'ul', 'ol', 'li', 'blockquote']
    for tag in unsupported_block_tags:
        text = re.sub(rf'<\s*/\s*{tag}\s*>', '\n', text, flags=re.IGNORECASE)
        text = re.sub(rf'<\s*{tag}[^>]*>', '', text, flags=re.IGNORECASE)
    
    # 3. Strip any other tags that are not explicitly allowed by Telegram
    allowed_tags = ['b', 'strong', 'i', 'em', 'u', 's', 'strike', 'del', 'pre', 'code', 'a', 'span']
    # This regex finds any tag that is NOT in the allowed list and removes it.
    allowed_pattern = "|".join(allowed_tags)
    pattern = re.compile(rf'</?(?!({allowed_pattern}))\w+\b[^>]*>', re.IGNORECASE)
    text = pattern.sub('', text)

    # 4. Collapse excessive newlines
    text = re.sub(r'\n{3,}', '\n\n', text.strip())
    
    return text

# --- Constants ---
FREE_TIER_LIMIT = 5
ADMIN_ID = 6082666805

# --- Pricing Constants (for Gemini 2.5 Flash) ---
# Prices are per 1,000,000 tokens in USD
GEMINI_FLASH_INPUT_PRICE_PER_MIL = 0.30  # USD
GEMINI_FLASH_OUTPUT_PRICE_PER_MIL = 2.50 # USD
MODEL_NAME = "models/gemini-2.5-flash"
LOG_SUCCESS = os.getenv("LOG_SUCCESS", "false").lower() in {"1", "true", "yes", "on"}
LOG_SUCCESS_SAMPLE_RATE = float(os.getenv("LOG_SUCCESS_SAMPLE_RATE", "0.1"))

# Configure logging with file rotation
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

# Define a common formatter
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')

# File handler with rotation
file_handler = logging.handlers.RotatingFileHandler(
    os.path.join(LOG_DIR, 'bot.log'),
    maxBytes=5 * 1024 * 1024, # 5 MB
    backupCount=5
)
file_handler.setFormatter(formatter)

# Console handler
console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)

# Get the root logger and add handlers
root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO) # Set default level for all handlers
root_logger.addHandler(file_handler)
root_logger.addHandler(console_handler)

# Load environment variables from .env file
load_dotenv()

# Load secrets from environment variables
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
CRYPTO_PAY_TOKEN = os.getenv("CRYPTO_PAY_TOKEN")
REDIS_URL = os.getenv("REDIS_URL")
CONTEXT_TTL_SECONDS = int(os.getenv("CONTEXT_TTL_SECONDS", "21600"))

# --- Essential Checks ---
if not all([TELEGRAM_BOT_TOKEN, GEMINI_API_KEY, CRYPTO_PAY_TOKEN]):
    raise ValueError("One or more environment variables are missing.")


# --- FSM States ---
class GrantPremiumStates(StatesGroup):
    waiting_for_identifier = State()
    waiting_for_days = State()

# --- Bot and Services Initialization ---
storage = MemoryStorage()
bot = Bot(
    token=TELEGRAM_BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher(storage=storage)
cryptopay = AioCryptoPay(token=CRYPTO_PAY_TOKEN, network=Networks.MAIN_NET)


# --- Gemini AI Configuration ---
model = None
try:
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel(model_name=MODEL_NAME)
    logging.info("Gemini model configured successfully.")
except Exception as e:
    logging.error(f"Failed to configure Gemini: {e}")


# --- Conversation History ---
MAX_HISTORY_LENGTH = 6
context_store = ContextStore(
    max_length=MAX_HISTORY_LENGTH,
    ttl_seconds=CONTEXT_TTL_SECONDS,
    redis_url=REDIS_URL
)


# --- Bot commands setup (for the menu) ---
async def set_user_menus(bot: Bot):
    # Commands visible in all private chats
    private_chat_commands = [
        BotCommand(command="/subscribe", description="💎 Оформить подписку"),
        BotCommand(command="/status", description="👤 Посмотреть статус"),
        BotCommand(command="/reset", description="🔄 Начать новый диалог"),
    ]
    await bot.set_my_commands(private_chat_commands, scope=types.BotCommandScopeAllPrivateChats())

    # Commands visible in all group chats
    group_chat_commands = [
        BotCommand(command="/ask", description="❓ Задать вопрос AI (в группе)"),
        BotCommand(command="/translate", description="🇬🇧 Перевести на английский"),
    ]
    await bot.set_my_commands(group_chat_commands, scope=types.BotCommandScopeAllGroupChats())

    # Admin commands (visible only to ADMIN_ID in their private chat)
    # This list should include all user commands + admin-specific ones
    admin_commands = private_chat_commands + group_chat_commands + [ # Combine for admin view
        BotCommand(command="/admin_grant_premium", description="👑 Выдать премиум"),
        BotCommand(command="/admin_stats", description="📊 Статистика")
    ]
    # For admin, set the commands for their specific chat, overriding others.
    await bot.set_my_commands(admin_commands, scope=types.BotCommandScopeChat(chat_id=ADMIN_ID))

# A unique phrase to identify the bot's question for replies
ASK_COMMAND_QUESTION = "Что вы хотите спросить у AI?"
BOT_ID = 0 # Will be set at startup

@dp.message(Command("translate"))
async def translate_command_handler(message: types.Message):
    """
    Translates the replied-to message to English.
    """
    if not message.reply_to_message or not message.reply_to_message.text:
        await message.reply("Чтобы перевести, используйте эту команду в ответ на сообщение.")
        return

    original_message = message.reply_to_message
    original_text = original_message.text

    # Basic check to avoid translating very short or non-text messages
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
        placeholder = await original_message.reply("⏳ Перевожу на английский...")
        
        chat_session = model.start_chat(history=[])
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


@dp.message(Command("ask"))
def log_ai_success(event: dict) -> None:
    if not LOG_SUCCESS:
        return
    if LOG_SUCCESS_SAMPLE_RATE < 1.0:
        # simple sampling gate
        if (hash(f"{event.get('chat_id')}:{event.get('message_id')}") % 1000) / 1000.0 > LOG_SUCCESS_SAMPLE_RATE:
            return
    logging.info(json.dumps(event, ensure_ascii=False))


async def ask_in_group(message: types.Message):
    """
    Handles the /ask command with proper branching logic and context gathering.
    """
    start_time = time.monotonic()
    # Case 1: /ask is a reply to another message in a group
    if message.chat.type in ['group', 'supergroup'] and message.reply_to_message and message.reply_to_message.text:
        original_message = message.reply_to_message
        user = message.from_user  # The user who typed /ask

        # --- NEW: Get and format context ---
        context_messages = database.get_contextual_messages(
            chat_id=original_message.chat.id,
            message_id=original_message.message_id,
            limit=5  # Get last 5 messages for context
        )

        if not context_messages:
            # Fallback if no history is found for some reason
            question_text = original_message.text
        else:
            formatted_context = ""
            for msg in context_messages:
                user_display_name = msg['username'] or msg['first_name'] or "Unknown User"
                formatted_context += f"{user_display_name}: {msg['message_text']}\n"
            
            question_text = (
                "Проанализируй следующий диалог из группового чата:\n\n"
                f"--- Начало диалога ---\n{formatted_context.strip()}\n--- Конец диалога ---\n\n"
                "Основываясь на этом диалоге, дай развернутый ответ на последний вопрос. "
                "Используй HTML-теги для форматирования: <b> для жирного, <i> для курсива, <code> для кода."
            )
        # --- END NEW ---

        # --- Start of Duplicated Logic ---
        database.add_or_update_user(user.id, user.username, user.first_name)
        user_data = database.get_user(user.id)

        # Tier Limit Check
        if user_data and user_data['status'] == 'free':
            today = datetime.now().date().isoformat()
            if user_data['last_request_date'] == today and user_data['daily_requests'] >= FREE_TIER_LIMIT:
                await message.reply("Вы достигли дневного лимита. Нажмите /status или /subscribe.")
                return
        
        if not model:
            await message.reply("К сожалению, модель AI сейчас недоступна.")
            return

        placeholder_message = None
        full_response_text = ""
        try:
            placeholder_message = await original_message.reply("⏳ Собираю контекст и генерирую ответ...")
            
            # We don't use the regular conversation history for this, as we've built a specific context
            chat_session = model.start_chat(history=[]) 
            response_stream = await chat_session.send_message_async(question_text, stream=True)

            async for chunk in response_stream:
                if hasattr(chunk, 'text'):
                    full_response_text += chunk.text
            
            # Sanitize the HTML before sending
            full_response_text = sanitize_html(full_response_text)
            
            if not full_response_text.strip():
                await bot.edit_message_text(
                    chat_id=original_message.chat.id, message_id=placeholder_message.message_id,
                    text="К сожалению, не удалось сгенерировать содержательный ответ."
                )
                return

            # Splitting and sending logic
            MAX_MESSAGE_LENGTH = 4096
            first_chunk = full_response_text[:MAX_MESSAGE_LENGTH]
            if len(full_response_text) > MAX_MESSAGE_LENGTH:
                last_newline = first_chunk.rfind('\n')
                if last_newline != -1:
                    first_chunk = full_response_text[:last_newline]
            
            await bot.edit_message_text(
                chat_id=original_message.chat.id,
                message_id=placeholder_message.message_id,
                text=first_chunk
            )

            remaining_text = full_response_text[len(first_chunk):].strip()
            while remaining_text:
                next_chunk = remaining_text[:MAX_MESSAGE_LENGTH]
                if len(remaining_text) > MAX_MESSAGE_LENGTH:
                    last_newline = next_chunk.rfind('\n')
                    if last_newline != -1:
                        next_chunk = remaining_text[:last_newline]
                await original_message.reply(next_chunk)
                remaining_text = remaining_text[len(next_chunk):].strip()

            # Token counting and history update
            if full_response_text:
                try:
                    usage = response_stream.usage_metadata
                    prompt_tokens = usage.prompt_token_count
                    completion_tokens = usage.total_token_count - prompt_tokens
                    cost = ((prompt_tokens / 1_000_000 * GEMINI_FLASH_INPUT_PRICE_PER_MIL) +
                            (completion_tokens / 1_000_000 * GEMINI_FLASH_OUTPUT_PRICE_PER_MIL))
                    database.update_token_usage(prompt_tokens, completion_tokens, cost)
                    elapsed_ms = int((time.monotonic() - start_time) * 1000)
                    log_ai_success({
                        "event": "ai_response_ok",
                        "context": "group",
                        "command": "/ask",
                        "model": MODEL_NAME,
                        "chat_id": original_message.chat.id,
                        "user_id": user.id,
                        "message_id": original_message.message_id,
                        "prompt_tokens": prompt_tokens,
                        "completion_tokens": completion_tokens,
                        "cost_usd": round(cost, 6),
                        "response_chars": len(full_response_text),
                        "elapsed_ms": elapsed_ms,
                    })
                except Exception as e:
                    logging.error(f"Failed to update token usage: {e}")

                # We don't update the regular conversation history for this kind of interaction
                # to avoid polluting the private chat context.
                database.increment_request_count(user.id)

        except genai.types.StopCandidateException as e:
            logging.warning(f"Response for chat_id {original_message.chat.id} was blocked: {e}")
            error_text = "Мой ответ был заблокирован из-за политики безопасности. Пожалуйста, переформулируйте ваш запрос."
            if placeholder_message:
                await bot.edit_message_text(chat_id=original_message.chat.id, message_id=placeholder_message.message_id, text=error_text)
            else:
                await original_message.reply(error_text)
        except Exception as e:
            logging.error(f"Error processing Gemini request for chat_id {original_message.chat.id}: {e}")
            error_text = "Произошла ошибка при обращении к AI. Попробуйте сбросить диалог командой /reset."
            if placeholder_message:
                await bot.edit_message_text(chat_id=original_message.chat.id, message_id=placeholder_message.message_id, text=error_text)
            else:
                await original_message.reply(error_text)
        # --- End of Duplicated Logic ---

    # Case 2: /ask is a standalone command in a group
    elif message.chat.type in ['group', 'supergroup']:
        await message.reply(ASK_COMMAND_QUESTION)
        
    # Case 3: /ask is in a private chat
    else:
        await message.reply("Эта команда предназначена для групповых чатов. В личных сообщениях просто пишите свой вопрос.")

# --- Payment Handlers ---
@dp.message(Command("subscribe"))
async def subscribe(message: types.Message):
    """
    Shows the main subscription menu, allowing users to choose a payment method.
    """
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 ЮKassa", callback_data="payment_yookassa")],
        [InlineKeyboardButton(text="⭐ Telegram Stars", callback_data="payment_stars")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="delete_message")]
    ])
    await message.answer(
        "Выберите способ оплаты:",
        reply_markup=keyboard
    )

@dp.callback_query(lambda c: c.data == 'back_to_subscribe')
async def back_to_subscribe_handler(callback_query: types.CallbackQuery):
    """Handles the 'Back' button, returning to the main payment method selection."""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 ЮKassa", callback_data="payment_yookassa")],
        [InlineKeyboardButton(text="⭐ Telegram Stars", callback_data="payment_stars")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="delete_message")]
    ])
    await callback_query.message.edit_text(
        "Выберите способ оплаты:",
        reply_markup=keyboard
    )

@dp.callback_query(lambda c: c.data == 'delete_message')
async def delete_message_handler(callback_query: types.CallbackQuery):
    """Deletes the message this callback is attached to."""
    try:
        await callback_query.message.delete()
        await callback_query.answer()
    except Exception as e:
        logging.error(f"Error deleting message: {e}")
        await callback_query.answer("Не удалось удалить сообщение.", show_alert=True)



@dp.callback_query(lambda c: c.data == 'payment_yookassa')
async def show_yookassa_options(callback_query: types.CallbackQuery):
    """Shows the Yookassa payment options."""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="1 неделя - 99Р", callback_data="yukassa_stub_week")],
        [InlineKeyboardButton(text="1 месяц - 299Р", callback_data="yukassa_stub_month")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_subscribe")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="delete_message")]
    ])
    await callback_query.message.edit_text(
        "Выберите тариф ЮKassa:",
        reply_markup=keyboard
    )

@dp.callback_query(lambda c: c.data.startswith('yukassa_stub_'))
async def yukassa_stub(callback_query: types.CallbackQuery):
    """A temporary stub for the Yukassa integration."""
    await callback_query.answer("Эта функция скоро будет доступна!", show_alert=True)



@dp.callback_query(lambda c: c.data == 'crypto_subscribe')
async def show_crypto_options(callback_query: types.CallbackQuery):
    """Shows the available crypto subscription plans."""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="1 месяц - 3 USDT", callback_data="subscribe_30_3_USDT")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_subscribe")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="delete_message")]
    ])
    # Edit the existing message to show the crypto plans
    await callback_query.message.edit_text("Выберите тарифный план:", reply_markup=keyboard)


@dp.callback_query(lambda c: c.data == 'payment_stars')
async def show_stars_options(callback_query: types.CallbackQuery):
    """Shows the Telegram Stars payment options."""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="1 неделя - 49 звезд", callback_data="stars_7_49")],
        [InlineKeyboardButton(text="1 месяц - 199 звезд", callback_data="stars_30_199")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_subscribe")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="delete_message")]
    ])
    await callback_query.message.edit_text(
        "Выберите тариф Telegram Stars:",
        reply_markup=keyboard
    )

@dp.callback_query(lambda c: c.data.startswith('stars_'))
async def create_stars_invoice(callback_query: types.CallbackQuery):
    """Creates an invoice for a Telegram Stars payment."""
    try:
        _, duration_days_str, amount_str = callback_query.data.split('_')
        duration_days = int(duration_days_str)
        amount = int(amount_str)
    except (ValueError, IndexError):
        await callback_query.answer("Invalid selection.", show_alert=True)
        return

    payload = f"stars_{duration_days}_{callback_query.from_user.id}"
    
    prices = [LabeledPrice(label=f"Подписка на {duration_days} дней", amount=amount)]

    try:
        link = await bot.create_invoice_link(
            title="Премиум подписка",
            description=f"Оплата подписки на {duration_days} дней за {amount} Telegram звезд.",
            payload=payload,
            provider_token="",  # No provider token for Stars
            currency="XTR",
            prices=prices
        )

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔗 Оплатить", url=link)],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="payment_stars")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="delete_message")]
        ])

        await callback_query.message.edit_text(
            f"Подписка на {duration_days} дней за {amount} Telegram звезд. Нажмите кнопку ниже, чтобы оплатить:",
            reply_markup=keyboard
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
        # It's a Stars payment
        try:
            _, duration_days_str, user_id_str = payment_info.invoice_payload.split('_')
            duration_days = int(duration_days_str)
            user_id = int(user_id_str)

            database.update_user_subscription(user_id, 'paid', duration_days)
            
            await bot.send_message(
                chat_id=user_id,
                text=f"✅ Оплата звездами прошла успешно! Вам выдана подписка на {duration_days} дней."
            )
            
        except (ValueError, IndexError) as e:
            logging.error(f"Error processing successful stars payment with payload: {payment_info.invoice_payload} - {e}")
            await bot.send_message(
                chat_id=message.chat.id,
                text="Произошла ошибка при обработке вашего платежа. Обратитесь в поддержку."
            )
    else:
        # Potentially handle other currencies like from CryptoPay here if needed
        pass



@dp.callback_query(lambda c: c.data.startswith('subscribe_'))
async def process_subscription(callback_query: types.CallbackQuery):
    """Creates a payment invoice when a subscription plan is selected."""
    logging.info(f"Processing subscription callback: {callback_query.data}")
    _, duration, amount, currency = callback_query.data.split('_')
    payload = f"{callback_query.from_user.id}:{duration}"
    
    try:
        invoice = await cryptopay.create_invoice(asset=currency, amount=float(amount), payload=payload, expires_in=900)
        
        payment_keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔗 Оплатить", url=invoice.bot_invoice_url)],
            [InlineKeyboardButton(text="✅ Проверить оплату", callback_data=f"check_{invoice.invoice_id}")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="crypto_subscribe")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="delete_message")]
        ])
        await callback_query.message.edit_text(
            f"Счет на {amount} {currency} создан.", 
            reply_markup=payment_keyboard
        )

    except Exception as e:
        logging.error(f"Error creating invoice: {e}")
        await callback_query.message.answer("Не удалось создать счет. Попробуйте позже.")
    
    await callback_query.answer()

@dp.callback_query(lambda c: c.data.startswith('check_'))
async def process_check_payment(callback_query: types.CallbackQuery):
    """Checks if an invoice has been paid."""
    logging.info(f"Processing check_payment callback: {callback_query.data}")
    invoice_id = int(callback_query.data.split('_')[1])
    invoice = await cryptopay.get_invoices(invoice_ids=invoice_id)
    
    if invoice and invoice.status == 'paid':
        payload = invoice.payload
        user_id, duration_days = map(int, payload.split(':'))
        database.update_user_subscription(user_id, 'paid', duration_days)
        await callback_query.message.edit_text(f"✅ Оплата прошла успешно! Вам выдана подписка на {duration_days} дней.")
        user_data = database.get_user(user_id)
        if user_data:
             await bot.send_message(user_id, f"Ваш статус обновлен. Подписка действует до {user_data['subscribed_until']}.")
    else:
        await callback_query.answer(
            "❌ Платёж не найден.\\n"
            "Убедитесь, что транзакция завершена, и попробуйте проверить снова через пару минут.\\n"
            "Если проблема сохранится, обратитесь в поддержку.",
            show_alert=True
        )




# --- Standard Command Handlers ---
@dp.message(CommandStart())
async def send_welcome(message: types.Message):
    database.add_or_update_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    welcome_text = (
        "Привет! 👋\n\n"
        "Я — ваш персональный AI-ассистент.\n\n"
        "Вы можете общаться со мной на любую тему — **просто задайте вопрос прямо здесь, в чате.**\n\n"
        "А для управления подпиской или сброса диалога используйте команды в 'Меню' ↙️"
    )
    await message.reply(welcome_text, parse_mode="Markdown")

@dp.message(Command("reset"))
async def reset_conversation(message: types.Message, state: FSMContext):
    await state.clear()
    chat_id = message.chat.id
    await context_store.clear(chat_id)
    await message.reply("Диалог сброшен.")

@dp.message(Command("status"))
async def show_status(message: types.Message):
    user = message.from_user
    database.add_or_update_user(user.id, user.username, user.first_name)
    user_data = database.get_user(user.id)
    if user_data:
        today = datetime.now().date()
        requests_today = 0
        if 'last_request_date' in user_data and user_data['last_request_date']:
            last_request_date = datetime.fromisoformat(user_data['last_request_date']).date()
            if last_request_date == today:
                requests_today = user_data['daily_requests']
        
        status_message = f"👤 **Ваш статус: Бесплатный**\nИспользовано сегодня: **{requests_today} из {FREE_TIER_LIMIT}** запросов."
        if user_data['status'] == 'paid' and user_data['subscribed_until']:
            expiry_date = datetime.fromisoformat(user_data['subscribed_until']).date()
            remaining_days = (expiry_date - today).days
            if remaining_days >= 0:
                status_message = f"✨ **Ваш статус: Подписка активна**\nДействует до: **{expiry_date.isoformat()}** (осталось {remaining_days} дн.)"
            else:
                status_message = "Срок вашей подписки истек."
        await message.answer(status_message, parse_mode="Markdown")

# --- Admin FSM Handlers ---
@dp.message(Command("admin_grant_premium"))
async def admin_grant_start(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.set_state(GrantPremiumStates.waiting_for_identifier)
    await message.answer("Введите `user_id` или `username`:")

@dp.message(GrantPremiumStates.waiting_for_identifier)
async def admin_grant_identifier_received(message: types.Message, state: FSMContext):
    await state.update_data(identifier=message.text)
    await state.set_state(GrantPremiumStates.waiting_for_days)
    await message.answer("На сколько дней выдать подписку:")

@dp.message(GrantPremiumStates.waiting_for_days)
async def admin_grant_days_received(message: types.Message, state: FSMContext):
    try:
        duration_days = int(message.text)
        user_data = await state.get_data()
        identifier = user_data['identifier']
        target_user_id = None
        try:
            target_user_id = int(identifier)
        except ValueError:
            db_user = database.find_user_by_username(identifier)
            if db_user:
                target_user_id = db_user['user_id']
            else:
                await message.answer(f"Пользователь '{identifier}' не найден.")
                await state.clear()
                return
        if target_user_id:
            database.update_user_subscription(target_user_id, 'paid', duration_days)
            await message.answer(f"✅ Пользователю {identifier} (ID: {target_user_id}) выдана подписка на {duration_days} дней.")
    except ValueError:
        await message.answer("Это не число. Введите количество дней.")
    finally:
        await state.clear()

@dp.message(Command("admin_stats"))
async def admin_stats(message: types.Message):
    if message.from_user.id != ADMIN_ID: return

    total_users = database.get_total_users()
    active_today = database.get_active_users_today()
    active_subscriptions = database.get_active_subscriptions_count()
    new_users_today = database.get_new_users_today()
    group_messages_total = database.get_group_messages_count()
    
    # Get token stats
    today_stats = database.get_today_stats()
    prompt_tokens_today = 0
    completion_tokens_today = 0
    cost_today = 0.0
    if today_stats:
        prompt_tokens_today = today_stats['prompt_tokens']
        completion_tokens_today = today_stats['completion_tokens']
        cost_today = today_stats['total_cost']

    stats_message = (
        "📊 **Статистика бота**\n\n"
        f"👥 Всего пользователей: **{total_users}**\n"
        f"🌱 Новых сегодня: **{new_users_today}**\n"
        f"🚶 Активных сегодня: **{active_today}**\n"
        f"💎 Активных подписок: **{active_subscriptions}**\n\n"
        f"💬 Сообщений в группах (всего): **{group_messages_total}**\n\n"
        "--- Расходы за сегодня ---\n"
        f"📈 Входные токены: **{prompt_tokens_today:,}**\n"
        f"📉 Выходные токены: **{completion_tokens_today:,}**\n"
        f"💰 Примерная стоимость: **${cost_today:.4f}**"
    )
    await message.answer(stats_message, parse_mode="Markdown")

# --- Main message handler ---
@dp.message()
async def generate_response(message: types.Message, state: FSMContext):
    # --- Log message to history if it's from a group ---
    if message.chat.type in ['group', 'supergroup'] and message.text:
        # Also, add the user to the general user table if they are not there
        if message.from_user and not message.from_user.is_bot:
            database.add_or_update_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
        
        database.log_group_message(
            message_id=message.message_id,
            chat_id=message.chat.id,
            user_id=message.from_user.id,
            username=message.from_user.username,
            message_text=message.text,
            timestamp=message.date.isoformat()
        )
    
    """
    Handles regular messages, either in private chats or as replies in group chats.
    """
    if await state.get_state() is not None: return

    # --- Determine if the bot should respond ---
    is_reply_to_bot_ask = (
        message.chat.type in ['group', 'supergroup'] and
        message.reply_to_message and
        message.reply_to_message.from_user.id == BOT_ID and
        ASK_COMMAND_QUESTION in message.reply_to_message.text
    )

    # Respond in private chats OR if it's a valid reply in a group
    if not (message.chat.type == 'private' or is_reply_to_bot_ask):
        return # In group chats, ignore messages that are not valid replies

    # --- Start of generation logic ---
    user = message.from_user
    database.add_or_update_user(user.id, user.username, user.first_name)
    user_data = database.get_user(user.id)

    # --- Tier Limit Check (applies to the user who asks, even in a group) ---
    if user_data and user_data['status'] == 'free':
        today = datetime.now().date().isoformat()
        if user_data['last_request_date'] == today and user_data['daily_requests'] >= FREE_TIER_LIMIT:
            await message.reply("Вы достигли дневного лимита. Нажмите /status, чтобы узнать подробности, или /subscribe для оформления подписки.")
            return
            
    if not model:
        await message.reply("К сожалению, модель AI сейчас недоступна. Попробуйте снова через некоторое время.")
        return

    start_time = time.monotonic()
    placeholder_message = None
    full_response_text = ""
    try:
        # Using reply instead of answer provides better context in groups
        placeholder_message = await message.reply("⏳ Генерирую ответ...")
        
        history = await context_store.get_history(message.chat.id)
        chat_session = model.start_chat(history=history)
        response_stream = await chat_session.send_message_async(message.text, stream=True)

        # 1. Accumulate the full response first
        async for chunk in response_stream:
            if hasattr(chunk, 'text'):
                full_response_text += chunk.text
        
        # Sanitize the HTML before sending
        full_response_text = sanitize_html(full_response_text)

        # 2. Check if response is empty
        if not full_response_text.strip():
            await bot.edit_message_text(
                chat_id=message.chat.id, message_id=placeholder_message.message_id,
                text="К сожалению, не удалось сгенерировать содержательный ответ."
            )
            return

        # 3. Send the accumulated response, splitting if necessary
        MAX_MESSAGE_LENGTH = 4096
        
        first_chunk = full_response_text[:MAX_MESSAGE_LENGTH]
        if len(full_response_text) > MAX_MESSAGE_LENGTH:
            last_newline = first_chunk.rfind('\n')
            if last_newline != -1:
                first_chunk = full_response_text[:last_newline]
        
        await bot.edit_message_text(
            chat_id=message.chat.id,
            message_id=placeholder_message.message_id,
            text=first_chunk
        )

        remaining_text = full_response_text[len(first_chunk):].strip()
        while remaining_text:
            next_chunk = remaining_text[:MAX_MESSAGE_LENGTH]
            if len(remaining_text) > MAX_MESSAGE_LENGTH:
                last_newline = next_chunk.rfind('\n')
                if last_newline != -1:
                    next_chunk = remaining_text[:last_newline]
            
            await message.reply(next_chunk) # Use reply for subsequent messages too
            remaining_text = remaining_text[len(next_chunk):].strip()

        # --- Update History, Tokens and Database ---
        if full_response_text:
            try:
                usage = response_stream.usage_metadata
                prompt_tokens = usage.prompt_token_count
                completion_tokens = usage.total_token_count - prompt_tokens
                cost = (
                    (prompt_tokens / 1_000_000 * GEMINI_FLASH_INPUT_PRICE_PER_MIL) +
                    (completion_tokens / 1_000_000 * GEMINI_FLASH_OUTPUT_PRICE_PER_MIL)
                )
                database.update_token_usage(prompt_tokens, completion_tokens, cost)
                elapsed_ms = int((time.monotonic() - start_time) * 1000)
                log_ai_success({
                    "event": "ai_response_ok",
                    "context": message.chat.type,
                    "command": "message",
                    "model": MODEL_NAME,
                    "chat_id": message.chat.id,
                    "user_id": user.id,
                    "message_id": message.message_id,
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "cost_usd": round(cost, 6),
                    "response_chars": len(full_response_text),
                    "elapsed_ms": elapsed_ms,
                })
            except Exception as e:
                logging.error(f"Failed to update token usage: {e}")

            await context_store.append(message.chat.id, 'user', message.text)
            await context_store.append(message.chat.id, 'model', full_response_text)
            database.increment_request_count(user.id)

    except genai.types.StopCandidateException as e:
        logging.warning(f"Response for chat_id {message.chat.id} was blocked: {e}")
        error_text = "Мой ответ был заблокирован из-за политики безопасности. Пожалуйста, переформулируйте ваш запрос."
        if placeholder_message:
            await bot.edit_message_text(chat_id=message.chat.id, message_id=placeholder_message.message_id, text=error_text)
        else:
            await message.reply(error_text)
    except Exception as e:
        logging.error(f"Error processing Gemini request for chat_id {message.chat.id}: {e}")
        error_text = "Произошла ошибка при обращении к AI. Попробуйте сбросить диалог командой /reset."
        if placeholder_message:
            await bot.edit_message_text(chat_id=message.chat.id, message_id=placeholder_message.message_id, text=error_text)
        else:
            await message.reply(error_text)


# --- Main Application Runner ---
async def main():
    global BOT_ID
    BOT_ID = (await bot.get_me()).id
    logging.info(f"Bot ID set to: {BOT_ID}")

    await set_user_menus(bot)
    logging.info("Starting bot...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    database.setup_database()
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Bot stopped by user.")
    except Exception as e:
        logging.error(f"An unexpected error occurred: {e}")
