import database


class Repository:
    def add_or_update_user(self, user_id: int, username: str, first_name: str):
        return database.add_or_update_user(user_id, username, first_name)

    def get_user(self, user_id: int):
        return database.get_user_dict(user_id)

    def find_user_by_username(self, username: str):
        return database.find_user_by_username(username)

    def increment_request_count(self, user_id: int, scope: str = "private"):
        return database.increment_request_count(user_id, scope)

    def update_user_subscription(self, user_id: int, status: str, duration_days: int | None = None):
        return database.update_user_subscription(user_id, status, duration_days)

    def apply_daily_bonus(self, user_id: int, bonus_requests: int) -> bool:
        return database.apply_daily_bonus(user_id, bonus_requests)

    def log_group_message(self, message_id: int, chat_id: int, user_id: int, username: str, message_text: str, timestamp: str):
        return database.log_group_message(message_id, chat_id, user_id, username, message_text, timestamp)

    def get_contextual_messages(self, chat_id: int, message_id: int, limit: int = 5):
        return database.get_contextual_messages(chat_id, message_id, limit)

    def update_token_usage(self, prompt_tokens: int, completion_tokens: int, cost: float, is_free: bool = False):
        return database.update_token_usage(prompt_tokens, completion_tokens, cost, is_free)
