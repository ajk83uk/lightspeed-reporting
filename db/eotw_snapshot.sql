-- Employee of the Week snapshot table (Metabase dashboard 265).
-- WHY: v_staff_eotw_day rebuilds ALL sales_lines history on every call (the date
-- filter is applied last), so the dashboard cards time out (Dec 2026). The nightly
-- job (ingest/eotw_snapshot.py) copies the view into this small table and the
-- cards read it instead. Same columns as the view. Re-runnable.
BEGIN;
CREATE TABLE IF NOT EXISTS eotw_day (LIKE v_staff_eotw_day);
CREATE UNIQUE INDEX IF NOT EXISTS uq_eotw_day
  ON eotw_day (business_location_id, staff, business_date);
CREATE INDEX IF NOT EXISTS idx_eotw_day_date ON eotw_day (business_date);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dashboard_ro') THEN
        GRANT SELECT ON eotw_day TO dashboard_ro;
    END IF;
END $$;
COMMIT;
