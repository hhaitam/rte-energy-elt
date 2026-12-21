-- Every version of every record RTE publishes. A record that comes back unchanged is
-- not stored again; a corrected record is stored as a new row next to the old one.
CREATE TABLE IF NOT EXISTS raw_eco2mix (
    id          bigserial   PRIMARY KEY,
    dataset     text        NOT NULL,
    date_heure  timestamptz NOT NULL,
    payload     jsonb       NOT NULL,
    record_hash text        NOT NULL,
    run_id      integer     NOT NULL,
    loaded_at   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (dataset, date_heure, record_hash)
);
