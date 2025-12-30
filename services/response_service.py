from __future__ import annotations

import logging
import time

import google.generativeai as genai

import config
from services.metrics import MetricsService
from services.openrouter import OpenRouterError, classify_openrouter_error
from utils.keyboards import build_subscribe_keyboard
from utils.messages import (
    ai_blocked_text,
    ai_empty_response_text,
    ai_error_text,
    ai_unavailable_text,
    free_models_exhausted_text,
)
from utils.logging_utils import log_ai_error
from utils.text import sanitize_html


class AIResponseService:
    def __init__(self, repo, context_service):
        self._repo = repo
        self._context_service = context_service
        self._metrics = MetricsService(repo)

    async def _send_placeholder(self, reply_message, placeholder_text: str):
        return await reply_message.reply(placeholder_text)

    async def _collect_stream_response(self, chat_session, prompt_text: str) -> tuple[str, object]:
        full_response_text = ""
        response_stream = await chat_session.send_message_async(prompt_text, stream=True)
        async for chunk in response_stream:
            if hasattr(chunk, "text"):
                full_response_text += chunk.text
        return full_response_text, response_stream

    def _split_response(self, full_response_text: str, max_len: int = 4096) -> list[str]:
        first_chunk = full_response_text[:max_len]
        if len(full_response_text) > max_len:
            last_newline = first_chunk.rfind("\n")
            if last_newline != -1:
                first_chunk = full_response_text[:last_newline]

        chunks = [first_chunk]
        remaining_text = full_response_text[len(first_chunk):].strip()
        while remaining_text:
            next_chunk = remaining_text[:max_len]
            if len(remaining_text) > max_len:
                last_newline = next_chunk.rfind("\n")
                if last_newline != -1:
                    next_chunk = remaining_text[:last_newline]
            chunks.append(next_chunk)
            remaining_text = remaining_text[len(next_chunk):].strip()
        return chunks

    async def _send_response_chunks(self, bot, reply_message, placeholder_message, chunks: list[str]) -> None:
        await bot.edit_message_text(
            chat_id=reply_message.chat.id,
            message_id=placeholder_message.message_id,
            text=chunks[0],
        )
        for chunk in chunks[1:]:
            await reply_message.reply(chunk)

    async def _reply_error(self, bot, reply_message, placeholder_message, text: str) -> None:
        if placeholder_message:
            await bot.edit_message_text(
                chat_id=reply_message.chat.id,
                message_id=placeholder_message.message_id,
                text=text,
            )
        else:
            await reply_message.reply(text)

    def _log_error_event(
        self,
        *,
        reason: str,
        ai_service,
        reply_message,
        context_label: str,
        command_label: str,
        status: int | None = None,
    ) -> None:
        provider = getattr(ai_service, "provider_name", None)
        if provider == "router" and hasattr(ai_service, "get_last_provider"):
            provider = ai_service.get_last_provider() or provider
        log_ai_error({
            "event": "ai_response_error",
            "reason": reason,
            "provider": provider or "unknown",
            "model": getattr(ai_service, "model_name", None),
            "status": status or 0,
            "context": context_label,
            "command": command_label,
            "chat_id": reply_message.chat.id,
            "user_id": getattr(reply_message.from_user, "id", None),
            "message_id": reply_message.message_id,
        })

    def _record_metrics(
        self,
        *,
        usage,
        ai_service,
        context_label: str,
        command_label: str,
        reply_message,
        user_id: int,
        elapsed_ms: int,
        response_chars: int,
    ) -> None:
        try:
            self._metrics.record_ai_success(
                usage=usage,
                ai_service=ai_service,
                context_label=context_label,
                command_label=command_label,
                reply_message=reply_message,
                user_id=user_id,
                elapsed_ms=elapsed_ms,
                response_chars=response_chars,
            )
        except Exception as e:
            logging.error(f"Failed to update token usage: {e}")

    async def _update_context_and_counts(
        self,
        *,
        prompt_text: str,
        full_response_text: str,
        reply_message,
        update_context: bool,
        increment_count: bool,
        user_id: int,
        context_label: str,
        effective_limit: int | None,
        allowance,
    ) -> None:
        if update_context:
            await self._context_service.append(reply_message.chat.id, "user", prompt_text)
            await self._context_service.append(reply_message.chat.id, "model", full_response_text)

        if increment_count:
            if allowance is not None:
                allowance.apply_success(self._repo, user_id)
            else:
                scope = context_label or reply_message.chat.type
                self._repo.increment_request_count(user_id, scope, effective_limit=effective_limit)

    async def generate_and_send(
        self,
        *,
        bot,
        ai_service,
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
        allowance=None,
    ) -> bool:
        if not ai_service.is_ready():
            await reply_message.reply(ai_unavailable_text())
            return False

        chat_session = ai_service.start_chat(history=history)
        if chat_session is None:
            await reply_message.reply(ai_unavailable_text())
            return False

        start_time = time.monotonic()
        placeholder_message = None
        try:
            placeholder_message = await self._send_placeholder(reply_message, placeholder_text)
            full_response_text, response_stream = await self._collect_stream_response(chat_session, prompt_text)
            full_response_text = sanitize_html(full_response_text)
            if not full_response_text.strip():
                await bot.edit_message_text(
                    chat_id=reply_message.chat.id,
                    message_id=placeholder_message.message_id,
                    text=ai_empty_response_text(),
                )
                return False

            chunks = self._split_response(full_response_text)
            await self._send_response_chunks(bot, reply_message, placeholder_message, chunks)

            usage = None
            try:
                usage = response_stream.usage_metadata
            except Exception as e:
                logging.error(f"Failed to access token usage metadata: {e}")
            if usage is not None:
                elapsed_ms = int((time.monotonic() - start_time) * 1000)
                self._record_metrics(
                    usage=usage,
                    ai_service=ai_service,
                    context_label=context_label,
                    command_label=command_label,
                    reply_message=reply_message,
                    user_id=user_id,
                    elapsed_ms=elapsed_ms,
                    response_chars=len(full_response_text),
                )
            await self._update_context_and_counts(
                prompt_text=prompt_text,
                full_response_text=full_response_text,
                reply_message=reply_message,
                update_context=update_context,
                increment_count=increment_count,
                user_id=user_id,
                context_label=context_label,
                effective_limit=effective_limit,
                allowance=allowance,
            )

            return True

        except genai.types.StopCandidateException as e:
            logging.warning(f"Response for chat_id {reply_message.chat.id} was blocked: {e}")
            self._log_error_event(
                reason="safety_block",
                ai_service=ai_service,
                reply_message=reply_message,
                context_label=context_label,
                command_label=command_label,
            )
            await self._reply_error(bot, reply_message, placeholder_message, ai_blocked_text())
        except OpenRouterError as e:
            if "FREE_MODELS_EXHAUSTED" in (e.body or ""):
                self._log_error_event(
                    reason="free_models_exhausted",
                    ai_service=ai_service,
                    reply_message=reply_message,
                    context_label=context_label,
                    command_label=command_label,
                    status=e.status,
                )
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
                self._log_error_event(
                    reason=classify_openrouter_error(e.status, e.body),
                    ai_service=ai_service,
                    reply_message=reply_message,
                    context_label=context_label,
                    command_label=command_label,
                    status=e.status,
                )
                await self._reply_error(bot, reply_message, placeholder_message, ai_error_text())
        except Exception as e:
            logging.error(f"Error processing Gemini request for chat_id {reply_message.chat.id}: {e}")
            self._log_error_event(
                reason="unknown",
                ai_service=ai_service,
                reply_message=reply_message,
                context_label=context_label,
                command_label=command_label,
            )
            await self._reply_error(bot, reply_message, placeholder_message, ai_error_text())

        return False
