import database


class StatsService:
    def get_admin_stats(self):
        total_users = database.get_total_users()
        active_today = database.get_active_users_today()
        active_subscriptions = database.get_active_subscriptions_count()
        new_users_today = database.get_new_users_today()
        group_messages_total = database.get_group_messages_count()

        today_stats = database.get_today_stats()
        prompt_tokens_today = 0
        completion_tokens_today = 0
        cost_today = 0.0
        total_requests_today = 0
        paid_requests_today = 0
        free_requests_today = 0
        if today_stats:
            prompt_tokens_today = today_stats["prompt_tokens"]
            completion_tokens_today = today_stats["completion_tokens"]
            cost_today = today_stats["total_cost"]
            total_requests_today = today_stats.get("total_requests", 0)
            paid_requests_today = today_stats.get("paid_requests", 0)
            free_requests_today = today_stats.get("free_requests", 0)

        return {
            "total_users": total_users,
            "active_today": active_today,
            "active_subscriptions": active_subscriptions,
            "new_users_today": new_users_today,
            "group_messages_total": group_messages_total,
            "prompt_tokens_today": prompt_tokens_today,
            "completion_tokens_today": completion_tokens_today,
            "cost_today": cost_today,
            "total_requests_today": total_requests_today,
            "paid_requests_today": paid_requests_today,
            "free_requests_today": free_requests_today,
        }
