from __future__ import annotations

import re


def _escape_for_prompt(text: str) -> str:
    if not text:
        return ""
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = text.replace("\r", " ").replace("\n", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _normalize_user_label(message: dict) -> str:
    raw = message.get("username") or message.get("first_name") or ""
    raw = str(raw).strip()
    if raw.startswith("@"):
        raw = raw[1:]
    raw = re.sub(r"\s+", " ", raw)
    if not raw:
        user_id = message.get("user_id")
        suffix = str(user_id)[-4:] if user_id else "????"
        raw = f"User#{suffix}"
    if len(raw) > 24:
        raw = raw[:23] + "…"
    return raw


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def build_group_prompt(context_messages: list[dict], fallback_text: str, max_chars: int = 2000, per_message_limit: int = 300) -> str:
    if not context_messages:
        return (fallback_text or "").strip()

    lines = []
    used = 0
    normalized_texts = []
    for msg in context_messages:
        user_display_name = _normalize_user_label(msg)
        message_text = _escape_for_prompt(str(msg.get("message_text") or ""))
        if per_message_limit and len(message_text) > per_message_limit:
            message_text = _truncate(message_text, per_message_limit)
        if not message_text:
            continue
        line = f"{user_display_name}: {message_text}"
        if used + len(line) > max_chars:
            break
        lines.append(line)
        used += len(line) + 1
        normalized_texts.append(message_text)

    if fallback_text:
        fallback_clean = _escape_for_prompt(str(fallback_text))
        if fallback_clean and all(fallback_clean not in text for text in normalized_texts):
            fallback_line = f"Вопрос: {fallback_clean}"
            if used + len(fallback_line) <= max_chars:
                lines.append(fallback_line)
            elif lines:
                lines[-1] = _truncate(fallback_line, per_message_limit)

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


def build_group_summary_prompt(
    context_messages: list[dict],
    *,
    max_chars: int = 2200,
    per_message_limit: int = 260,
    output_char_limit: int = 900,
    max_bullets: int = 7,
    coverage_line: str | None = None,
) -> str:
    if not context_messages:
        return (
            "Сделай краткое саммари обсуждения в групповом чате. "
            "Если данных недостаточно — так и скажи."
        )

    lines = []
    used = 0
    for msg in context_messages:
        user_display_name = _normalize_user_label(msg)
        message_text = _escape_for_prompt(str(msg.get("message_text") or ""))
        if per_message_limit and len(message_text) > per_message_limit:
            message_text = _truncate(message_text, per_message_limit)
        if not message_text:
            continue
        line = f"{user_display_name}: {message_text}"
        if used + len(line) > max_chars:
            break
        lines.append(line)
        used += len(line) + 1

    formatted_context = _truncate("\n".join(lines), max_chars)
    coverage_hint = ""
    if coverage_line:
        coverage_hint = f"В первой строке укажи: \"{coverage_line}\".\n"
    return (
        "Сделай краткое саммари обсуждения в групповом чате по сообщениям ниже. "
        f"Требования: {max(3, max_bullets - 2)}–{max_bullets} пунктов, компактно, без воды и выдуманных фактов. "
        "Если есть решения или договоренности — выдели отдельным блоком. "
        f"Максимум {output_char_limit} символов.\n"
        f"{coverage_hint}\n"
        f"--- Сообщения ---\n{formatted_context}\n--- Конец ---"
    )
