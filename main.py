import asyncio
import logging
import logging.handlers
import os

from aiogram import Bot, Dispatcher, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv
from aiocryptopay import AioCryptoPay, Networks

import database
from context_store import ContextStore
from handlers.admin import register_admin_handlers
from handlers.group import register_group_handlers
from handlers.payments import register_payment_handlers
from handlers.user import register_user_handlers
from services.ai import AIService
from services.context import ContextService
from services.limits import LimitsService
from services.payments import PaymentService
from services.stats import StatsService

# --- Constants ---
FREE_TIER_LIMIT = 5
ADMIN_ID = 6082666805

# --- Pricing Constants (for Gemini 2.5 Flash) ---
# Prices are per 1,000,000 tokens in USD
GEMINI_FLASH_INPUT_PRICE_PER_MIL = 0.30  # USD
GEMINI_FLASH_OUTPUT_PRICE_PER_MIL = 2.50 # USD
MODEL_NAME = "models/gemini-2.5-flash"

# Configure logging with file rotation
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')

file_handler = logging.handlers.RotatingFileHandler(
    os.path.join(LOG_DIR, 'bot.log'),
    maxBytes=5 * 1024 * 1024, # 5 MB
    backupCount=5
)
file_handler.setFormatter(formatter)

console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)

root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO)
root_logger.addHandler(file_handler)
root_logger.addHandler(console_handler)

# Load environment variables from .env file
load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
CRYPTO_PAY_TOKEN = os.getenv("CRYPTO_PAY_TOKEN")
REDIS_URL = os.getenv("REDIS_URL")
CONTEXT_TTL_SECONDS = int(os.getenv("CONTEXT_TTL_SECONDS", "21600"))

if not all([TELEGRAM_BOT_TOKEN, GEMINI_API_KEY, CRYPTO_PAY_TOKEN]):
    raise ValueError("One or more environment variables are missing.")

# --- Bot and Services Initialization ---
storage = MemoryStorage()
bot = Bot(
    token=TELEGRAM_BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher(storage=storage)
cryptopay = AioCryptoPay(token=CRYPTO_PAY_TOKEN, network=Networks.MAIN_NET)

payment_service = PaymentService(bot, cryptopay)
stats_service = StatsService()

ai_service = AIService(
    api_key=GEMINI_API_KEY,
    model_name=MODEL_NAME,
    input_price_per_mil=GEMINI_FLASH_INPUT_PRICE_PER_MIL,
    output_price_per_mil=GEMINI_FLASH_OUTPUT_PRICE_PER_MIL,
)

MAX_HISTORY_LENGTH = 6
context_store = ContextStore(
    max_length=MAX_HISTORY_LENGTH,
    ttl_seconds=CONTEXT_TTL_SECONDS,
    redis_url=REDIS_URL
)
context_service = ContextService(context_store)
limits_service = LimitsService(FREE_TIER_LIMIT)

# --- Bot commands setup (for the menu) ---
async def set_user_menus(bot: Bot):
    private_chat_commands = [
        BotCommand(command="/subscribe", description="💎 Оформить подписку"),
        BotCommand(command="/status", description="👤 Посмотреть статус"),
        BotCommand(command="/reset", description="🔄 Начать новый диалог"),
    ]
    await bot.set_my_commands(private_chat_commands, scope=types.BotCommandScopeAllPrivateChats())

    group_chat_commands = [
        BotCommand(command="/ask", description="❓ Задать вопрос AI (в группе)"),
        BotCommand(command="/translate", description="🇬🇧 Перевести на английский"),
    ]
    await bot.set_my_commands(group_chat_commands, scope=types.BotCommandScopeAllGroupChats())

    admin_commands = private_chat_commands + group_chat_commands + [
        BotCommand(command="/admin_grant_premium", description="👑 Выдать премиум"),
        BotCommand(command="/admin_stats", description="📊 Статистика")
    ]
    await bot.set_my_commands(admin_commands, scope=types.BotCommandScopeChat(chat_id=ADMIN_ID))

# A unique phrase to identify the bot's question for replies
ASK_COMMAND_QUESTION = "Что вы хотите спросить у AI?"
BOT_ID = 0


def register_handlers():
    register_user_handlers(
        dp=dp,
        bot=bot,
        ai_service=ai_service,
        context_service=context_service,
        limits_service=limits_service,
        ask_command_question=ASK_COMMAND_QUESTION,
        get_bot_id=lambda: BOT_ID,
    )
    register_group_handlers(
        dp=dp,
        bot=bot,
        ai_service=ai_service,
        context_service=context_service,
        limits_service=limits_service,
        ask_command_question=ASK_COMMAND_QUESTION,
    )
    register_payment_handlers(
        dp=dp,
        bot=bot,
        payment_service=payment_service,
    )
    register_admin_handlers(
        dp=dp,
        stats_service=stats_service,
        admin_id=ADMIN_ID,
    )


async def main():
    global BOT_ID
    BOT_ID = (await bot.get_me()).id
    logging.info(f"Bot ID set to: {BOT_ID}")

    register_handlers()
    await set_user_menus(bot)
    logging.info("Starting bot...")
    try:
        await dp.start_polling(bot)
    finally:
        await context_store.close()


if __name__ == "__main__":
    database.setup_database()
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Bot stopped by user.")
    except Exception as e:
        logging.error(f"An unexpected error occurred: {e}")
