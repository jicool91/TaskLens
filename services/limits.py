from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class AllowanceDecision:
    allowed: bool
    consume_extra: bool
    limit: int
    requests_today: int
    extra_requests: int
    group_plan_active: bool
    scope: str
    chat_id: int | None

    def apply_success(self, repo, user_id: int) -> None:
        if self.group_plan_active and self.scope in {"group", "supergroup"} and self.chat_id is not None:
            repo.increment_group_request_count(self.chat_id)
            return
        repo.increment_request_count(user_id, self.scope, effective_limit=self.limit)


class LimitsService:
    def __init__(self, free_tier_limit: int, paid_tier_limit: int, pro_tier_limit: int, group_tier_limit: int, repo):
        self._free_tier_limit = free_tier_limit
        self._paid_tier_limit = paid_tier_limit
        self._pro_tier_limit = pro_tier_limit
        self._group_tier_limit = group_tier_limit
        self._repo = repo

    @property
    def free_tier_limit(self) -> int:
        return self._free_tier_limit

    @property
    def paid_tier_limit(self) -> int:
        return self._paid_tier_limit

    @property
    def pro_tier_limit(self) -> int:
        return self._pro_tier_limit

    @property
    def group_tier_limit(self) -> int:
        return self._group_tier_limit

    def get_limit_for_status(self, status: str, plan_code: str | None = None) -> int:
        if status == "paid":
            if plan_code == "pro":
                return self._pro_tier_limit
            return self._paid_tier_limit
        return self._free_tier_limit

    def get_group_limit(self, plan_code: str | None = None) -> int:
        return self._group_tier_limit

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
        status, plan_code, _ = self.resolve_user_status(user_data)
        limit = self.get_limit_for_status(status, plan_code)
        today = datetime.now().date()
        bonus = 0
        bonus_date = self._parse_date(user_data.get("bonus_date"))
        if bonus_date == today:
            bonus = int(user_data["bonus_requests"] or 0)
        return limit + bonus

    def is_allowed(self, user_id: int, scope: str = "private"):
        decision = self.check_allowance(user_id, scope)
        return decision.allowed

    def _is_subscription_active(self, status: str, subscribed_until) -> bool:
        if status != "paid" or not subscribed_until:
            return False
        expiry = self._parse_date(subscribed_until)
        if not expiry:
            return False
        return expiry >= datetime.now().date()

    def resolve_user_status(self, user_data) -> tuple[str, str | None, bool]:
        status = user_data.get("status") or "free"
        plan_code = user_data.get("plan_code")
        active = self._is_subscription_active(status, user_data.get("subscribed_until"))
        if status == "paid" and not active:
            return "free", None, False
        return status, plan_code, active

    def check_allowance(self, user_id: int, scope: str = "private", chat_id: int | None = None) -> AllowanceDecision:
        user_data = self._repo.get_user(user_id)
        if not user_data:
            return AllowanceDecision(
                allowed=True,
                consume_extra=False,
                limit=self._free_tier_limit,
                requests_today=0,
                extra_requests=0,
                group_plan_active=False,
                scope=scope,
                chat_id=chat_id,
            )

        scope_key = self._scope_key(scope)
        if scope_key == "group" and chat_id is not None:
            group_data = self._repo.get_group_subscription(chat_id)
            if group_data:
                group_status = group_data.get("status")
                group_until = group_data.get("subscribed_until")
                if self._is_subscription_active(group_status, group_until):
                    group_limit = self.get_group_limit(group_data.get("plan_code"))
                    group_requests = self._repo.get_group_requests_today(chat_id)
                    return AllowanceDecision(
                        allowed=group_requests < group_limit,
                        consume_extra=False,
                        limit=group_limit,
                        requests_today=group_requests,
                        extra_requests=0,
                        group_plan_active=True,
                        scope=scope,
                        chat_id=chat_id,
                    )

        limit = self.get_effective_limit(user_data, scope)
        requests_today = self.get_requests_today(user_data, scope)
        extra_requests = int(user_data.get("extra_requests") or 0)
        if requests_today >= limit:
            if extra_requests > 0:
                return AllowanceDecision(
                    allowed=True,
                    consume_extra=True,
                    limit=limit,
                    requests_today=requests_today,
                    extra_requests=extra_requests,
                    group_plan_active=False,
                    scope=scope,
                    chat_id=chat_id,
                )
            return AllowanceDecision(
                allowed=False,
                consume_extra=False,
                limit=limit,
                requests_today=requests_today,
                extra_requests=extra_requests,
                group_plan_active=False,
                scope=scope,
                chat_id=chat_id,
            )
        return AllowanceDecision(
            allowed=True,
            consume_extra=False,
            limit=limit,
            requests_today=requests_today,
            extra_requests=extra_requests,
            group_plan_active=False,
            scope=scope,
            chat_id=chat_id,
        )
