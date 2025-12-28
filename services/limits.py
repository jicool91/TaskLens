from datetime import datetime

import database


class LimitsService:
    def __init__(self, free_tier_limit: int, paid_tier_limit: int):
        self._free_tier_limit = free_tier_limit
        self._paid_tier_limit = paid_tier_limit

    @property
    def free_tier_limit(self) -> int:
        return self._free_tier_limit

    @property
    def paid_tier_limit(self) -> int:
        return self._paid_tier_limit

    def get_limit_for_status(self, status: str) -> int:
        if status == "paid":
            return self._paid_tier_limit
        return self._free_tier_limit

    def get_effective_limit(self, user_data) -> int:
        status = user_data["status"] or "free"
        limit = self.get_limit_for_status(status)
        today = datetime.now().date().isoformat()
        bonus = 0
        if user_data["bonus_date"] == today:
            bonus = int(user_data["bonus_requests"] or 0)
        return limit + bonus

    def is_allowed(self, user_id: int):
        user_data = database.get_user_dict(user_id)
        if not user_data:
            return True
        today = datetime.now().date().isoformat()
        limit = self.get_effective_limit(user_data)
        if user_data["last_request_date"] == today and user_data["daily_requests"] >= limit:
            return False
        return True
