-- Venue Intelligence: least-privilege role + Row Level Security
-- Apply in Supabase SQL editor or via migration tooling BEFORE repointing
-- DATABASE_URL to the venue_app role.
--
-- 1. Replace CHANGE_ME_STRONG with a strong password.
-- 2. Build connection string: postgresql://venue_app:PASSWORD@host:5432/dbname
-- 3. Update Streamlit Cloud secrets (database_url) and GitHub Actions (DATABASE_URL).

DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'venue_app') THEN
    CREATE ROLE venue_app LOGIN PASSWORD 'CHANGE_ME_STRONG';
  END IF;
END $$;

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO venue_app;
GRANT SELECT, INSERT, UPDATE ON events, hourly_headcount, daily_reports, optimizer_schedule TO venue_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO venue_app;

ALTER TABLE events             ENABLE ROW LEVEL SECURITY;
ALTER TABLE hourly_headcount   ENABLE ROW LEVEL SECURITY;
ALTER TABLE daily_reports      ENABLE ROW LEVEL SECURITY;
ALTER TABLE optimizer_schedule ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS app_rw ON events;
DROP POLICY IF EXISTS app_rw ON hourly_headcount;
DROP POLICY IF EXISTS app_rw ON daily_reports;
DROP POLICY IF EXISTS app_rw ON optimizer_schedule;

CREATE POLICY app_rw ON events             FOR ALL TO venue_app USING (true) WITH CHECK (true);
CREATE POLICY app_rw ON hourly_headcount   FOR ALL TO venue_app USING (true) WITH CHECK (true);
CREATE POLICY app_rw ON daily_reports      FOR ALL TO venue_app USING (true) WITH CHECK (true);
CREATE POLICY app_rw ON optimizer_schedule FOR ALL TO venue_app USING (true) WITH CHECK (true);
