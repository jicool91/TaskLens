from __future__ import annotations


def build_plan_callback(category: str, plan_code: str, duration_days: int, amount: int) -> str:
    return f"plan_{category}_{plan_code}_{duration_days}_{amount}"


def parse_plan_callback(data: str) -> dict:
    parts = data.split("_")
    if len(parts) != 5 or parts[0] != "plan":
        raise ValueError("Invalid plan callback")
    _, category, plan_code, duration_days_str, amount_str = parts
    return {
        "category": category,
        "plan_code": plan_code,
        "duration_days": int(duration_days_str),
        "amount": int(amount_str),
    }


def build_topup_callback(extra_requests: int, amount: int) -> str:
    return f"plan_topup_{extra_requests}_{amount}"


def parse_topup_callback(data: str) -> dict:
    parts = data.split("_")
    if len(parts) != 4 or parts[0] != "plan" or parts[1] != "topup":
        raise ValueError("Invalid topup callback")
    _, _, extra_requests_str, amount_str = parts
    return {"extra_requests": int(extra_requests_str), "amount": int(amount_str)}


def build_pay_stars_callback(category: str, plan_code: str | None, duration_days: int | None, amount: int) -> str:
    if category == "topup":
        raise ValueError("Use build_pay_stars_topup_callback for topup")
    return f"pay_stars_{category}_{plan_code}_{duration_days}_{amount}"


def build_pay_stars_topup_callback(extra_requests: int, amount: int) -> str:
    return f"pay_stars_topup_{extra_requests}_{amount}"


def build_pay_yookassa_callback(category: str, plan_code: str | None, duration_days: int | None, amount: int) -> str:
    if category == "topup":
        raise ValueError("YooKassa topup is not supported")
    return f"pay_yk_{category}_{plan_code}_{duration_days}_{amount}"


def parse_pay_stars_callback(data: str) -> dict:
    parts = data.split("_")
    if len(parts) < 4 or parts[0] != "pay" or parts[1] != "stars":
        raise ValueError("Invalid stars callback")
    category = parts[2]
    if category == "topup":
        if len(parts) != 5:
            raise ValueError("Invalid stars topup callback")
        return {"type": "topup", "extra_requests": int(parts[3]), "amount": int(parts[4])}
    if len(parts) != 6:
        raise ValueError("Invalid stars callback")
    return {
        "type": "plan",
        "category": category,
        "plan_code": parts[3],
        "duration_days": int(parts[4]),
        "amount": int(parts[5]),
    }


def parse_pay_yookassa_callback(data: str) -> dict:
    parts = data.split("_")
    if len(parts) != 6 or parts[0] != "pay" or parts[1] != "yk":
        raise ValueError("Invalid YooKassa callback")
    _, _, category, plan_code, duration_days_str, amount_str = parts
    return {
        "category": category,
        "plan_code": plan_code,
        "duration_days": int(duration_days_str),
        "amount": int(amount_str),
    }


def parse_crypto_callback(data: str) -> dict:
    parts = data.split("_")
    if len(parts) != 7 or parts[0] != "pay" or parts[1] != "crypto":
        raise ValueError("Invalid crypto callback")
    _, _, target_type, plan_code, duration_days_str, amount_str, currency = parts
    return {
        "target_type": target_type,
        "plan_code": plan_code,
        "duration_days": int(duration_days_str),
        "amount": amount_str,
        "currency": currency,
    }


def parse_crypto_invoice_payload(payload: str) -> dict:
    parts = payload.split(":")
    if len(parts) == 4 and parts[0] == "user":
        return {
            "user_id": int(parts[1]),
            "duration_days": int(parts[2]),
            "plan_code": parts[3],
        }
    user_id, duration_days = map(int, payload.split(":"))
    return {"user_id": user_id, "duration_days": duration_days, "plan_code": "standard"}


def build_stars_payload(
    *,
    target_type: str,
    target_id: int,
    duration_days: int | None = None,
    plan_code: str | None = None,
    extra_requests: int | None = None,
) -> str:
    if target_type == "topup":
        return f"stars:topup:{target_id}:{extra_requests}"
    return f"stars:{target_type}:{target_id}:{duration_days}:{plan_code or 'standard'}"


def parse_stars_payload(payload: str) -> dict:
    if payload.startswith("stars:"):
        parts = payload.split(":")
        if len(parts) >= 3 and parts[1] == "topup":
            return {"type": "topup", "user_id": int(parts[2]), "extra_requests": int(parts[3])}
        if len(parts) >= 5:
            return {
                "type": parts[1],
                "target_id": int(parts[2]),
                "duration_days": int(parts[3]),
                "plan_code": parts[4],
            }
    if payload.startswith("stars_"):
        _, duration_days_str, user_id_str = payload.split("_")
        return {"type": "user", "target_id": int(user_id_str), "duration_days": int(duration_days_str), "plan_code": "standard"}
    raise ValueError("Invalid stars payload")


def build_yookassa_payload(*, target_type: str, target_id: int, duration_days: int, plan_code: str) -> str:
    return f"yookassa:{target_type}:{target_id}:{duration_days}:{plan_code}"


def parse_yookassa_payload(payload: str) -> dict:
    if payload.startswith("yookassa:"):
        parts = payload.split(":")
        if len(parts) >= 5:
            return {
                "type": parts[1],
                "target_id": int(parts[2]),
                "duration_days": int(parts[3]),
                "plan_code": parts[4],
            }
    raise ValueError("Invalid yookassa payload")
