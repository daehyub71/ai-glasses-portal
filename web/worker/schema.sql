-- 제보 D1 스키마 (M7). 연락처 · IP 원문 · User-Agent 는 저장하지 않는다.
CREATE TABLE IF NOT EXISTS reports (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  store_name TEXT NOT NULL,
  address TEXT NOT NULL,
  product_ids TEXT NOT NULL, -- JSON 배열 문자열
  action TEXT NOT NULL,
  visited_on TEXT NOT NULL,
  memo TEXT NOT NULL DEFAULT '',
  pin_lat REAL,
  pin_lng REAL,
  store_id TEXT,
  status TEXT NOT NULL DEFAULT 'unverified', -- pending | unverified | confirmed | hidden
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reports_status_created ON reports(status, created_at DESC);
CREATE TABLE IF NOT EXISTS report_rate (
  day TEXT NOT NULL,
  ip_hash TEXT NOT NULL,
  n INTEGER NOT NULL,
  PRIMARY KEY(day, ip_hash)
);
