CREATE TABLE entry_feed (
  item_id TEXT PRIMARY KEY,
  atom_id TEXT NOT NULL,
  published_at TEXT
);

CREATE TABLE site_feed_settings (
  version INTEGER PRIMARY KEY,
  streams TEXT NOT NULL,
  approved INTEGER NOT NULL DEFAULT 0
);
