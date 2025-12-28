ALTER TABLE daily_stats ADD COLUMN IF NOT EXISTS paid_prompt_tokens INTEGER DEFAULT 0;
ALTER TABLE daily_stats ADD COLUMN IF NOT EXISTS paid_completion_tokens INTEGER DEFAULT 0;
ALTER TABLE daily_stats ADD COLUMN IF NOT EXISTS paid_cost DOUBLE PRECISION DEFAULT 0.0;
ALTER TABLE daily_stats ADD COLUMN IF NOT EXISTS free_prompt_tokens INTEGER DEFAULT 0;
ALTER TABLE daily_stats ADD COLUMN IF NOT EXISTS free_completion_tokens INTEGER DEFAULT 0;

UPDATE daily_stats
SET paid_prompt_tokens = COALESCE(paid_prompt_tokens, prompt_tokens),
    paid_completion_tokens = COALESCE(paid_completion_tokens, completion_tokens),
    paid_cost = COALESCE(paid_cost, total_cost)
WHERE paid_prompt_tokens IS NULL OR paid_completion_tokens IS NULL OR paid_cost IS NULL;
