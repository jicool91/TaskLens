import json
import logging
import os


LOG_SUCCESS = os.getenv("LOG_SUCCESS", "false").lower() in {"1", "true", "yes", "on"}
LOG_SUCCESS_SAMPLE_RATE = float(os.getenv("LOG_SUCCESS_SAMPLE_RATE", "0.1"))
LOG_ERROR = os.getenv("LOG_ERROR", "true").lower() in {"1", "true", "yes", "on"}
LOG_ERROR_SAMPLE_RATE = float(os.getenv("LOG_ERROR_SAMPLE_RATE", "1.0"))
LOG_HEALTHCHECK = os.getenv("LOG_HEALTHCHECK", "false").lower() in {"1", "true", "yes", "on"}


def log_ai_success(event: dict) -> None:
    if not LOG_SUCCESS:
        return
    if LOG_SUCCESS_SAMPLE_RATE < 1.0:
        if (hash(f"{event.get('chat_id')}:{event.get('message_id')}") % 1000) / 1000.0 > LOG_SUCCESS_SAMPLE_RATE:
            return
    logging.info(json.dumps(event, ensure_ascii=False))


def log_ai_error(event: dict) -> None:
    if not LOG_ERROR:
        return
    if LOG_ERROR_SAMPLE_RATE < 1.0:
        if (hash(f"{event.get('chat_id')}:{event.get('message_id')}") % 1000) / 1000.0 > LOG_ERROR_SAMPLE_RATE:
            return
    logging.error(json.dumps(event, ensure_ascii=False))


def log_healthcheck(event: dict) -> None:
    if not LOG_HEALTHCHECK:
        return
    logging.info(json.dumps(event, ensure_ascii=False))
