import re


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
    text = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"\*(.*?)\*", r"<i>\1</i>", text)

    # 2. Handle specific unsupported block tags by replacing them with newlines
    unsupported_block_tags = ["h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "ul", "ol", "li", "blockquote"]
    for tag in unsupported_block_tags:
        text = re.sub(rf"<\s*/\s*{tag}\s*>", "\n", text, flags=re.IGNORECASE)
        text = re.sub(rf"<\s*{tag}[^>]*>", "", text, flags=re.IGNORECASE)

    # 3. Strip any other tags that are not explicitly allowed by Telegram
    allowed_tags = ["b", "strong", "i", "em", "u", "s", "strike", "del", "pre", "code", "a", "span"]
    allowed_pattern = "|".join(allowed_tags)
    pattern = re.compile(rf"</?(?!({allowed_pattern}))\w+\b[^>]*>", re.IGNORECASE)
    text = pattern.sub("", text)
    # Remove script/style content entirely
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", text, flags=re.IGNORECASE | re.DOTALL)

    # 4. Collapse excessive newlines
    text = re.sub(r"\n{3,}", "\n\n", text.strip())

    return text
