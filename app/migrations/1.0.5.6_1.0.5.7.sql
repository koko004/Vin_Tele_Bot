-- Migration: Add favorites/watchlist table

CREATE TABLE IF NOT EXISTS favorites
(
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id   NUMERIC,
    title     TEXT,
    price     NUMERIC,
    currency  TEXT,
    photo_url TEXT,
    url       TEXT,
    query_name TEXT,
    added_at  NUMERIC,
    last_price NUMERIC,
    price_updated_at NUMERIC
);

UPDATE parameters SET value='1.0.5.7' WHERE key='version';
