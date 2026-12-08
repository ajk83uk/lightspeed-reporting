"""Nightly Employee of the Week snapshot: v_staff_eotw_day -> eotw_day.

The view rebuilds all sales_lines history per call (minutes), which times out
the Metabase cards. This step pays that cost once a night, off the dashboard's
critical path, and the cards read the small `eotw_day` table instead.

Safe swap: the slow SELECT goes into a staging table first; the live table is
only emptied and refilled inside one short transaction at the end, so readers
never see a half-built table and a failed build leaves yesterday's data intact.

    python -m ingest.eotw_snapshot            # rebuild
    python -m ingest.eotw_snapshot --dry-run  # build staging, report counts, no swap
"""
from __future__ import annotations

import argparse
import logging
import sys
import time

import psycopg2

from .config import settings

log = logging.getLogger("eotw_snapshot")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Rebuild eotw_day from v_staff_eotw_day")
    ap.add_argument("--dry-run", action="store_true",
                    help="build the staging table and report, but do not swap")
    args = ap.parse_args(argv)

    conn = psycopg2.connect(settings.database_url)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute("SET statement_timeout = 0")
            cur.execute("SELECT to_regclass('eotw_day')")
            if cur.fetchone()[0] is None:
                log.error("eotw_day missing: run  python -m ingest.apply_sql eotw_snapshot.sql")
                return 1

            t0 = time.time()
            cur.execute("DROP TABLE IF EXISTS eotw_day_stage")
            cur.execute("CREATE TABLE eotw_day_stage AS SELECT * FROM v_staff_eotw_day")
            cur.execute("SELECT count(*), min(business_date), max(business_date) FROM eotw_day_stage")
            n, dmin, dmax = cur.fetchone()
            log.info("staged %s rows (%s to %s) in %.0fs", n, dmin, dmax, time.time() - t0)

            if n == 0:
                log.error("staging is empty: leaving eotw_day untouched")
                cur.execute("DROP TABLE eotw_day_stage")
                return 1
            if args.dry_run:
                log.info("dry run: eotw_day_stage kept for checking, live table untouched")
                return 0

            cur.execute("BEGIN")
            cur.execute("DELETE FROM eotw_day")
            cur.execute("INSERT INTO eotw_day SELECT * FROM eotw_day_stage")
            cur.execute("COMMIT")
            cur.execute("DROP TABLE eotw_day_stage")
            log.info("eotw_day refreshed: %s rows", n)
        return 0
    except Exception:  # noqa: BLE001
        log.exception("eotw snapshot failed")
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
