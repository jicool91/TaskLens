from __future__ import annotations

import re


def _escape_for_prompt(text: str) -> str:
    if not text:
        return ""
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = text.replace("\r", " ").replace("\n", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def build_group_prompt(context_messages: list[dict], fallback_text: str, max_chars: int = 2000) -> str:
    if not context_messages:
        return (fallback_text or "").strip()

    lines = []
    used = 0
    for msg in context_messages:
        user_display_name = msg.get("username") or msg.get("first_name") or "Unknown User"
        message_text = _escape_for_prompt(str(msg.get("message_text") or ""))
        if not message_text:
            continue
        line = f"{user_display_name}: {message_text}"
        if used + len(line) > max_chars:
            break
        lines.append(line)
        used += len(line) + 1

    if not lines:
        return (fallback_text or "").strip()

    formatted_context = _truncate("\n".join(lines), max_chars)
    return (
        "Проанализируй следующий диалог из группового чата:\n\n"
        f"--- Начало диалога ---\n{formatted_context}\n--- Конец диалога ---\n\n"
        "Ответь на последний вопрос, опираясь только на этот диалог. "
        "Не раскрывай персональные данные и не добавляй лишних деталей. "
        "Используй HTML-теги для форматирования: <b> для жирного, <i> для курсива, <code> для кода."
    )
