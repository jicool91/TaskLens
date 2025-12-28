from datetime import date, datetime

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

    def _scope_key(self, scope: str) -> str:
        return "group" if scope in {"group", "supergroup"} else "private"

    def _parse_date(self, value) -> date | None:
        if not value:
            return None
        if isinstance(value, date):
            return value
        try:
            return datetime.fromisoformat(value).date()
        except Exception:
            return None

    def get_requests_today(self, user_data, scope: str) -> int:
        scope_key = self._scope_key(scope)
        last_key = f"last_request_date_{scope_key}"
        count_key = f"daily_requests_{scope_key}"
        today = datetime.now().date()
        last_date = self._parse_date(user_data.get(last_key))
        if last_date == today:
            return int(user_data.get(count_key) or 0)
        return 0

    def get_effective_limit(self, user_data, scope: str | None = None) -> int:
        status = user_data["status"] or "free"
        limit = self.get_limit_for_status(status)
        today = datetime.now().date()
        bonus = 0
        bonus_date = self._parse_date(user_data.get("bonus_date"))
        if bonus_date == today:
            bonus = int(user_data["bonus_requests"] or 0)
        return limit + bonus

    def is_allowed(self, user_id: int, scope: str = "private"):
        user_data = database.get_user_dict(user_id)
        if not user_data:
            return True
        limit = self.get_effective_limit(user_data, scope)
        requests_today = self.get_requests_today(user_data, scope)
        if requests_today >= limit:
            return False
        return True
