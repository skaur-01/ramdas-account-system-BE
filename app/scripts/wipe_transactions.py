"""
Wipe all transactional data and reset numbering.

Deletes (in FK-safe order):
  - sale_items, sales
  - purchase_items, purchases
  - ledger_entries
  - expenses
  - activity_logs

Preserves:
  - businesses
  - customers, suppliers, items
  - users, roles
  - reports_cache (cleared, harmless)

Resets the Postgres sequences for the deleted tables so the next insert
starts at id=1 → invoice numbers begin again at S-000001 / P-000001.

Usage:
  python -m app.scripts.wipe_transactions          # interactive confirm
  python -m app.scripts.wipe_transactions --yes    # skip confirm (for scripting)
"""
import argparse
import logging

from sqlalchemy import text

from app.core.database import SessionLocal
from app.core.logging import setup_logging

setup_logging()
log = logging.getLogger("wipe")

# Order matters — child tables before parent tables.
DELETE_TABLES = [
    "sale_items",
    "purchase_items",
    "sales",
    "purchases",
    "ledger_entries",
    "expenses",
    "activity_logs",
    "reports_cache",
]

# Sequence name follows Postgres convention: <table>_<column>_seq
RESET_SEQUENCES = [
    "sale_items_id_seq",
    "purchase_items_id_seq",
    "sales_id_seq",
    "purchases_id_seq",
    "ledger_entries_id_seq",
    "expenses_id_seq",
    "activity_logs_id_seq",
    "reports_cache_id_seq",
]


def confirm() -> bool:
    print(
        "\n⚠️  This will DELETE all sales / purchases / ledger / expenses across ALL businesses."
    )
    print("    Items, customers, suppliers, businesses and users are preserved.\n")
    ans = input("Type 'wipe' to proceed: ").strip().lower()
    return ans == "wipe"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--yes", action="store_true", help="skip the interactive confirm")
    args = parser.parse_args()

    if not args.yes and not confirm():
        log.info("Aborted.")
        return

    with SessionLocal() as db:
        # 1. Pre-counts (so the user sees what was removed).
        counts_before = {
            t: db.scalar(text(f"SELECT COUNT(*) FROM {t}")) or 0
            for t in DELETE_TABLES
        }

        # 2. Delete in FK-safe order.
        for table in DELETE_TABLES:
            n = db.execute(text(f'DELETE FROM "{table}"')).rowcount
            log.info("Deleted %d row(s) from %s", n, table)
        db.commit()

        # 3. Reset sequences so id (and therefore the next invoice number) starts at 1.
        for seq in RESET_SEQUENCES:
            try:
                db.execute(text(f'ALTER SEQUENCE "{seq}" RESTART WITH 1'))
            except Exception as e:
                log.warning("Could not restart %s: %s", seq, e)
        db.commit()

        # 4. Also clear the linked_purchase_id / linked_sale_id back-refs
        #    (we deleted both sides, but be defensive).
        try:
            db.execute(text("UPDATE sales SET linked_purchase_id = NULL"))
            db.execute(text("UPDATE purchases SET linked_sale_id = NULL"))
            db.commit()
        except Exception:
            db.rollback()

    log.info(
        "Wipe complete. Summary: %s",
        ", ".join(f"{t}={counts_before[t]}→ 0" for t in DELETE_TABLES),
    )
    log.info("Next sale invoice will be S-000001, next purchase P-000001.")


if __name__ == "__main__":
    main()
