from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup

import database
from utils.messages import (
    admin_prompt_identifier_text,
    admin_prompt_days_text,
    admin_user_not_found_text,
    admin_grant_success_text,
    admin_invalid_days_text,
    admin_stats_text,
)


class GrantPremiumStates(StatesGroup):
    waiting_for_identifier = State()
    waiting_for_days = State()


def register_admin_handlers(dp, stats_service, admin_id: int, state_service):
    @dp.message(Command("admin_grant_premium"))
    async def admin_grant_start(message, state):
        if message.from_user.id != admin_id:
            return
        await state.set_state(GrantPremiumStates.waiting_for_identifier)
        await state_service.touch(state)
        await message.answer(admin_prompt_identifier_text())

    @dp.message(GrantPremiumStates.waiting_for_identifier)
    async def admin_grant_identifier_received(message, state):
        await state.update_data(identifier=message.text)
        await state.set_state(GrantPremiumStates.waiting_for_days)
        await state_service.touch(state)
        await message.answer(admin_prompt_days_text())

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
                    await message.answer(admin_user_not_found_text(identifier))
                    await state.clear()
                    return
            if target_user_id:
                database.update_user_subscription(target_user_id, "paid", duration_days)
                await message.answer(admin_grant_success_text(identifier, target_user_id, duration_days))
        except ValueError:
            await message.answer(admin_invalid_days_text())
        finally:
            await state.clear()

    @dp.message(Command("admin_stats"))
    async def admin_stats(message):
        if message.from_user.id != admin_id:
            return

        stats = stats_service.get_admin_stats()
        await message.answer(admin_stats_text(stats))
