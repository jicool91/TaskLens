from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup

import database


class GrantPremiumStates(StatesGroup):
    waiting_for_identifier = State()
    waiting_for_days = State()


def register_admin_handlers(dp, stats_service, admin_id: int):
    @dp.message(Command("admin_grant_premium"))
    async def admin_grant_start(message, state):
        if message.from_user.id != admin_id:
            return
        await state.set_state(GrantPremiumStates.waiting_for_identifier)
        await message.answer("Введите `user_id` или `username`:")

    @dp.message(GrantPremiumStates.waiting_for_identifier)
    async def admin_grant_identifier_received(message, state):
        await state.update_data(identifier=message.text)
        await state.set_state(GrantPremiumStates.waiting_for_days)
        await message.answer("На сколько дней выдать подписку:")

    @dp.message(GrantPremiumStates.waiting_for_days)
    async def admin_grant_days_received(message, state):
        try:
            duration_days = int(message.text)
            user_data = await state.get_data()
            identifier = user_data["identifier"]
            target_user_id = None
            try:
                target_user_id = int(identifier)
            except ValueError:
                db_user = database.find_user_by_username(identifier)
                if db_user:
                    target_user_id = db_user["user_id"]
                else:
                    await message.answer(f"Пользователь '{identifier}' не найден.")
                    await state.clear()
                    return
            if target_user_id:
                database.update_user_subscription(target_user_id, "paid", duration_days)
                await message.answer(f"✅ Пользователю {identifier} (ID: {target_user_id}) выдана подписка на {duration_days} дней.")
        except ValueError:
            await message.answer("Это не число. Введите количество дней.")
        finally:
            await state.clear()

    @dp.message(Command("admin_stats"))
    async def admin_stats(message):
        if message.from_user.id != admin_id:
            return

        stats = stats_service.get_admin_stats()
        stats_message = (
            "📊 **Статистика бота**\n\n"
            f"👥 Всего пользователей: **{stats['total_users']}**\n"
            f"🌱 Новых сегодня: **{stats['new_users_today']}**\n"
            f"🚶 Активных сегодня: **{stats['active_today']}**\n"
            f"💎 Активных подписок: **{stats['active_subscriptions']}**\n\n"
            f"💬 Сообщений в группах (всего): **{stats['group_messages_total']}**\n\n"
            "--- Расходы за сегодня ---\n"
            f"📈 Входные токены: **{stats['prompt_tokens_today']:,}**\n"
            f"📉 Выходные токены: **{stats['completion_tokens_today']:,}**\n"
            f"💰 Примерная стоимость: **${stats['cost_today']:.4f}**"
        )
        await message.answer(stats_message, parse_mode="Markdown")
