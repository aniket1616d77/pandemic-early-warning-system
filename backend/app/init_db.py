"""Initialise the database and (only if it is empty) load the simulated demo data and train the models.

    python -m backend.app.init_db            # create tables, seed if empty
    python -m backend.app.init_db --schema-only

Safe to run repeatedly: tables are created with CREATE TABLE IF NOT EXISTS semantics and existing
records, datasets and trained models are never modified or deleted.
"""
from __future__ import annotations

import argparse
import logging
import sys

from backend.app.config import settings
from backend.app.database import SessionLocal, engine, init_db


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--schema-only", action="store_true", help="only create missing tables")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    init_db()
    print(f"[ok] database tables ready ({engine.dialect.name}: {settings.redacted_database_url})")
    if args.schema_only:
        return 0

    from backend.app.services import seed

    db = SessionLocal()
    try:
        result = seed.seed_if_empty(db)
    finally:
        db.close()
    if result["data_loaded"]:
        print("[ok] simulated demo data loaded (rows are tagged SYNTHETIC_DEMO)")
    else:
        print("[ok] existing data kept - nothing was overwritten")
    if result["model_trained"]:
        print("[ok] models trained")
    return 0


if __name__ == "__main__":
    sys.exit(main())
