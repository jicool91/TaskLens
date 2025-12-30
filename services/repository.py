import database


class Repository:
    def add_or_update_user(self, user_id: int, username: str, first_name: str):
        return database.add_or_update_user(user_id, username, first_name)

    def get_user(self, user_id: int):
        return database.get_user_dict(user_id)

    def find_user_by_username(self, username: str):
        return database.find_user_by_username(username)

    def increment_request_count(self, user_id: int, scope: str = "private", effective_limit: int | None = None):
        return database.increment_request_count(user_id, scope, effective_limit)

    def update_user_subscription(self, user_id: int, status: str, duration_days: int | None = None, plan_code: str | None = None):
        return database.update_user_subscription(user_id, status, duration_days, plan_code)

    def set_user_goal_mode(self, user_id: int, goal_mode: str):
        return database.set_user_goal_mode(user_id, goal_mode)

    def apply_daily_bonus(self, user_id: int, bonus_requests: int) -> bool:
        return database.apply_daily_bonus(user_id, bonus_requests)

    def log_group_message(self, message_id: int, chat_id: int, user_id: int, username: str, message_text: str, timestamp: str):
        return database.log_group_message(message_id, chat_id, user_id, username, message_text, timestamp)

    def get_contextual_messages(self, chat_id: int, message_id: int, limit: int = 5):
        return database.get_contextual_messages(chat_id, message_id, limit)

    def get_last_user_message_id(self, chat_id: int, user_id: int):
        return database.get_last_user_message_id(chat_id, user_id)

    def get_group_messages_after(self, chat_id: int, message_id: int, limit: int = 100):
        return database.get_group_messages_after(chat_id, message_id, limit)

    def get_recent_group_messages(self, chat_id: int, limit: int = 50):
        return database.get_recent_group_messages(chat_id, limit)

    def get_group_messages_since(self, chat_id: int, since_iso: str, limit: int = 200):
        return database.get_group_messages_since(chat_id, since_iso, limit)

    def update_token_usage(self, prompt_tokens: int, completion_tokens: int, cost: float, is_free: bool = False):
        return database.update_token_usage(prompt_tokens, completion_tokens, cost, is_free)

    def update_request_stats(self, is_free: bool, provider: str | None = None):
        return database.update_request_stats(is_free, provider)

    def add_extra_requests(self, user_id: int, amount: int):
        return database.add_extra_requests(user_id, amount)

    def decrement_extra_requests(self, user_id: int, amount: int = 1):
        return database.decrement_extra_requests(user_id, amount)

    def get_extra_requests(self, user_id: int) -> int:
        return database.get_extra_requests(user_id)

    def get_group_subscription(self, chat_id: int):
        return database.get_group_subscription(chat_id)

    def update_group_subscription(self, chat_id: int, status: str, duration_days: int | None = None, plan_code: str | None = None):
        return database.update_group_subscription(chat_id, status, duration_days, plan_code)

    def increment_group_request_count(self, chat_id: int):
        return database.increment_group_request_count(chat_id)

    def get_group_requests_today(self, chat_id: int) -> int:
        return database.get_group_requests_today(chat_id)

    def prune_group_messages(self, retention_days: int) -> int:
        return database.prune_group_messages(retention_days)

    def set_referrer(self, user_id: int, referrer_id: int):
        return database.set_referrer(user_id, referrer_id)

    def get_referrer_info(self, user_id: int):
        return database.get_referrer_info(user_id)

    def mark_referral_bonus_granted(self, user_id: int):
        return database.mark_referral_bonus_granted(user_id)

    def increment_referrals_count(self, user_id: int):
        return database.increment_referrals_count(user_id)

    def record_payment_event(self, provider: str, amount: float, currency: str, user_id: int | None = None, chat_id: int | None = None, target_type: str | None = None, plan_code: str | None = None):
        return database.record_payment_event(provider, amount, currency, user_id, chat_id, target_type, plan_code)

    def get_revenue_today(self):
        return database.get_revenue_today()

    def get_paying_users_today(self) -> int:
        return database.get_paying_users_today()
