from datetime import datetime

import database


class LimitsService:
    def __init__(self, free_tier_limit: int):
        self._free_tier_limit = free_tier_limit

    @property
    def free_tier_limit(self) -> int:
        return self._free_tier_limit

    def is_allowed(self, user_id: int):
        user_data = database.get_user(user_id)
        if not user_data:
            return True
        if user_data["status"] != "free":
            return True
        today = datetime.now().date().isoformat()
        if user_data["last_request_date"] == today and user_data["daily_requests"] >= self._free_tier_limit:
            return False
        return True
