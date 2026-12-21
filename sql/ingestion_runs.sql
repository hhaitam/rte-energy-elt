CREATE TABLE IF NOT EXISTS ingestion_runs (
    run_id        serial      PRIMARY KEY,
    dataset       text        NOT NULL,
    window_start  timestamptz,
    window_end    timestamptz,
    started_at    timestamptz NOT NULL DEFAULT now(),
    finished_at   timestamptz,
    status        text        NOT NULL CHECK (status IN ('running', 'success', 'failed')),
    rows_fetched  integer,
    rows_inserted integer,
    error         text
);
