CREATE TABLE users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  email TEXT NOT NULL COLLATE NOCASE UNIQUE,
  password_hash TEXT NOT NULL,
  admin INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
--> statement-breakpoint
CREATE TABLE sessions (
  token_hash TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL,
  expires INTEGER NOT NULL
);
--> statement-breakpoint
CREATE INDEX sessions_user_id_idx ON sessions(user_id);
--> statement-breakpoint
CREATE TABLE activities (
  id INTEGER PRIMARY KEY,
  data TEXT NOT NULL
);
--> statement-breakpoint
CREATE TABLE entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL,
  user_id INTEGER,
  activity_id INTEGER,
  data TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  created TEXT NOT NULL
);
--> statement-breakpoint
CREATE UNIQUE INDEX unique_user_interest ON entries(user_id, activity_id) WHERE kind = 'interest';
--> statement-breakpoint
CREATE INDEX entries_status_idx ON entries(kind, status);
--> statement-breakpoint
CREATE INDEX entries_activity_idx ON entries(activity_id, kind, status);
--> statement-breakpoint
CREATE TABLE rate_limits (
  rate_key TEXT PRIMARY KEY,
  window_slot INTEGER NOT NULL,
  hit_count INTEGER NOT NULL DEFAULT 0
);
