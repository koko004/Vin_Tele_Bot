-- Migration from 1.0.5.5 to 1.0.5.6
-- Add show_old_articles toggle and update github_url

INSERT OR IGNORE INTO parameters (key, value) VALUES ('show_old_articles', 'False');

UPDATE parameters SET value = 'https://github.com/koko004/Vinted-Notifications' WHERE key = 'github_url';

UPDATE parameters SET value = '1.0.5.6' WHERE key = 'version';
