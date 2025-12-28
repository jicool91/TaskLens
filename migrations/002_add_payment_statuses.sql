CREATE TABLE IF NOT EXISTS payment_statuses (
    provider TEXT,
    payment_id TEXT,
    status TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    expires_at TIMESTAMP,
    PRIMARY KEY (provider, payment_id)
);
