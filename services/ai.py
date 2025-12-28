import logging
from typing import Tuple

import google.generativeai as genai


class AIService:
    def __init__(self, api_key: str, model_name: str, input_price_per_mil: float, output_price_per_mil: float):
        self._model_name = model_name
        self._input_price_per_mil = input_price_per_mil
        self._output_price_per_mil = output_price_per_mil
        self._model = None

        try:
            genai.configure(api_key=api_key)
            self._model = genai.GenerativeModel(model_name=model_name)
            logging.info("Gemini model configured successfully.")
        except Exception as e:
            logging.error(f"Failed to configure Gemini: {e}")

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def provider_name(self) -> str:
        return "gemini"

    def is_ready(self) -> bool:
        return self._model is not None

    def start_chat(self, history: list):
        if not self._model:
            return None
        return self._model.start_chat(history=history)

    def compute_usage(self, usage_metadata) -> Tuple[int, int, float]:
        prompt_tokens = usage_metadata.prompt_token_count
        completion_tokens = usage_metadata.total_token_count - prompt_tokens
        cost = (
            (prompt_tokens / 1_000_000 * self._input_price_per_mil)
            + (completion_tokens / 1_000_000 * self._output_price_per_mil)
        )
        return prompt_tokens, completion_tokens, cost
