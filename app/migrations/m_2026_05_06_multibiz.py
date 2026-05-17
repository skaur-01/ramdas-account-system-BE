"""
One-time migration: introduce the `businesses` table and add `business_id`
(plus the `linked_*` columns) to existing tables. Idempotent — safe to run
on a fresh DB (where create_all already made the columns) and on an existing
DB that needs backfilling.

Run via: python -m app.migrations.m_2026_05_06_multibiz
"""
import logging

from sqlalchemy import inspect, text

from app.core.database import Base, SessionLocal, engine
from app.core.logging import setup_logging
from app.models import *  # noqa: F401,F403  (registers all mappers)

setup_logging()
log = logging.getLogger("migration.multibiz")


# (table, column, ddl-fragment)
COLUMNS = [
    ("customers", "business_id", "INTEGER REFERENCES businesses(id)"),
    ("customers", "linked_business_id", "INTEGER REFERENCES businesses(id)"),
    ("suppliers", "business_id", "INTEGER REFERENCES businesses(id)"),
    ("suppliers", "linked_business_id", "INTEGER REFERENCES businesses(id)"),
    ("items", "business_id", "INTEGER REFERENCES businesses(id)"),
    ("sales", "business_id", "INTEGER REFERENCES businesses(id)"),
    ("sales", "linked_purchase_id", "INTEGER"),
    ("purchases", "business_id", "INTEGER REFERENCES businesses(id)"),
    ("purchases", "linked_sale_id", "INTEGER"),
    ("ledger_entries", "business_id", "INTEGER REFERENCES businesses(id)"),
    ("expenses", "business_id", "INTEGER REFERENCES businesses(id)"),
]


def column_exists(insp, table: str, column: str) -> bool:
    if not insp.has_table(table):
        return False
    return column in {c["name"] for c in insp.get_columns(table)}


def main() -> None:
    log.info("Ensuring tables exist (create_all)")
    Base.metadata.create_all(bind=engine)

    insp = inspect(engine)

    with SessionLocal() as db:
        # 1. Ensure a default business exists, capture its id.
        default = db.execute(
            text("SELECT id FROM businesses WHERE code = :code"),
            {"code": "bms"},
        ).first()
        if default is None:
            log.info("Creating default Building Material Store business")
            default = db.execute(
                text(
                    """
                    INSERT INTO businesses (code, name, tagline, active, created_at, updated_at)
                    VALUES ('bms', 'Building Material Store',
                            'Sand · Aggregates · Cement', TRUE, NOW(), NOW())
                    RETURNING id
                    """
                )
            ).first()
            db.commit()
        default_id = default[0]
        log.info("Default business id = %d", default_id)

        # 2. Add columns that don't yet exist.
        for table, column, ddl in COLUMNS:
            if column_exists(insp, table, column):
                continue
            log.info("Adding %s.%s", table, column)
            db.execute(text(f'ALTER TABLE "{table}" ADD COLUMN {column} {ddl}'))
            db.commit()
        # Refresh inspector after DDL.
        insp = inspect(engine)

        # 3. Backfill business_id on all existing rows that have NULL.
        for table, _column, _ddl in COLUMNS:
            if _column != "business_id":
                continue
            updated = db.execute(
                text(f'UPDATE "{table}" SET business_id = :bid WHERE business_id IS NULL'),
                {"bid": default_id},
            ).rowcount
            if updated:
                log.info("Backfilled %d rows in %s", updated, table)
        db.commit()

        # 4. Make business_id NOT NULL (best-effort; skip if constraint already there).
        for table, column, _ddl in COLUMNS:
            if column != "business_id":
                continue
            try:
                db.execute(text(f'ALTER TABLE "{table}" ALTER COLUMN business_id SET NOT NULL'))
                db.commit()
            except Exception as e:
                log.warning("Could not set NOT NULL on %s.business_id: %s", table, e)
                db.rollback()

        # 5. Drop the old global UNIQUE on items.name (now scoped per business).
        try:
            db.execute(text('ALTER TABLE items DROP CONSTRAINT IF EXISTS items_name_key'))
            db.commit()
        except Exception as e:
            log.warning("Could not drop items_name_key: %s", e)
            db.rollback()
        # And recreate ix_items_name as non-unique (older revisions made it UNIQUE).
        try:
            db.execute(text('DROP INDEX IF EXISTS ix_items_name'))
            db.execute(text('CREATE INDEX IF NOT EXISTS ix_items_name ON items (name)'))
            db.commit()
            log.info("Reset items.name index as non-unique (per-business UNIQUE remains)")
        except Exception as e:
            log.warning("Could not reset ix_items_name: %s", e)
            db.rollback()

        # 6. Seed the two additional businesses if missing.
        for code, name, tagline in [
            ("tile", "Tile Factory", "Vitrified · Ceramic · Designer Tiles"),
            ("trans", "Earth Movers Transport", "Tippers · JCB · Logistics"),
        ]:
            existing = db.execute(
                text("SELECT 1 FROM businesses WHERE code = :code"), {"code": code}
            ).first()
            if not existing:
                log.info("Creating %s business", name)
                db.execute(
                    text(
                        """
                        INSERT INTO businesses (code, name, tagline, active, created_at, updated_at)
                        VALUES (:code, :name, :tagline, TRUE, NOW(), NOW())
                        """
                    ),
                    {"code": code, "name": name, "tagline": tagline},
                )
        db.commit()

    log.info("Multi-business migration complete")


if __name__ == "__main__":
    main()
