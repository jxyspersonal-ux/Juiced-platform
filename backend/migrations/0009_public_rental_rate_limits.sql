-- Persistent, concurrency-safe rate-limit buckets for public quote and rental endpoints.
CREATE TABLE IF NOT EXISTS rate_limit_buckets (
    bucket_key VARCHAR(64) NOT NULL,
    window_start_epoch INTEGER NOT NULL,
    hits INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (bucket_key, window_start_epoch)
);
CREATE INDEX IF NOT EXISTS ix_rate_limit_buckets_updated_at
    ON rate_limit_buckets (updated_at);
