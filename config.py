import os

from dotenv import load_dotenv

load_dotenv()

# --- Core config ---
FREE_TIER_LIMIT = 10
PAID_TIER_LIMIT = 30
PRO_TIER_LIMIT = 60
GROUP_TIER_LIMIT = 150
BONUS_REQUESTS = int(os.getenv("BONUS_REQUESTS", "3"))
REFERRAL_BONUS_REQUESTS = int(os.getenv("REFERRAL_BONUS_REQUESTS", "20"))
FSM_STATE_TTL_SECONDS = int(os.getenv("FSM_STATE_TTL_SECONDS", "900"))
MAX_HISTORY_LENGTH = 6
ADMIN_ID = int(os.getenv("ADMIN_ID", "6082666805"))
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "hybrid").lower()

# --- Pricing Constants (for Gemini 2.5 Flash) ---
# Prices are per 1,000,000 tokens in USD
GEMINI_FLASH_INPUT_PRICE_PER_MIL = 0.30  # USD
GEMINI_FLASH_OUTPUT_PRICE_PER_MIL = 2.50  # USD
MODEL_NAME = "models/gemini-2.5-flash"

# --- Pricing ---
# 100 Stars = 209 RUB (user-provided rate)
STAR_RUB_RATE = float(os.getenv("STAR_RUB_RATE", "2.09"))

# --- Environment ---
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
CRYPTO_PAY_TOKEN = os.getenv("CRYPTO_PAY_TOKEN")
YOOKASSA_PROVIDER_TOKEN = os.getenv("YOOKASSA_PROVIDER_TOKEN")
REDIS_URL = os.getenv("REDIS_URL")
CONTEXT_TTL_SECONDS = int(os.getenv("CONTEXT_TTL_SECONDS", "21600"))
CONTEXT_SUMMARY_MAX_CHARS = int(os.getenv("CONTEXT_SUMMARY_MAX_CHARS", "2000"))
GROUP_MESSAGES_RETENTION_DAYS = int(os.getenv("GROUP_MESSAGES_RETENTION_DAYS", "30"))

# --- OpenRouter ---
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash")
OPENROUTER_FREE_MODEL = os.getenv("OPENROUTER_FREE_MODEL", OPENROUTER_MODEL)
OPENROUTER_FREE_MODELS = [
    m.strip()
    for m in os.getenv("OPENROUTER_FREE_MODELS", "").split(",")
    if m.strip()
]
OPENROUTER_HTTP_REFERER = os.getenv("OPENROUTER_HTTP_REFERER")
OPENROUTER_APP_TITLE = os.getenv("OPENROUTER_APP_TITLE")
OPENROUTER_INPUT_PRICE_PER_MIL = float(os.getenv("OPENROUTER_INPUT_PRICE_PER_MIL", "0"))
OPENROUTER_OUTPUT_PRICE_PER_MIL = float(os.getenv("OPENROUTER_OUTPUT_PRICE_PER_MIL", "0"))
OPENROUTER_AUTO_UPDATE_FREE_MODELS = os.getenv("OPENROUTER_AUTO_UPDATE_FREE_MODELS", "true").lower() in {"1", "true", "yes", "on"}
OPENROUTER_FREE_MODELS_REFRESH_SECONDS = int(os.getenv("OPENROUTER_FREE_MODELS_REFRESH_SECONDS", "21600"))


def validate_env() -> None:
    if not all([TELEGRAM_BOT_TOKEN, CRYPTO_PAY_TOKEN]):
        raise ValueError("One or more environment variables are missing.")
    if LLM_PROVIDER == "gemini":
        if not GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY is required for LLM_PROVIDER=gemini.")
    elif LLM_PROVIDER == "openrouter":
        if not OPENROUTER_API_KEY:
            raise ValueError("OPENROUTER_API_KEY is required for LLM_PROVIDER=openrouter.")
    elif LLM_PROVIDER == "hybrid":
        if not GEMINI_API_KEY or not OPENROUTER_API_KEY:
            raise ValueError("GEMINI_API_KEY and OPENROUTER_API_KEY are required for LLM_PROVIDER=hybrid.")
    else:
        raise ValueError(f"Unsupported LLM_PROVIDER: {LLM_PROVIDER}")
