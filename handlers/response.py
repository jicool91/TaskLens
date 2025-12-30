from services.response_service import AIResponseService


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
    allowance=None,
):
    service = AIResponseService(repo, context_service)
    return await service.generate_and_send(
        bot=bot,
        ai_service=ai_service,
        reply_message=reply_message,
        prompt_text=prompt_text,
        history=history,
        user_id=user_id,
        context_label=context_label,
        command_label=command_label,
        update_context=update_context,
        increment_count=increment_count,
        effective_limit=effective_limit,
        consume_extra=consume_extra,
        placeholder_text=placeholder_text,
        allowance=allowance,
    )
