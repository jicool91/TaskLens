from datetime import datetime, timedelta

from aiogram.types import LabeledPrice

import database


class PaymentService:
    def __init__(self, bot, cryptopay):
        self._bot = bot
        self._cryptopay = cryptopay

    async def create_stars_invoice_link(self, duration_days: int, amount: int, user_id: int) -> str:
        payload = f"stars_{duration_days}_{user_id}"
        prices = [LabeledPrice(label=f"Подписка на {duration_days} дней", amount=amount)]

        link = await self._bot.create_invoice_link(
            title="Премиум подписка",
            description=f"Оплата подписки на {duration_days} дней за {amount} Telegram звезд.",
            payload=payload,
            provider_token="",
            currency="XTR",
            prices=prices,
        )
        return link

    def parse_stars_payload(self, payload: str):
        _, duration_days_str, user_id_str = payload.split("_")
        return int(duration_days_str), int(user_id_str)

    def apply_subscription(self, user_id: int, duration_days: int):
        database.update_user_subscription(user_id, "paid", duration_days)

    def is_processed(self, provider: str, payment_id: str) -> bool:
        return database.is_payment_processed(provider, payment_id)

    def mark_processed(self, provider: str, payment_id: str):
        database.mark_payment_processed(provider, payment_id)
        database.upsert_payment_status(provider, payment_id, "paid", None)

    def set_status(self, provider: str, payment_id: str, status: str, expires_at=None):
        database.upsert_payment_status(provider, payment_id, status, expires_at)

    def get_status(self, provider: str, payment_id: str):
        return database.get_payment_status(provider, payment_id)

    async def create_crypto_invoice(self, duration_days: int, amount: str, currency: str, user_id: int):
        payload = f"{user_id}:{duration_days}"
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
