-- Migration from 1.0.5.4 to 1.0.5.5
-- Add configurable new item minutes threshold

INSERT OR IGNORE INTO parameters (key, value) VALUES ('new_item_minutes', '20');

UPDATE parameters SET value = '1.0.5.5' WHERE key = 'version';
