import logging
import time

import google.generativeai as genai
import database
from services.openrouter import OpenRouterError
from utils.logging_utils import log_ai_success
from utils.text import sanitize_html
import config
from utils.keyboards import build_subscribe_keyboard
from utils.messages import (
    free_models_exhausted_text,
    ai_unavailable_text,
    ai_empty_response_text,
    ai_blocked_text,
    ai_error_text,
)


async def generate_and_send_reply(
    bot,
    ai_service,
    context_service,
    repo,
    reply_message,
    prompt_text: str,
    history: list,
    user_id: int,
    context_label: str,
    command_label: str,
    update_context: bool,
    increment_count: bool,
    effective_limit: int | None = None,
    consume_extra: bool = False,
    placeholder_text: str = "",
):
    if not ai_service.is_ready():
        await reply_message.reply(ai_unavailable_text())
        return False

    chat_session = ai_service.start_chat(history=history)
    if chat_session is None:
        await reply_message.reply(ai_unavailable_text())
        return False

    start_time = time.monotonic()
    placeholder_message = None
    full_response_text = ""
    try:
        placeholder_message = await reply_message.reply(placeholder_text)

        response_stream = await chat_session.send_message_async(prompt_text, stream=True)
        async for chunk in response_stream:
            if hasattr(chunk, "text"):
                full_response_text += chunk.text

        full_response_text = sanitize_html(full_response_text)
        if not full_response_text.strip():
            await bot.edit_message_text(
                chat_id=reply_message.chat.id,
                message_id=placeholder_message.message_id,
                text=ai_empty_response_text(),
            )
            return False

        max_len = 4096
        first_chunk = full_response_text[:max_len]
        if len(full_response_text) > max_len:
            last_newline = first_chunk.rfind("\n")
            if last_newline != -1:
                first_chunk = full_response_text[:last_newline]

        await bot.edit_message_text(
            chat_id=reply_message.chat.id,
            message_id=placeholder_message.message_id,
            text=first_chunk,
        )

        remaining_text = full_response_text[len(first_chunk):].strip()
        while remaining_text:
            next_chunk = remaining_text[:max_len]
            if len(remaining_text) > max_len:
                last_newline = next_chunk.rfind("\n")
                if last_newline != -1:
                    next_chunk = remaining_text[:last_newline]
            await reply_message.reply(next_chunk)
            remaining_text = remaining_text[len(next_chunk):].strip()

        if full_response_text:
            try:
                usage = response_stream.usage_metadata
                provider = None
                if isinstance(usage, dict):
                    provider = usage.get("_provider")
                else:
                    provider = getattr(usage, "_provider", None)
                if not provider and hasattr(ai_service, "get_last_provider"):
                    provider = ai_service.get_last_provider()
                if not provider and hasattr(ai_service, "provider_name"):
                    provider = ai_service.provider_name
                if provider == "free":
                    provider = "openrouter"
                elif provider == "paid":
                    provider = "gemini"

                prompt_tokens, completion_tokens, cost = ai_service.compute_usage(usage)
                model_name = None
                is_free = False
                if isinstance(usage, dict):
                    model_name = usage.get("_model")
                    is_free = usage.get("_billing") == "free"
                if not model_name:
                    model_name = ai_service.model_name
                if not is_free and provider == "openrouter" and model_name and model_name.endswith(":free"):
                    is_free = True
                repo.update_token_usage(prompt_tokens, completion_tokens, cost, is_free=is_free)
                repo.update_request_stats(is_free=is_free, provider=provider)
                elapsed_ms = int((time.monotonic() - start_time) * 1000)
                log_ai_success({
                    "event": "ai_response_ok",
                    "context": context_label,
                    "command": command_label,
                    "provider": provider or "unknown",
                    "model": ai_service.model_name,
                    "chat_id": reply_message.chat.id,
                    "user_id": user_id,
                    "message_id": reply_message.message_id,
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "cost_usd": round(cost, 6),
                    "response_chars": len(full_response_text),
                    "elapsed_ms": elapsed_ms,
                })
            except Exception as e:
                logging.error(f"Failed to update token usage: {e}")

            if update_context:
                await context_service.append(reply_message.chat.id, "user", prompt_text)
                await context_service.append(reply_message.chat.id, "model", full_response_text)

            if increment_count:
                scope = context_label or reply_message.chat.type
                repo.increment_request_count(user_id, scope, effective_limit=effective_limit)

        return True

    except genai.types.StopCandidateException as e:
        logging.warning(f"Response for chat_id {reply_message.chat.id} was blocked: {e}")
        error_text = ai_blocked_text()
        if placeholder_message:
            await bot.edit_message_text(chat_id=reply_message.chat.id, message_id=placeholder_message.message_id, text=error_text)
        else:
            await reply_message.reply(ai_blocked_text())
    except OpenRouterError as e:
        if "FREE_MODELS_EXHAUSTED" in (e.body or ""):
            if placeholder_message:
                await bot.edit_message_text(
                    chat_id=reply_message.chat.id,
                    message_id=placeholder_message.message_id,
                    text=free_models_exhausted_text(),
                    reply_markup=build_subscribe_keyboard(config.BONUS_REQUESTS),
                )
            else:
                await reply_message.reply(
                    free_models_exhausted_text(),
                    reply_markup=build_subscribe_keyboard(config.BONUS_REQUESTS),
                )
        else:
            logging.error(f"OpenRouter error for chat_id {reply_message.chat.id}: {e.status} {e.body}")
            error_text = ai_error_text()
            if placeholder_message:
                await bot.edit_message_text(chat_id=reply_message.chat.id, message_id=placeholder_message.message_id, text=error_text)
            else:
                await reply_message.reply(error_text)
    except Exception as e:
        logging.error(f"Error processing Gemini request for chat_id {reply_message.chat.id}: {e}")
        error_text = ai_error_text()
        if placeholder_message:
            await bot.edit_message_text(chat_id=reply_message.chat.id, message_id=placeholder_message.message_id, text=error_text)
        else:
            await reply_message.reply(error_text)

    return False
