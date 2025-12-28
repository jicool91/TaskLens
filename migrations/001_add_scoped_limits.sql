ALTER TABLE users ADD COLUMN IF NOT EXISTS daily_requests_private INTEGER DEFAULT 0;
ALTER TABLE users ADD COLUMN IF NOT EXISTS last_request_date_private DATE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS daily_requests_group INTEGER DEFAULT 0;
ALTER TABLE users ADD COLUMN IF NOT EXISTS last_request_date_group DATE;

UPDATE users
SET daily_requests_private = daily_requests,
    last_request_date_private = last_request_date
WHERE daily_requests_private IS NULL OR last_request_date_private IS NULL;
