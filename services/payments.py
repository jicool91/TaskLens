from datetime import datetime, timedelta

from aiogram.types import LabeledPrice

import database


class PaymentService:
    def __init__(self, bot, cryptopay):
        self._bot = bot
        self._cryptopay = cryptopay

    async def create_stars_invoice_link(
        self,
        *,
        duration_days: int | None,
        amount: int,
        target_id: int,
        target_type: str,
        plan_code: str | None = None,
        extra_requests: int | None = None,
    ) -> str:
        if target_type == "topup":
            payload = f"stars:topup:{target_id}:{extra_requests}"
            title = "Пакет запросов"
            description = f"Разовый пакет на {extra_requests} запросов."
            label = f"Пакет {extra_requests} запросов"
        else:
            payload = f"stars:{target_type}:{target_id}:{duration_days}:{plan_code or 'standard'}"
            title = "Премиум подписка"
            description = f"Оплата подписки на {duration_days} дней."
            label = f"Подписка на {duration_days} дней"

        prices = [LabeledPrice(label=label, amount=amount)]
        link = await self._bot.create_invoice_link(
            title=title,
            description=description,
            payload=payload,
            provider_token="",
            currency="XTR",
            prices=prices,
        )
        return link

    def parse_stars_payload(self, payload: str):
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
        # Backward compatibility: stars_<duration>_<user_id>
        if payload.startswith("stars_"):
            _, duration_days_str, user_id_str = payload.split("_")
            return {"type": "user", "target_id": int(user_id_str), "duration_days": int(duration_days_str), "plan_code": "standard"}
        raise ValueError("Invalid stars payload")

    def apply_user_subscription(self, user_id: int, duration_days: int, plan_code: str):
        database.update_user_subscription(user_id, "paid", duration_days, plan_code=plan_code)

    def apply_group_subscription(self, chat_id: int, duration_days: int, plan_code: str):
        database.update_group_subscription(chat_id, "paid", duration_days, plan_code=plan_code)

    def apply_topup(self, user_id: int, extra_requests: int):
        database.add_extra_requests(user_id, extra_requests)

    def is_processed(self, provider: str, payment_id: str) -> bool:
        return database.is_payment_processed(provider, payment_id)

    def mark_processed(self, provider: str, payment_id: str):
        database.mark_payment_processed(provider, payment_id)
        database.upsert_payment_status(provider, payment_id, "paid", None)

    def set_status(self, provider: str, payment_id: str, status: str, expires_at=None):
        database.upsert_payment_status(provider, payment_id, status, expires_at)

    def get_status(self, provider: str, payment_id: str):
        return database.get_payment_status(provider, payment_id)

    async def create_crypto_invoice(self, duration_days: int, amount: str, currency: str, user_id: int, plan_code: str = "standard"):
        payload = f"user:{user_id}:{duration_days}:{plan_code}"
        invoice = await self._cryptopay.create_invoice(
            asset=currency,
            amount=float(amount),
            payload=payload,
            expires_in=900,
        )
        try:
            expires_at = datetime.utcnow() + timedelta(seconds=900)
            database.upsert_payment_status("cryptopay", str(invoice.invoice_id), "pending", expires_at)
        except Exception:
            pass
        return invoice

    async def get_crypto_invoice(self, invoice_id: int):
        return await self._cryptopay.get_invoices(invoice_ids=invoice_id)
