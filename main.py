import asyncio
import logging
import logging.handlers
import os

from aiogram import Bot, Dispatcher, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.storage.redis import RedisStorage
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
from services.openrouter import OpenRouterService, OpenRouterRouterService
from services.ai_router import FreeThenPaidService
from services.model_stats import ModelStatsStore
from services.user_state import UserStateService
from services.repository import Repository
import config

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

config.validate_env()

# --- Bot and Services Initialization ---
if config.REDIS_URL:
    storage = RedisStorage.from_url(config.REDIS_URL)
else:
    storage = MemoryStorage()
bot = Bot(
    token=config.TELEGRAM_BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher(storage=storage)
cryptopay = AioCryptoPay(token=config.CRYPTO_PAY_TOKEN, network=Networks.MAIN_NET)

payment_service = PaymentService(bot, cryptopay)
stats_service = StatsService()

stats_store = ModelStatsStore(config.REDIS_URL)
state_service = UserStateService(config.FSM_STATE_TTL_SECONDS)
repo = Repository()

ai_service = None
ai_service_free = None
ai_service_paid = None
ai_service_free_then_paid = None

if config.LLM_PROVIDER == "openrouter":
    ai_service = OpenRouterService(
        api_key=config.OPENROUTER_API_KEY,
        model_name=config.OPENROUTER_MODEL,
        base_url=config.OPENROUTER_BASE_URL,
        input_price_per_mil=config.OPENROUTER_INPUT_PRICE_PER_MIL,
        output_price_per_mil=config.OPENROUTER_OUTPUT_PRICE_PER_MIL,
        http_referer=config.OPENROUTER_HTTP_REFERER,
        app_title=config.OPENROUTER_APP_TITLE,
    )
elif config.LLM_PROVIDER == "gemini":
    ai_service = AIService(
        api_key=config.GEMINI_API_KEY,
        model_name=config.MODEL_NAME,
        input_price_per_mil=config.GEMINI_FLASH_INPUT_PRICE_PER_MIL,
        output_price_per_mil=config.GEMINI_FLASH_OUTPUT_PRICE_PER_MIL,
    )
elif config.LLM_PROVIDER == "hybrid":
    free_models = config.OPENROUTER_FREE_MODELS or [config.OPENROUTER_FREE_MODEL]
    ai_service_free = OpenRouterRouterService(
        api_key=config.OPENROUTER_API_KEY,
        model_name=free_models[0],
        base_url=config.OPENROUTER_BASE_URL,
        input_price_per_mil=config.OPENROUTER_INPUT_PRICE_PER_MIL,
        output_price_per_mil=config.OPENROUTER_OUTPUT_PRICE_PER_MIL,
        http_referer=config.OPENROUTER_HTTP_REFERER,
        app_title=config.OPENROUTER_APP_TITLE,
        fallback_models=free_models[1:],
        max_tries=5,
        stats_store=stats_store,
    )
    ai_service_paid = AIService(
        api_key=config.GEMINI_API_KEY,
        model_name=config.MODEL_NAME,
        input_price_per_mil=config.GEMINI_FLASH_INPUT_PRICE_PER_MIL,
        output_price_per_mil=config.GEMINI_FLASH_OUTPUT_PRICE_PER_MIL,
    )
    ai_service_free_then_paid = FreeThenPaidService(ai_service_free, ai_service_paid)

context_store = ContextStore(
    max_length=config.MAX_HISTORY_LENGTH,
    ttl_seconds=config.CONTEXT_TTL_SECONDS,
    redis_url=config.REDIS_URL,
    summary_max_chars=getattr(config, "CONTEXT_SUMMARY_MAX_CHARS", 2000),
)
context_service = ContextService(context_store)
limits_service = LimitsService(
    config.FREE_TIER_LIMIT,
    config.PAID_TIER_LIMIT,
    config.PRO_TIER_LIMIT,
    config.GROUP_TIER_LIMIT,
    repo=repo,
)

# --- Bot commands setup (for the menu) ---
async def set_user_menus(bot: Bot):
    private_chat_commands = [
        BotCommand(command="subscribe", description="💎 Оформить подписку"),
        BotCommand(command="status", description="👤 Посмотреть статус"),
        BotCommand(command="reset", description="🔄 Начать новый диалог"),
        BotCommand(command="goal", description="🎯 Цель помощника"),
        BotCommand(command="invite", description="🎁 Пригласить друга"),
    ]
    try:
        logging.info("Setting private chat commands: count=%s commands=%s", len(private_chat_commands), [c.command for c in private_chat_commands])
        if private_chat_commands:
            await bot.set_my_commands(private_chat_commands, scope=types.BotCommandScopeAllPrivateChats())
        else:
            logging.warning("Skipping private chat commands: list is empty")
    except Exception:
        logging.exception("Failed to set private chat commands")

    group_chat_commands = [
        BotCommand(command="ask", description="❓ Задать вопрос AI (в группе)"),
        BotCommand(command="translate", description="🇬🇧 Перевести на английский"),
        BotCommand(command="summary", description="🧾 Саммари обсуждения"),
        BotCommand(command="subscribe", description="💎 Тарифы и оплата"),
    ]
    try:
        logging.info("Setting group chat commands: count=%s commands=%s", len(group_chat_commands), [c.command for c in group_chat_commands])
        if group_chat_commands:
            await bot.set_my_commands(group_chat_commands, scope=types.BotCommandScopeAllGroupChats())
        else:
            logging.warning("Skipping group chat commands: list is empty")
    except Exception:
        logging.exception("Failed to set group chat commands")

    admin_commands = private_chat_commands + group_chat_commands + [
        BotCommand(command="admin_grant_premium", description="👑 Выдать премиум"),
        BotCommand(command="admin_stats", description="📊 Статистика")
    ]
    try:
        logging.info(
            "Setting admin chat commands: count=%s commands=%s admin_id=%s",
            len(admin_commands),
            [c.command for c in admin_commands],
            config.ADMIN_ID,
        )
        if admin_commands:
            await bot.set_my_commands(admin_commands, scope=types.BotCommandScopeChat(chat_id=config.ADMIN_ID))
        else:
            logging.warning("Skipping admin chat commands: list is empty")
    except Exception:
        logging.exception("Failed to set admin commands")

# A unique phrase to identify the bot's question for replies
ASK_COMMAND_QUESTION = "Что вы хотите спросить у AI?"
BOT_ID = 0


def register_handlers():
    def get_ai_service(status: str):
        if config.LLM_PROVIDER == "hybrid":
            return ai_service_paid if status == "paid" else ai_service_free_then_paid
        return ai_service

    register_user_handlers(
        dp=dp,
        bot=bot,
        ai_service=ai_service,
        context_service=context_service,
        limits_service=limits_service,
        ask_command_question=ASK_COMMAND_QUESTION,
        get_bot_id=lambda: BOT_ID,
        get_ai_service=get_ai_service,
        state_service=state_service,
        repo=repo,
    )
    register_group_handlers(
        dp=dp,
        bot=bot,
        ai_service=ai_service,
        context_service=context_service,
        limits_service=limits_service,
        ask_command_question=ASK_COMMAND_QUESTION,
        get_ai_service=get_ai_service,
        repo=repo,
    )
    register_payment_handlers(
        dp=dp,
        bot=bot,
        payment_service=payment_service,
        repo=repo,
    )
    register_admin_handlers(
        dp=dp,
        stats_service=stats_service,
        admin_id=config.ADMIN_ID,
        state_service=state_service,
        repo=repo,
    )


async def main():
    global BOT_ID
    logging.info("Boot marker: main() starting (v2)")
    BOT_ID = (await bot.get_me()).id
    logging.info(f"Bot ID set to: {BOT_ID}")

    try:
        removed = repo.prune_group_messages(config.GROUP_MESSAGES_RETENTION_DAYS)
        if removed:
            logging.info("Pruned group messages: removed=%s retention_days=%s", removed, config.GROUP_MESSAGES_RETENTION_DAYS)
    except Exception as e:
        logging.warning("Failed to prune group messages on startup: %s", e)

    register_handlers()
    if config.LLM_PROVIDER == "hybrid" and config.OPENROUTER_AUTO_UPDATE_FREE_MODELS and ai_service_free:
        async def refresh_free_models_loop():
            while True:
                try:
                    await ai_service_free.refresh_free_models()
                except Exception as e:
                    logging.warning(f"OpenRouter free models refresh failed: {e}")
                await asyncio.sleep(config.OPENROUTER_FREE_MODELS_REFRESH_SECONDS)
        asyncio.create_task(refresh_free_models_loop())
    logging.info("About to set bot commands")
    try:
        await set_user_menus(bot)
        logging.info("Bot commands set (or skipped if empty)")
    except Exception:
        logging.exception("Failed to set bot commands")
    logging.info("Starting bot...")
    try:
        await dp.start_polling(bot)
    finally:
        for service in (ai_service, ai_service_free, ai_service_paid, ai_service_free_then_paid, stats_store):
            if service and hasattr(service, "close"):
                await service.close()
        await context_store.close()


if __name__ == "__main__":
    database.setup_database()
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Bot stopped by user.")
    except Exception as e:
        logging.error(f"An unexpected error occurred: {e}")
