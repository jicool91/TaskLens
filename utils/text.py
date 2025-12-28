import re


def _escape_html(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def sanitize_html(text: str) -> str:
    """
    Cleans up AI-generated text to be safe and readable for Telegram HTML mode.
    - Converts common Markdown to HTML.
    - Removes unsupported HTML tags.
    - Collapses excessive newlines.
    """
    if not isinstance(text, str):
        return ""

    placeholders = []

    def _stash(value: str) -> str:
        placeholders.append(value)
        return f"__PLACEHOLDER_{len(placeholders) - 1}__"

    def _codeblock_repl(match) -> str:
        code = _escape_html(match.group(1))
        return _stash(f"<pre><code>{code}</code></pre>")

    def _inline_code_repl(match) -> str:
        code = _escape_html(match.group(1))
        return _stash(f"<code>{code}</code>")

    # 1. Convert fenced code blocks and inline code first
    text = re.sub(r"```(?:\w+)?\n(.*?)```", _codeblock_repl, text, flags=re.DOTALL)
    text = re.sub(r"`([^`]+)`", _inline_code_repl, text)

    # 2. Convert Markdown headings to bold lines
    text = re.sub(r"(?m)^\s{0,3}#{1,6}\s+(.+)$", r"<b>\1</b>", text)

    # 3. Convert common Markdown to HTML
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?m)(^|[^*])\*(?!\s)([^*]*?[^*\s])\*", r"\1<i>\2</i>", text)

    # 4. Normalize list markers
    text = re.sub(r"(?m)^\s*[\*-]\s+", "• ", text)

    # 5. Handle specific unsupported block tags by replacing them with newlines
    unsupported_block_tags = ["h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "ul", "ol", "li", "blockquote"]
    for tag in unsupported_block_tags:
        text = re.sub(rf"<\s*/\s*{tag}\s*>", "\n", text, flags=re.IGNORECASE)
        text = re.sub(rf"<\s*{tag}[^>]*>", "", text, flags=re.IGNORECASE)

    # 6. Strip any other tags that are not explicitly allowed by Telegram
    allowed_tags = ["b", "strong", "i", "em", "u", "s", "strike", "del", "pre", "code", "a", "span"]
    allowed_pattern = "|".join(allowed_tags)
    pattern = re.compile(rf"</?(?!({allowed_pattern}))\w+\b[^>]*>", re.IGNORECASE)
    text = pattern.sub("", text)
    # Remove script/style content entirely
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", text, flags=re.IGNORECASE | re.DOTALL)

    # 7. Restore placeholders
    for idx, value in enumerate(placeholders):
        text = text.replace(f"__PLACEHOLDER_{idx}__", value)

    # 8. Collapse excessive newlines
    text = re.sub(r"\n{3,}", "\n\n", text.strip())

    return text
